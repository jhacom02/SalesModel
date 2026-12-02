# -*- coding: utf-8 -*-
"""
서울 상권 매출 예측 Forward Selection

- 기준 모델: 기존 LightGBM 11개 변수
- 후보 변수: Basic 최종 선정 8개 + Advanced 최종 선정 6개
- 탐색: WAPE 기준 탐욕적 Forward Selection, 최대 3개 변수 추가
- 종료: 다음 변수 추가 시 WAPE가 개선되지 않거나 3개 변수를 추가한 경우
- 평가: 기존 EDA와 동일한 2025년·2026년 Walk-Forward 평가 및 4개 지표
- 출력: outputs/forward_selection_results.xlsx (성능지표별 4개 시트)

실행 전 eda_basic.py, eda_advanced.py와 기존 data/ 폴더를
이 파일과 같은 프로젝트 루트에 둡니다.
"""

from pathlib import Path
import importlib.util
import sys

import pandas as pd


ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "outputs" / "forward_selection_results.xlsx"

# Basic EDA 최종 선정 변수 8개
BASIC_CANDIDATES = [
    "log_apt_price",       # 아파트평균시세_log
    "log_apt_hshld",       # 아파트가구수_log
    "flpop_lunch_share",   # 유동인구_점심시간비중
    "franchise_share",     # 프랜차이즈비중
    "transport_co",        # 교통시설수
    "cls_sale_mt",         # 폐업영업개월평균
    "log_facility",        # 집객시설수_log
    "flpop_weekend_share", # 유동인구_주말비중
]

# Advanced EDA 최종 선정 변수 6개
ADVANCED_CANDIDATES = [
    "log_landprice_median", # 개별공시지가중앙값_log
    "log_store_density",    # 점포밀집도_log
    "open_rate",            # 개업률
    "industry_diversity",   # 업종다양성
    "log_bus_boardings",    # 버스승하차인원_log
    "bus_weekend_share",    # 버스승하차인원_주말비중
]

MAX_ADDED_FEATURES = 3
TEST_PERIODS = {
    2025: [f"2025Q{i}" for i in range(1, 5)],
    2026: ["2026Q1", "2026Q2"],
}
ALL_TARGETS = TEST_PERIODS[2025] + TEST_PERIODS[2026]

METRIC_SHEETS = {
    "WAPE": "WAPE",
    "MdAPE": "MdAPE",
    "Macro-F1": "Macro_F1",
    "Precision@Top20%": "Precision",
}


def load_source_module(module_name: str, expected_filename: str):
    """원본 EDA 스크립트를 불러온다. 괄호 번호가 붙은 파일명도 지원한다."""
    expected_path = ROOT / expected_filename

    if expected_path.exists():
        source_path = expected_path
    else:
        stem = Path(expected_filename).stem
        matches = [
            path for path in ROOT.glob(f"{stem}*.py")
            if path.name != Path(__file__).name
        ]
        if not matches:
            raise FileNotFoundError(
                f"{expected_filename}를 찾을 수 없습니다. "
                f"{expected_filename}를 forward_selection.py와 같은 폴더에 두세요."
            )
        source_path = max(matches, key=lambda path: (path.stat().st_mtime_ns, path.name))

    spec = importlib.util.spec_from_file_location(module_name, source_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"모듈을 불러올 수 없습니다: {source_path}")

    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    print(f"원본 스크립트 로드: {source_path.name}")
    return module


def build_panel_and_features(basic, advanced):
    """기존 Basic·Advanced EDA의 전처리 함수를 재사용해 후보 변수를 결합한다."""
    panel = basic.load_sales_panel()

    # Basic 후보 8개 생성
    sales_raw = basic.load_raw("sales")
    industry_codes = set(
        sales_raw["서비스_업종_코드"].dropna().astype(str).str.upper()
    )
    basic_features = basic.make_candidates(panel, industry_codes)
    missing_basic = [name for name in BASIC_CANDIDATES if name not in basic_features.columns]
    if missing_basic:
        raise ValueError(f"Basic 후보 변수 생성 실패: {missing_basic}")
    basic_features = basic_features[
        ["market_code", "period", *BASIC_CANDIDATES]
    ]

    # Advanced 후보 6개 생성
    advanced_features = advanced.build_candidate_features(panel)
    missing_advanced = [
        name for name in ADVANCED_CANDIDATES
        if name not in advanced_features.columns
    ]
    if missing_advanced:
        raise ValueError(f"Advanced 후보 변수 생성 실패: {missing_advanced}")
    advanced_features = advanced_features[
        ["market_code", "period", *ADVANCED_CANDIDATES]
    ]

    candidate_features = basic_features.merge(
        advanced_features,
        on=["market_code", "period"],
        how="outer",
        validate="one_to_one",
    )

    panel = panel.merge(
        candidate_features,
        on=["market_code", "period"],
        how="left",
        validate="one_to_one",
    )

    # 기존 Basic·Advanced와 동일한 공통 평가 표본 및 QoQ 이력 변수 생성
    panel = advanced.add_same_sample(panel)
    return panel


def metric_value(predictions, metric_name, advanced):
    return advanced.metrics(predictions)[metric_name]


def year_slice(predictions, year):
    mask = predictions["target_period"].astype(str).str.startswith(str(year))
    return predictions.loc[mask].copy()


def make_metric_tables(advanced, qoq_predictions, base_predictions, selected_combinations):
    """QoQ·기준모델·Forward Selection 단계별 조합의 지표별 표 4개를 만든다."""
    comparison_rows = [
        {
            "label": "QoQ (벤치마크)",
            "added": "",
            "features": "매출액_lag0, 과거3개년QoQ성장률중앙값",
            "feature_count": 2,
            "predictions": qoq_predictions,
        },
        {
            "label": "LightGBM (기준모델)",
            "added": "",
            "features": "기존 기준변수 11개",
            "feature_count": len(advanced.BASE_FEATURES),
            "predictions": base_predictions,
        },
    ]

    for item in selected_combinations:
        comparison_rows.append(
            {
                "label": item["label"],
                "added": item["added_label"],
                "features": ", ".join(item["feature_labels"]),
                "feature_count": len(advanced.BASE_FEATURES) + len(item["features"]),
                "predictions": item["predictions"],
            }
        )

    tables = {}
    for sheet_name, metric_key in METRIC_SHEETS.items():
        rows = []
        for item in comparison_rows:
            row = {
                "조합": item["label"],
                "추가 변수": item["added"],
                "누적 변수": item["features"],
                "변수 수": item["feature_count"],
            }

            for year in (2025, 2026):
                year_predictions = year_slice(item["predictions"], year)
                if year_predictions.empty:
                    row[str(year)] = float("nan")
                else:
                    row[str(year)] = metric_value(
                        year_predictions, metric_key, advanced
                    )

            # 전체 평가 분기를 합산한 WAPE를 변수 선택 기준으로 함께 제시
            row["전체 WAPE(선정 기준)"] = metric_value(
                item["predictions"], "WAPE", advanced
            )
            rows.append(row)

        tables[sheet_name] = pd.DataFrame(rows)

    return tables


def print_metric_table(sheet_name, frame):
    """콘솔에는 지표 특성에 맞춰 읽기 쉬운 형식으로 출력한다."""
    display = frame.copy()
    for column in ("2025", "2026", "전체 WAPE(선정 기준)"):
        if column not in display.columns:
            continue
        if sheet_name == "Macro-F1" and column in ("2025", "2026"):
            display[column] = display[column].map(
                lambda value: "" if pd.isna(value) else f"{value:.4f}"
            )
        else:
            display[column] = display[column].map(
                lambda value: "" if pd.isna(value) else f"{value:.2%}"
            )

    print(f"\n[{sheet_name} 성능 비교]")
    print(display.to_string(index=False))


def save_results(tables):
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)

    with pd.ExcelWriter(OUTPUT, engine="openpyxl") as writer:
        for sheet_name, frame in tables.items():
            frame.to_excel(writer, sheet_name=sheet_name, index=False)
            worksheet = writer.sheets[sheet_name]
            worksheet.freeze_panes = "A2"
            worksheet.auto_filter.ref = worksheet.dimensions

            widths = {"A": 25, "B": 25, "C": 75, "D": 12, "E": 14, "F": 14, "G": 22}
            for column, width in widths.items():
                worksheet.column_dimensions[column].width = width

            # 2025·2026 지표와 전체 WAPE는 Excel에서 백분율로 표시
            for row in worksheet.iter_rows(min_row=2):
                for cell in (row[4], row[5], row[6]):
                    if cell.value is not None:
                        cell.number_format = "0.00%"

            if sheet_name == "Macro-F1":
                for row in worksheet.iter_rows(min_row=2):
                    row[4].number_format = "0.0000"
                    row[5].number_format = "0.0000"

    print(f"\n저장 완료: {OUTPUT}")


def main():
    basic = load_source_module("forward_selection_eda_basic", "eda_basic.py")
    advanced = load_source_module("forward_selection_eda_advanced", "eda_advanced.py")

    # 두 EDA에서 동일한 기준변수·모델 파라미터를 사용하는지 확인
    if list(basic.BASE_FEATURES) != list(advanced.BASE_FEATURES):
        raise ValueError("Basic과 Advanced의 기준변수 구성이 서로 다릅니다.")
    if basic.MODEL_PARAMS != advanced.MODEL_PARAMS:
        raise ValueError("Basic과 Advanced의 LightGBM 파라미터가 서로 다릅니다.")

    panel = build_panel_and_features(basic, advanced)

    candidate_order = BASIC_CANDIDATES + ADVANCED_CANDIDATES
    candidate_labels = {
        **{name: basic.CANDIDATES[name] for name in BASIC_CANDIDATES},
        **{name: advanced.CANDIDATES[name] for name in ADVANCED_CANDIDATES},
    }

    missing = [name for name in candidate_order if name not in panel.columns]
    if missing:
        raise ValueError(f"최종 후보 변수가 패널에 없습니다: {missing}")

    base_features = list(advanced.BASE_FEATURES)

    print("\n[기준 성능 계산]")
    base_predictions = advanced.evaluate(panel, ALL_TARGETS, base_features)
    qoq_predictions = advanced.evaluate_qoq(panel, ALL_TARGETS)

    baseline_wape = metric_value(base_predictions, "WAPE", advanced)
    qoq_wape = metric_value(qoq_predictions, "WAPE", advanced)
    print(f"LightGBM 기준모델 전체 WAPE: {baseline_wape:.4%}")
    print(f"QoQ 벤치마크 전체 WAPE: {qoq_wape:.4%}")

    selected_features = []
    remaining_features = candidate_order.copy()
    selected_combinations = []
    current_wape = baseline_wape

    print("\n[Forward Selection]")
    for step in range(1, MAX_ADDED_FEATURES + 1):
        trial_results = []

        for order, candidate in enumerate(remaining_features):
            trial_features = base_features + selected_features + [candidate]
            predictions = advanced.evaluate(panel, ALL_TARGETS, trial_features)
            wape = metric_value(predictions, "WAPE", advanced)
            trial_results.append(
                {
                    "candidate": candidate,
                    "wape": wape,
                    "predictions": predictions,
                    "order": order,
                }
            )

        if not trial_results:
            print("남은 후보 변수가 없어 탐색을 종료합니다.")
            break

        # WAPE 최저 조합을 선택한다. 동률이면 사전 정의된 후보 순서를 유지한다.
        best = min(trial_results, key=lambda item: (item["wape"], item["order"]))

        if best["wape"] >= current_wape:
            print(
                f"{step}단계 탐색 중단: 최선 후보 "
                f"{candidate_labels[best['candidate']]} 추가 시 "
                f"WAPE가 개선되지 않음 "
                f"({current_wape:.4%} → {best['wape']:.4%})"
            )
            break

        selected = best["candidate"]
        selected_features.append(selected)
        remaining_features.remove(selected)
        previous_wape = current_wape
        current_wape = best["wape"]

        combo = {
            "label": f"Forward {step}단계 ({step}개 추가)",
            "added": selected,
            "added_label": candidate_labels[selected],
            "features": selected_features.copy(),
            "feature_labels": [candidate_labels[name] for name in selected_features],
            "predictions": best["predictions"],
            "wape": current_wape,
        }
        selected_combinations.append(combo)

        print(
            f"Forward {step}단계 선택: {candidate_labels[selected]} | "
            f"누적 WAPE {previous_wape:.4%} → {current_wape:.4%} "
            f"({current_wape - previous_wape:+.4%})"
        )

    if not selected_combinations:
        print("WAPE 개선 후보가 없어 추가 변수를 선정하지 못했습니다.")
    else:
        print("\n[최종 선택 변수]")
        for index, item in enumerate(selected_combinations, start=1):
            print(
                f"{index}. {', '.join(item['feature_labels'])} "
                f"| 전체 WAPE {item['wape']:.4%}"
            )

    # 단계별 선택 조합(최대 3개)의 2025년·2026년 성능을 지표별로 정리
    tables = make_metric_tables(
        advanced,
        qoq_predictions,
        base_predictions,
        selected_combinations,
    )

    # 성능지표별 표 4개를 콘솔에 출력하고 Excel 4개 시트로 저장
    for sheet_name, frame in tables.items():
        print_metric_table(sheet_name, frame)

    save_results(tables)


if __name__ == "__main__":
    main()

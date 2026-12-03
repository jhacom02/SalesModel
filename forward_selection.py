"""서울 상권 Forward Selection: 지표별(WAPE·MdAPE·Macro-F1·Precision) 탐욕 선택."""

from pathlib import Path
import pandas as pd
import eda_advanced as advanced
import eda_basic as basic

ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "outputs" / "forward_selection_results.xlsx"
BASIC_CANDIDATES = [
    "log_apt_price",
    "log_apt_hshld",
    "franchise_share",
    "cls_sale_mt",
    "log_facility",
    "log_sales_store_co",
]
ADVANCED_CANDIDATES = [
    "log_store_density",
    "industry_diversity",
    "log_bus_boardings",
    "log_landprice_median",
    "bus_boardings_yoy",
    "bus_weekend_share",
]
CANDIDATES = BASIC_CANDIDATES + ADVANCED_CANDIDATES
MAX_ADDED = 3
ALL_TARGETS = [f"2025Q{i}" for i in range(1, 5)] + ["2026Q1", "2026Q2"]
YEARS = (2025, 2026)
METRIC_SPECS = [
    ("WAPE", "WAPE", True, "전체 매출액 예측"),
    ("MdAPE", "MdAPE", True, "개별 상권 예측"),
    ("Macro-F1", "Macro_F1", False, "성장·비성장 상권 구분"),
    ("Precision", "Precision", False, "고성장 상권 발굴"),
]


def build_panel():
    panel = basic.load_sales_panel()
    sales_raw = basic.load_raw("sales")
    industry_codes = set(
        sales_raw["서비스_업종_코드"].dropna().astype(str).str.upper()
    )
    basic_feat = basic.make_candidates(panel, industry_codes)[
        ["market_code", "period", *BASIC_CANDIDATES]
    ]
    advanced_feat = advanced.build_candidate_features(panel)[
        ["market_code", "period", *ADVANCED_CANDIDATES]
    ]
    features = basic_feat.merge(
        advanced_feat, on=["market_code", "period"], how="outer", validate="one_to_one"
    )
    panel = panel.merge(
        features, on=["market_code", "period"], how="left", validate="one_to_one"
    )
    missing = [name for name in CANDIDATES if name not in panel.columns]
    if missing:
        raise ValueError(f"후보 변수 없음: {missing}")
    return advanced.add_same_sample(panel)


def year_slice(predictions, year):
    mask = predictions["target_period"].astype(str).str.startswith(str(year))
    return predictions.loc[mask]


def year_metrics(predictions):
    return {year: advanced.metrics(year_slice(predictions, year)) for year in YEARS}


def model_label(selected_names, labels):
    if not selected_names:
        return "LightGBM (기준모델)"
    return "LightGBM + " + " + ".join(labels[name] for name in selected_names)


def korean_label(selected_names, labels):
    return ", ".join(labels[name] for name in selected_names)


def mean_improvement(current_metrics, trial_metrics, metric_key):
    return sum(
        trial_metrics[year][metric_key] - current_metrics[year][metric_key]
        for year in YEARS
    ) / len(YEARS)


def both_years_improved(current_metrics, trial_metrics, metric_key, lower_better):
    if lower_better:
        return all(
            trial_metrics[year][metric_key] < current_metrics[year][metric_key]
            for year in YEARS
        )
    return all(
        trial_metrics[year][metric_key] > current_metrics[year][metric_key]
        for year in YEARS
    )


def format_metric_value(value, metric_key):
    if pd.isna(value):
        return ""
    if metric_key == "Macro_F1":
        return f"{value:.4f}"
    return f"{value:.2%}"


def format_improvement(value, metric_key):
    if pd.isna(value):
        return ""
    if value == 0:
        return "0.00%p" if metric_key != "Macro_F1" else "+0.0000"
    if metric_key == "Macro_F1":
        return f"{value:+.4f}"
    return f"{value * 100:+.2f}%p"


def format_stage_table(header_row, trial_rows, display_name, metric_key, lower_better):
    if lower_better:
        trials = sorted(
            trial_rows, key=lambda row: (row["평균 개선폭"], row["order"])
        )
    else:
        trials = sorted(
            trial_rows, key=lambda row: (-row["평균 개선폭"], row["order"])
        )

    y25, y26, avg = (
        f"2025 {display_name}",
        f"2026 {display_name}",
        f"평균 {display_name} 개선폭",
    )
    frame = pd.DataFrame([header_row, *trials])
    display = frame[["모델", "한글변수명", "2025", "2026", "평균 개선폭", "변수 수"]].copy()
    display = display.rename(
        columns={"2025": y25, "2026": y26, "평균 개선폭": avg}
    )
    display[y25] = display[y25].map(
        lambda value: format_metric_value(value, metric_key)
    )
    display[y26] = display[y26].map(
        lambda value: format_metric_value(value, metric_key)
    )
    display[avg] = display[avg].map(
        lambda value: format_improvement(value, metric_key)
    )
    return display


def format_summary_tables(rows):
    columns = [
        "모델",
        "추가 외부변수",
        "WAPE",
        "MdAPE",
        "Macro-F1",
        "Precision@Top20%",
        "변수 수",
    ]
    tables = {}
    for year in YEARS:
        display_rows = []
        for row in rows:
            metrics = row["metrics"][year]
            display_rows.append(
                {
                    "모델": row["모델"],
                    "추가 외부변수": row["추가 외부변수"],
                    "WAPE": format_metric_value(metrics["WAPE"], "WAPE"),
                    "MdAPE": format_metric_value(metrics["MdAPE"], "MdAPE"),
                    "Macro-F1": format_metric_value(
                        metrics["Macro_F1"], "Macro_F1"
                    ),
                    "Precision@Top20%": format_metric_value(
                        metrics["Precision"], "Precision"
                    ),
                    "변수 수": row["변수 수"],
                }
            )
        tables[year] = pd.DataFrame(display_rows)[columns]
    return tables


def print_stage_table(table_no, display_name, step, frame):
    title = f"표 {table_no}. {display_name} 최적 조합 - {step}단계"
    sheet = f"{display_name[:8]}-{step}"[:31]
    print(f"\n<{title}>\n{frame.to_string(index=False)}")
    return sheet, title, frame


def run_metric_forward(
    panel,
    base,
    labels,
    base_year,
    display_name,
    metric_key,
    lower_better,
    evaluate_cached,
    table_no,
):
    """단계마다 표 출력 → 선택 출력. (frames, next_table_no, ...) 반환."""
    current_year = base_year
    current_pred = None
    selected_names = []
    remaining = CANDIDATES.copy()
    stage_frames = []

    for step in range(1, MAX_ADDED + 1):
        header = {
            "모델": model_label(selected_names, labels),
            "한글변수명": "",
            "2025": current_year[2025][metric_key],
            "2026": current_year[2026][metric_key],
            "평균 개선폭": 0.0,
            "변수 수": len(base) + len(selected_names),
            "order": -1,
        }
        trials = []
        if remaining:
            for order, name in enumerate(remaining):
                features = base + selected_names + [name]
                pred = evaluate_cached(features)
                metrics = year_metrics(pred)
                if not both_years_improved(
                    current_year, metrics, metric_key, lower_better
                ):
                    continue
                trials.append(
                    {
                        "name": name,
                        "모델": f"+ {name}",
                        "한글변수명": labels[name],
                        "2025": metrics[2025][metric_key],
                        "2026": metrics[2026][metric_key],
                        "평균 개선폭": mean_improvement(
                            current_year, metrics, metric_key
                        ),
                        "변수 수": len(base) + len(selected_names) + 1,
                        "order": order,
                        "pred": pred,
                        "metrics": metrics,
                    }
                )

        frame = format_stage_table(
            header, trials, display_name, metric_key, lower_better
        )
        stage_frames.append(
            print_stage_table(table_no, display_name, step, frame)
        )
        table_no += 1

        if not trials:
            for empty_step in range(step + 1, MAX_ADDED + 1):
                empty = format_stage_table(
                    header, [], display_name, metric_key, lower_better
                )
                stage_frames.append(
                    print_stage_table(table_no, display_name, empty_step, empty)
                )
                table_no += 1
            break

        if lower_better:
            best = min(trials, key=lambda item: (item["평균 개선폭"], item["order"]))
        else:
            best = min(trials, key=lambda item: (-item["평균 개선폭"], item["order"]))

        selected_names.append(best["name"])
        remaining.remove(best["name"])
        current_pred = best["pred"]
        current_year = best["metrics"]
        print(
            f"  {step}단계 선택: {labels[best['name']]} "
            f"(평균 {display_name} 개선폭 "
            f"{format_improvement(best['평균 개선폭'], metric_key)})"
        )

    if current_pred is None:
        current_pred = evaluate_cached(base)
        current_year = base_year
        selected_names = []

    final_model = (
        model_label(selected_names, labels)
        if selected_names
        else "LightGBM (기준모델)"
    )
    print(f"\n  최종 {display_name} 최적 조합: {final_model}")
    return selected_names, current_pred, current_year, stage_frames, table_no


def main():
    print("Forward Selection 시작")
    panel = build_panel()
    print(f"패널·후보 준비 완료 (후보 {len(CANDIDATES)}개)")
    base = list(advanced.BASE_FEATURES)
    labels = {
        **{name: basic.CANDIDATES[name] for name in BASIC_CANDIDATES},
        **{name: advanced.CANDIDATES[name] for name in ADVANCED_CANDIDATES},
    }
    pred_cache = {}

    def evaluate_cached(features):
        key = tuple(features)
        if key not in pred_cache:
            pred_cache[key] = advanced.evaluate(panel, ALL_TARGETS, list(features))
        return pred_cache[key]

    base_pred = evaluate_cached(base)
    qoq_pred = advanced.evaluate_qoq(panel, ALL_TARGETS)
    base_year = year_metrics(base_pred)
    all_stage_frames = []
    summary_paths = []
    table_no = 1
    for display_name, metric_key, lower_better, purpose in METRIC_SPECS:
        print(f"\n[{display_name} 최적 조합] {purpose}")
        selected, pred, metrics, stage_frames, table_no = run_metric_forward(
            panel,
            base,
            labels,
            base_year,
            display_name,
            metric_key,
            lower_better,
            evaluate_cached,
            table_no,
        )
        all_stage_frames.extend(stage_frames)
        summary_paths.append(
            {
                "모델": f"{display_name} 최적 조합",
                "추가 외부변수": korean_label(selected, labels),
                "변수 수": len(base) + len(selected),
                "metrics": metrics if selected else base_year,
                "pred": pred,
            }
        )
    summary_rows = [
        {
            "모델": "QoQ (벤치마크)",
            "추가 외부변수": "",
            "변수 수": 2,
            "metrics": year_metrics(qoq_pred),
        },
        {
            "모델": "LightGBM (기준모델)",
            "추가 외부변수": "",
            "변수 수": len(base),
            "metrics": base_year,
        },
        *summary_paths,
    ]
    summary_tables = format_summary_tables(summary_rows)
    print(
        f"\n<표 {table_no}. 2025년 최적 조합 모델 성능>\n"
        f"{summary_tables[2025].to_string(index=False)}"
    )
    print(
        f"\n<표 {table_no + 1}. 2026년 최적 조합 모델 성능>\n"
        f"{summary_tables[2026].to_string(index=False)}"
    )
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(OUTPUT, engine="openpyxl") as writer:
        used = set()
        for sheet, _title, frame in all_stage_frames:
            name = sheet
            n = 1
            while name in used:
                n += 1
                name = f"{sheet}_{n}"[:31]
            used.add(name)
            frame.to_excel(writer, sheet_name=name, index=False)
        summary_tables[2025].to_excel(writer, sheet_name="2025최적", index=False)
        summary_tables[2026].to_excel(writer, sheet_name="2026최적", index=False)
    print(f"\n저장: {OUTPUT}")


if __name__ == "__main__":
    main()

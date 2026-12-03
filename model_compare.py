# -*- coding: utf-8 -*-
"""서울 상권 다음 분기 매출 예측: YoY·QoQ 성장률 중앙값 vs LightGBM."""

import os
import time
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd
import requests
from sklearn.metrics import f1_score

ROOT = Path(__file__).resolve().parent
MODEL_DIR = ROOT / "data/model"
SALES_CACHE = MODEL_DIR / "sales__2021_2026.parquet"
PANEL_CACHE = MODEL_DIR / "sales_panel__2021_2026.parquet"
SERVICE = "VwsmTrdarSelngQq"

API_COLUMNS = {
    "STDR_YYQU_CD": "기준_년분기_코드",
    "TRDAR_CD": "상권_코드",
    "TRDAR_CD_NM": "상권_코드_명",
    "SVC_INDUTY_CD": "서비스_업종_코드",
    "THSMON_SELNG_AMT": "당월_매출_금액",
    "THSMON_SELNG_CO": "당월_매출_건수",
}
FEATURES = [
    *(f"log_sales_lag{i}" for i in range(5)),
    "sales_qoq", "sales_yoy", "log_txn", "txn_yoy", "log_ticket", "ticket_yoy",
]
TEST_PERIODS = {
    2025: ["2025Q1", "2025Q2", "2025Q3", "2025Q4"],
    2026: ["2026Q1", "2026Q2"],
}
LGBM_PARAMS = {
    "n_estimators": 500, "num_leaves": 31, "learning_rate": 0.05,
    "min_child_samples": 30, "objective": "regression", "max_depth": -1,
    "reg_lambda": 0.0, "subsample": 1.0, "colsample_bytree": 1.0,
    "random_state": 42, "n_jobs": -1, "verbosity": -1,
    "deterministic": True, "force_col_wise": True,
}


def fetch_sales() -> pd.DataFrame:
    """원천 데이터가 없을 때만 서울시 API에서 최초 1회 다운로드."""
    try:
        from dotenv import load_dotenv
        load_dotenv(ROOT / ".env")
    except ImportError:
        pass
    key = os.getenv("SEOUL_OPEN_API_KEY", "").strip()
    if not key:
        raise EnvironmentError(".env에 SEOUL_OPEN_API_KEY를 설정하세요.")

    frames = []
    for start in range(1, 10**9, 1000):
        url = f"http://openapi.seoul.go.kr:8088/{key}/json/{SERVICE}/{start}/{start + 999}"
        for attempt in range(5):
            try:
                response = requests.get(url, timeout=60)
                response.raise_for_status()
                payload = response.json()
                result = payload.get("RESULT") or payload.get(SERVICE, {}).get("RESULT", {})
                code = result.get("CODE", "")
                if code and not code.startswith("INFO"):
                    raise ValueError(f"서울시 API: {code} {result.get('MESSAGE', '')}")
                break
            except (requests.RequestException, ValueError):
                if attempt == 4:
                    raise
                time.sleep(min(2 ** (attempt + 1), 30))

        block = payload.get(SERVICE, {})
        rows = block.get("row", [])
        if not rows:
            break
        frames.append(pd.DataFrame([rows] if isinstance(rows, dict) else rows))
        if start + 999 >= int(block.get("list_total_count", 0)) or len(rows) < 1000:
            break
        time.sleep(0.2)

    if not frames:
        raise ValueError("서울시 매출 API에 데이터가 없습니다.")
    raw = pd.concat(frames, ignore_index=True).rename(columns=API_COLUMNS)
    raw = raw[list(API_COLUMNS.values())].astype("string")
    period = raw["기준_년분기_코드"].str.replace(r"\.0$", "", regex=True)
    raw = raw.loc[period.between("20211", "20262")].copy()
    keys = ["기준_년분기_코드", "상권_코드", "서비스_업종_코드"]
    return raw.drop_duplicates(keys)


def make_panel(raw: pd.DataFrame) -> pd.DataFrame:
    """상권×분기 패널 및 LightGBM의 기존 11개 변수 생성."""
    raw = raw.copy()
    code = raw["기준_년분기_코드"].astype("string").str.replace(r"\.0$", "", regex=True)
    data = pd.DataFrame({
        "period": pd.PeriodIndex(code.str[:4] + "Q" + code.str[-1], freq="Q"),
        "market_code": raw["상권_코드"].astype("string").str.replace(r"\.0$", "", regex=True).to_numpy(),
        "market_name": raw["상권_코드_명"].to_numpy(),
        "industry": raw["서비스_업종_코드"].to_numpy(),
        "sales": pd.to_numeric(raw["당월_매출_금액"].astype("string").str.replace(",", "", regex=False), errors="coerce").to_numpy(),
        "txn": pd.to_numeric(raw["당월_매출_건수"].astype("string").str.replace(",", "", regex=False), errors="coerce").to_numpy(),
    })
    data = data.sort_values(["market_code", "period", "industry"])
    data = data.groupby(["market_code", "period"], as_index=False).agg(
        sales=("sales", "sum"), txn=("txn", "sum"), market_name=("market_name", "first")
    )
    markets = sorted(data["market_code"].unique())
    periods = pd.period_range("2021Q1", "2026Q2", freq="Q")
    index = pd.MultiIndex.from_product([markets, periods], names=["market_code", "period"])
    panel = data.set_index(["market_code", "period"]).reindex(index)
    group = panel.groupby(level=0)

    for i in range(5):
        panel[f"sales_lag{i}"] = group["sales"].shift(i)
        panel[f"log_sales_lag{i}"] = np.log1p(panel[f"sales_lag{i}"].clip(lower=0))
    panel["target_sales"] = group["sales"].shift(-1)
    panel["txn_lag4"] = group["txn"].shift(4)

    def growth(current, previous):
        return (current / previous - 1).where(previous > 0).replace([np.inf, -np.inf], np.nan)

    panel["sales_qoq"] = growth(panel["sales_lag0"], panel["sales_lag1"])
    panel["sales_yoy"] = growth(panel["sales_lag0"], panel["sales_lag4"])
    panel["log_txn"] = np.log1p(panel["txn"].clip(lower=0))
    panel["txn_yoy"] = growth(panel["txn"], panel["txn_lag4"])
    ticket = panel["sales"].div(panel["txn"].where(panel["txn"] > 0))
    ticket_old = panel["sales_lag4"].div(panel["txn_lag4"].where(panel["txn_lag4"] > 0))
    panel["log_ticket"] = np.log1p(ticket.clip(lower=0))
    panel["ticket_yoy"] = growth(ticket, ticket_old)

    base = panel[["sales_lag0", "sales_lag3", "sales_lag4", "target_sales"]]
    panel["eligible"] = base.gt(0).all(axis=1) & np.isfinite(base).all(axis=1)
    panel["target_period"] = panel.index.get_level_values("period") + 1
    return panel.reset_index()


def load_panel() -> pd.DataFrame:
    """Parquet 우선 사용. 없으면 API 수집 및 패널 생성 후 캐시."""
    if PANEL_CACHE.exists():
        panel = pd.read_parquet(PANEL_CACHE)
    else:
        if SALES_CACHE.exists():
            raw = pd.read_parquet(SALES_CACHE)
        else:
            raw = fetch_sales()
            MODEL_DIR.mkdir(parents=True, exist_ok=True)
            raw.to_parquet(SALES_CACHE, index=False)
        panel = make_panel(raw)
        MODEL_DIR.mkdir(parents=True, exist_ok=True)
        panel.assign(period=panel["period"].astype(str),
                     target_period=panel["target_period"].astype(str)).to_parquet(PANEL_CACHE, index=False)

    for col in ("period", "target_period"):
        panel[col] = pd.PeriodIndex(panel[col].astype(str), freq="Q")
    return panel


def add_growth_baselines(panel: pd.DataFrame) -> pd.DataFrame:
    """목표 분기와 같은 분기의 과거 1·2·3년 성장률 중앙값 사용."""
    panel = panel.set_index(["market_code", "period"]).sort_index().copy()
    sales = panel["sales"]
    group = sales.groupby(level=0)
    for name, lag in (("yoy", 4), ("qoq", 1)):
        rate = (sales / group.shift(lag) - 1).replace([np.inf, -np.inf], np.nan)
        old = pd.concat([rate.groupby(level=0).shift(k) for k in (3, 7, 11)], axis=1)
        panel[f"historical_{name}"] = old.median(axis=1).where(old.notna().all(axis=1))
    return panel.reset_index()


def predict_year(panel: pd.DataFrame, targets: list[str]) -> pd.DataFrame:
    outputs = []
    for quarter in targets:
        target = pd.Period(quarter, freq="Q")
        train = panel.loc[panel["eligible"] & panel["target_period"].between(pd.Period("2022Q2"), target - 1)]
        test = panel.loc[panel["eligible"] & panel["target_period"].eq(target)].dropna(
            subset=["historical_yoy", "historical_qoq"]
        )
        if train.empty or test.empty:
            raise ValueError(f"{quarter}: 학습 또는 예측 표본이 없습니다.")

        model = lgb.LGBMRegressor(**LGBM_PARAMS)
        model.fit(train[FEATURES], np.log1p(train["target_sales"]))
        predicted = np.maximum(0, np.expm1(model.predict(test[FEATURES])))
        outputs.append(pd.DataFrame({
            "market_code": test["market_code"].to_numpy(),
            "target_period": quarter,
            "y_true": test["target_sales"].to_numpy(dtype=float),
            "sales_lag3": test["sales_lag3"].to_numpy(dtype=float),
            "pred_yoy": (test["sales_lag3"] * (1 + test["historical_yoy"])).to_numpy(dtype=float),
            "pred_qoq": (test["sales_lag0"] * (1 + test["historical_qoq"])).to_numpy(dtype=float),
            "pred_lgbm": predicted,
        }))
    return pd.concat(outputs, ignore_index=True)


def results_table(results: pd.DataFrame) -> pd.DataFrame:
    actual = results["y_true"].to_numpy(dtype=float)
    last_year = results["sales_lag3"].to_numpy(dtype=float)
    rows = []
    for name, column, n_features in (("YoY", "pred_yoy", 2), ("QoQ", "pred_qoq", 2),
                                      ("LightGBM", "pred_lgbm", 11)):
        predicted = results[column].to_numpy(dtype=float)
        precisions = []
        for _, frame in results.groupby("target_period"):
            n = max(1, int(len(frame) * 0.2))
            codes = frame["market_code"].astype(str).to_numpy()
            true_growth = frame["y_true"].to_numpy() / frame["sales_lag3"].to_numpy() - 1
            pred_growth = frame[column].to_numpy() / frame["sales_lag3"].to_numpy() - 1
            truth = set(codes[np.lexsort((codes, -true_growth))[:n]])
            selection = set(codes[np.lexsort((codes, -pred_growth))[:n]])
            precisions.append(len(truth & selection) / n)
        rows.append({
            "모델": name,
            "WAPE": f"{np.abs(actual - predicted).sum() / actual.sum():.2%}",
            "MdAPE": f"{np.median(np.abs(actual - predicted) / actual):.2%}",
            "Macro-F1": f"{f1_score(actual > last_year, predicted > last_year, average='macro', zero_division=0):.4f}",
            "Precision@Top20%": f"{np.mean(precisions):.2%}",
            "변수 수": n_features,
            "표본 수": len(results),
        })
    return pd.DataFrame(
        rows,
        columns=[
            "모델", "WAPE", "MdAPE", "Macro-F1", "Precision@Top20%", "변수 수", "표본 수",
        ],
    )


if __name__ == "__main__":
    print("기준 모델 비교 시작")
    panel = add_growth_baselines(load_panel())
    print("패널 로드 완료")
    out = ROOT / "outputs" / "model_compare_results.xlsx"
    out.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(out, engine="openpyxl") as writer:
        for index, (year, targets) in enumerate(TEST_PERIODS.items(), start=1):
            table = results_table(predict_year(panel, targets))
            print(f"\n<표 {index}. {year}년 모델별 성능 비교>")
            print(table.to_string(index=False))
            table.to_excel(writer, sheet_name=f"{year}년", index=False)
    print(f"\n저장: {out}")

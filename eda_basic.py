# -*- coding: utf-8 -*-
"""서울 상권 Basic EDA: 외부변수 20개 스크리닝."""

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
BASIC_DIR = ROOT / "data/basic"
SALES_PANEL = MODEL_DIR / "sales_panel__2021_2026.parquet"
OUTPUT = ROOT / "outputs/eda_basic_results.xlsx"
DATA_FILES = {
    "sales": MODEL_DIR / "sales__2021_2026.parquet",
    "store": BASIC_DIR / "store__2021_2026.parquet",
    "flpop": BASIC_DIR / "floating_pop__2021_2026.parquet",
    "work": BASIC_DIR / "workplace_pop__2021_2026.parquet",
    "repop": BASIC_DIR / "resident_pop__2021_2026.parquet",
    "change": BASIC_DIR / "change_index__2021_2026.parquet",
    "facility": BASIC_DIR / "facility__2021_2026.parquet",
    "apartment": BASIC_DIR / "apartment__2021_2026.parquet",
}
SALES_API = "VwsmTrdarSelngQq"
SOURCES = {
    "store": "VwsmTrdarStorQq",
    "flpop": "VwsmTrdarFlpopQq",
    "work": "VwsmTrdarWrcPopltnQq",
    "repop": "VwsmTrdarRepopQq",
    "change": "VwsmTrdarIxQq",
    "facility": "VwsmTrdarFcltyQq",
    "apartment": "InfoTrdarAptQq",
}
CANDIDATES = {
    "log_sales_store_co": "점포수_log",
    "sales_store_yoy": "점포수_YoY",
    "log_sales_per_store": "점포당매출액_log",
    "close_rate": "폐업률",
    "franchise_share": "프랜차이즈비중",
    "log_flpop": "유동인구_log",
    "flpop_yoy": "유동인구_YoY",
    "flpop_weekend_share": "유동인구_주말비중",
    "flpop_lunch_share": "유동인구_점심시간비중",
    "log_work": "직장인구_log",
    "work_yoy": "직장인구_YoY",
    "work_repop_ratio": "직장인구_상주인구비중",
    "log_repop": "상주인구_log",
    "repop_yoy": "상주인구_YoY",
    "opr_sale_mt": "운영영업개월평균",
    "cls_sale_mt": "폐업영업개월평균",
    "log_facility": "집객시설수_log",
    "transport_co": "교통시설수",
    "log_apt_price": "아파트평균시세_log",
    "log_apt_hshld": "아파트가구수_log",
}
BASE_FEATURES = [
    *(f"log_sales_lag{i}" for i in range(5)),
    "sales_qoq", "sales_yoy", "log_txn", "txn_yoy", "log_ticket", "ticket_yoy",
]
MODEL_PARAMS = dict(
    n_estimators=500, num_leaves=31, learning_rate=0.05, min_child_samples=30,
    objective="regression", max_depth=-1, reg_lambda=0.0, subsample=1.0,
    colsample_bytree=1.0, random_state=42, n_jobs=-1, verbosity=-1,
    deterministic=True, force_col_wise=True,
)
TEST_PERIODS = {2025: [f"2025Q{i}" for i in range(1, 5)],
                2026: ["2026Q1", "2026Q2"]}


def number(series):
    return pd.to_numeric(series.astype("string").str.replace(",", "", regex=False), errors="coerce")


def ratio(a, b):
    return (a / b - 1).where(b > 0).replace([np.inf, -np.inf], np.nan)


def share(a, b):
    return (a / b).where(b > 0).replace([np.inf, -np.inf], np.nan)


def fetch_api(service):
    """API 원본을 전체 페이지 수집. 기존 캐시가 있으면 호출하지 않음."""
    try:
        from dotenv import load_dotenv
        load_dotenv(ROOT / ".env")
    except ImportError:
        pass
    key = os.getenv("SEOUL_OPEN_API_KEY", "").strip()
    if not key:
        raise EnvironmentError(".env에 SEOUL_OPEN_API_KEY를 설정하세요.")

    pages = []
    for start in range(1, 10**9, 1000):
        url = f"http://openapi.seoul.go.kr:8088/{key}/json/{service}/{start}/{start + 999}"
        for attempt in range(5):
            try:
                response = requests.get(url, timeout=60)
                response.raise_for_status()
                payload = response.json()
                result = payload.get("RESULT") or payload.get(service, {}).get("RESULT", {})
                code = result.get("CODE", "")
                if code and not code.startswith("INFO"):
                    raise RuntimeError(f"{service}: {code} {result.get('MESSAGE', '')}")
                break
            except (requests.RequestException, ValueError):
                if attempt == 4:
                    raise
                time.sleep(min(2 ** (attempt + 1), 30))
        block = payload.get(service, {})
        rows = block.get("row", [])
        if not rows:
            break
        pages.append(pd.DataFrame([rows] if isinstance(rows, dict) else rows))
        total = int(block.get("list_total_count", 0))
        if start + 999 >= total or len(rows) < 1000:
            break
        time.sleep(0.2)
    if not pages:
        raise ValueError(f"{service}: 수집된 데이터가 없습니다.")
    raw = pd.concat(pages, ignore_index=True)
    code = raw["STDR_YYQU_CD"].astype("string").str.replace(r"\.0$", "", regex=True)
    return raw.loc[code.between("20211", "20262")].copy()


def load_raw(key, service=None):
    path = DATA_FILES[key]
    if path.exists():
        return pd.read_parquet(path)
    service = service or (SALES_API if key == "sales" else SOURCES[key])
    raw = fetch_api(service)
    if key == "sales":
        raw = raw.rename(columns={
            "STDR_YYQU_CD": "기준_년분기_코드", "TRDAR_CD": "상권_코드",
            "TRDAR_CD_NM": "상권_코드_명", "SVC_INDUTY_CD": "서비스_업종_코드",
            "THSMON_SELNG_AMT": "당월_매출_금액", "THSMON_SELNG_CO": "당월_매출_건수",
        })
        raw = raw[["기준_년분기_코드", "상권_코드", "상권_코드_명", "서비스_업종_코드",
                   "당월_매출_금액", "당월_매출_건수"]].drop_duplicates(
            ["기준_년분기_코드", "상권_코드", "서비스_업종_코드"])
    path.parent.mkdir(parents=True, exist_ok=True)
    raw.to_parquet(path, index=False)
    return raw


def make_sales_panel(raw):
    """sales_model_compare와 동일한 상권×분기 11개 기준변수 구성."""
    code = raw["기준_년분기_코드"].astype("string").str.replace(r"\.0$", "", regex=True)
    data = pd.DataFrame({
        "period": pd.PeriodIndex(code.str[:4] + "Q" + code.str[-1], freq="Q"),
        "market_code": raw["상권_코드"].astype("string").str.replace(r"\.0$", "", regex=True).to_numpy(),
        "market_name": raw["상권_코드_명"].to_numpy(),
        "industry": raw["서비스_업종_코드"].to_numpy(),
        "sales": number(raw["당월_매출_금액"]).to_numpy(),
        "txn": number(raw["당월_매출_건수"]).to_numpy(),
    })
    data = data.sort_values(["market_code", "period", "industry"])
    data = data.groupby(["market_code", "period"], as_index=False).agg(
        sales=("sales", "sum"), txn=("txn", "sum"), market_name=("market_name", "first"))
    index = pd.MultiIndex.from_product(
        [sorted(data["market_code"].unique()), pd.period_range("2021Q1", "2026Q2", freq="Q")],
        names=["market_code", "period"])
    panel = data.set_index(["market_code", "period"]).reindex(index)
    group = panel.groupby(level=0)
    for i in range(5):
        panel[f"sales_lag{i}"] = group["sales"].shift(i)
        panel[f"log_sales_lag{i}"] = np.log1p(panel[f"sales_lag{i}"].clip(lower=0))
    panel["target_sales"] = group["sales"].shift(-1)
    panel["txn_lag4"] = group["txn"].shift(4)
    panel["sales_qoq"] = ratio(panel["sales_lag0"], panel["sales_lag1"])
    panel["sales_yoy"] = ratio(panel["sales_lag0"], panel["sales_lag4"])
    panel["log_txn"] = np.log1p(panel["txn"].clip(lower=0))
    panel["txn_yoy"] = ratio(panel["txn"], panel["txn_lag4"])
    ticket = share(panel["sales"], panel["txn"])
    ticket_lag4 = share(panel["sales_lag4"], panel["txn_lag4"])
    panel["log_ticket"] = np.log1p(ticket.clip(lower=0))
    panel["ticket_yoy"] = ratio(ticket, ticket_lag4)
    required = panel[["sales_lag0", "sales_lag3", "sales_lag4", "target_sales"]]
    panel["eligible"] = required.gt(0).all(axis=1) & np.isfinite(required).all(axis=1)
    panel["target_period"] = panel.index.get_level_values("period") + 1
    return panel.reset_index()


def load_sales_panel():
    if SALES_PANEL.exists():
        panel = pd.read_parquet(SALES_PANEL)
    else:
        panel = make_sales_panel(load_raw("sales"))
        SALES_PANEL.parent.mkdir(parents=True, exist_ok=True)
        panel.assign(period=panel["period"].astype(str),
                     target_period=panel["target_period"].astype(str)).to_parquet(SALES_PANEL, index=False)
    for col in ("period", "target_period"):
        panel[col] = pd.PeriodIndex(panel[col].astype(str), freq="Q")
    panel["market_code"] = panel["market_code"].astype(str)
    return panel


def market_period(raw):
    code = raw["STDR_YYQU_CD"].astype("string").str.replace(r"\.0$", "", regex=True)
    return pd.DataFrame({
        "market_code": raw["TRDAR_CD"].astype("string").str.replace(r"\.0$", "", regex=True),
        "period": pd.PeriodIndex(code.str[:4] + "Q" + code.str[-1], freq="Q"),
    }, index=raw.index)


def unique_keys(df):
    keys = ["market_code", "period"]
    df = df.drop_duplicates()
    if df.duplicated(keys).any():
        raise ValueError("상권×분기 중복 데이터가 있습니다.")
    return df


def add_yoy(df, column, new_column):
    """분기 누락 시 다른 분기를 참조하지 않도록 정확히 4분기 전 키로 결합."""
    prev = df[["market_code", "period", column]].copy()
    prev["period"] += 4
    prev = prev.rename(columns={column: "_prior"})
    df = df.merge(prev, on=["market_code", "period"], how="left", validate="one_to_one")
    df[new_column] = ratio(df[column], df["_prior"])
    return df.drop(columns="_prior")


def make_candidates(sales_panel, industry_codes):
    """7개 API → 20개 수치형 후보. 원본 결측은 NaN 유지."""
    parts = {}
    for key, service in SOURCES.items():
        raw = load_raw(key, service)
        frame = market_period(raw)
        if key == "store":
            frame["industry"] = raw["SVC_INDUTY_CD"].astype("string").str.upper()
            frame["store"] = number(raw["STOR_CO"])
            frame["franchise"] = number(raw["FRC_STOR_CO"])
            frame["closed"] = number(raw["CLSBIZ_STOR_CO"])
            frame = frame.drop_duplicates()
            if frame.duplicated(["market_code", "period", "industry"]).any():
                raise ValueError("점포 데이터: 상권×분기×업종 키가 중복됩니다.")
            frame = frame.loc[frame["industry"].isin(industry_codes)]
            frame = (frame.groupby(["market_code", "period"])[["store", "franchise", "closed"]]
                     .sum(min_count=1).reset_index()
                     .rename(columns={"store": "sales_store_co", "franchise": "sales_frc_co",
                                      "closed": "sales_close_co"}))
            frame["log_sales_store_co"] = np.log1p(frame["sales_store_co"].clip(lower=0))
            frame["close_rate"] = share(frame["sales_close_co"], frame["sales_store_co"])
            frame["franchise_share"] = share(frame["sales_frc_co"], frame["sales_store_co"])
            frame = add_yoy(frame, "sales_store_co", "sales_store_yoy")
        elif key == "flpop":
            frame["flpop"] = number(raw["TOT_FLPOP_CO"])
            weekend = number(raw["SAT_FLPOP_CO"]) + number(raw["SUN_FLPOP_CO"])
            frame["log_flpop"] = np.log1p(frame["flpop"].clip(lower=0))
            frame["flpop_weekend_share"] = share(weekend, frame["flpop"])
            frame["flpop_lunch_share"] = share(number(raw["TMZON_11_14_FLPOP_CO"]), frame["flpop"])
            frame = add_yoy(unique_keys(frame), "flpop", "flpop_yoy")
        elif key == "work":
            frame["work"] = number(raw["TOT_WRC_POPLTN_CO"])
            frame["log_work"] = np.log1p(frame["work"].clip(lower=0))
            frame = add_yoy(unique_keys(frame), "work", "work_yoy")
        elif key == "repop":
            frame["repop"] = number(raw["TOT_REPOP_CO"])
            frame["log_repop"] = np.log1p(frame["repop"].clip(lower=0))
            frame = add_yoy(unique_keys(frame), "repop", "repop_yoy")
        elif key == "change":
            frame["opr_sale_mt"] = number(raw["OPR_SALE_MT_AVRG"])
            frame["cls_sale_mt"] = number(raw["CLS_SALE_MT_AVRG"])
        elif key == "facility":
            frame["log_facility"] = np.log1p(number(raw["VIATR_FCLTY_CO"]).clip(lower=0))
            cols = [c for c in ("SUBWAY_STATN_CO", "BUS_STTN_CO", "BUS_TRMINL_CO", "RLROAD_STATN_CO")
                    if c in raw.columns]
            frame["transport_co"] = (pd.concat([number(raw[c]) for c in cols], axis=1)
                                     .sum(axis=1, min_count=1) if cols else np.nan)
        elif key == "apartment":
            frame["log_apt_price"] = np.log1p(number(raw["AVRG_MKTC"]).clip(lower=0))
            cols = ["AE_66_SQMT_BELO_HSHLD_CO", "AE_66_SQMT_HSHLD_CO", "AE_99_SQMT_HSHLD_CO",
                    "AE_132_SQMT_HSHLD_CO", "AE_165_SQMT_HSHLD_CO"]
            households = pd.concat([number(raw[c]) for c in cols], axis=1).sum(axis=1, min_count=5)
            frame["log_apt_hshld"] = np.log1p(households.clip(lower=0))
        extra = [key] if key in ("work", "repop") else []
        parts[key] = unique_keys(frame[["market_code", "period"] + [c for c in CANDIDATES if c in frame] + extra])

    features = parts["store"]
    for key in list(SOURCES)[1:]:
        features = features.merge(parts[key], on=["market_code", "period"], how="outer", validate="one_to_one")
    features["work_repop_ratio"] = share(features["work"], features["repop"])
    sales = sales_panel[["market_code", "period", "sales"]]
    features = features.merge(sales, on=["market_code", "period"], how="left", validate="one_to_one")
    features["log_sales_per_store"] = np.log1p(
        share(features["sales"], features["log_sales_store_co"].pipe(np.expm1)).clip(lower=0))
    return features[["market_code", "period", *CANDIDATES]]



def evaluate(panel, targets, columns):
    """타깃 분기마다 학습구간을 늘리는 Expanding Window Walk-Forward."""
    frames = []
    for quarter in targets:
        target = pd.Period(quarter, freq="Q")
        train = panel.loc[panel["eligible"] & panel["target_period"].between(pd.Period("2022Q2"), target - 1)]
        test = panel.loc[panel["eligible"] & panel["same_sample"] & panel["target_period"].eq(target)]
        if train.empty or test.empty:
            raise ValueError(f"{quarter}: 학습 또는 평가 데이터가 없습니다.")
        model = lgb.LGBMRegressor(**MODEL_PARAMS)
        model.fit(train[columns].replace([np.inf, -np.inf], np.nan), np.log1p(train["target_sales"]))
        pred = np.maximum(0, np.expm1(model.predict(test[columns].replace([np.inf, -np.inf], np.nan))))
        frames.append(pd.DataFrame({
            "market_code": test["market_code"].to_numpy(), "target_period": quarter,
            "y_true": test["target_sales"].to_numpy(dtype=float),
            "sales_lag3": test["sales_lag3"].to_numpy(dtype=float), "y_pred": pred,
        }))
    return pd.concat(frames, ignore_index=True)


def evaluate_qoq(panel, targets):
    """QoQ 벤치마크: 매출액_lag0 × (1 + 과거3개년QoQ성장률중앙값). 동일 공통 표본."""
    frames = []
    for quarter in targets:
        target = pd.Period(quarter, freq="Q")
        test = panel.loc[panel["eligible"] & panel["same_sample"] & panel["target_period"].eq(target)]
        if test.empty:
            raise ValueError(f"{quarter}: 평가 데이터가 없습니다.")
        pred = (test["sales_lag0"] * (1 + test["historical_qoq"])).to_numpy(dtype=float)
        frames.append(pd.DataFrame({
            "market_code": test["market_code"].to_numpy(), "target_period": quarter,
            "y_true": test["target_sales"].to_numpy(dtype=float),
            "sales_lag3": test["sales_lag3"].to_numpy(dtype=float), "y_pred": pred,
        }))
    return pd.concat(frames, ignore_index=True)


def metrics(predictions):
    actual = predictions["y_true"].to_numpy(dtype=float)
    predicted = predictions["y_pred"].to_numpy(dtype=float)
    previous = predictions["sales_lag3"].to_numpy(dtype=float)
    precision = []
    for _, df in predictions.groupby("target_period"):
        n = max(1, int(len(df) * 0.2))
        codes = df["market_code"].astype(str).to_numpy()
        real_growth = df["y_true"].to_numpy() / df["sales_lag3"].to_numpy() - 1
        estimated_growth = df["y_pred"].to_numpy() / df["sales_lag3"].to_numpy() - 1
        true_top = set(codes[np.lexsort((codes, -real_growth))[:n]])
        pred_top = set(codes[np.lexsort((codes, -estimated_growth))[:n]])
        precision.append(len(true_top & pred_top) / n)
    return dict(
        WAPE=np.abs(actual - predicted).sum() / actual.sum(),
        MdAPE=np.median(np.abs(actual - predicted) / actual),
        Macro_F1=f1_score(actual > previous, predicted > previous, average="macro", zero_division=0),
        Precision=np.mean(precision),
        N=len(predictions),
    )


def display_year(year, lgbm, qoq, rows):
    """절대성능·개선폭. 상단 고정: QoQ → LightGBM."""
    metrics_cols = ["WAPE", "MdAPE", "Macro_F1", "Precision"]
    lgbm_name, qoq_name = "LightGBM (기준모델)", "QoQ (벤치마크)"
    fixed_names = (qoq_name, lgbm_name)
    fixed = pd.DataFrame([
        {"변수명": qoq_name, "한글변수명": "", **qoq, "변수 수": 2, "결측률": np.nan},
        {"변수명": lgbm_name, "한글변수명": "", **lgbm, "변수 수": 11, "결측률": np.nan},
    ])
    cand = pd.DataFrame(rows).sort_values("WAPE", ascending=True, kind="mergesort")
    cand["변수 수"] = 12
    perf = pd.concat([fixed, cand], ignore_index=True)

    lift_fixed = pd.DataFrame([
        {"변수명": qoq_name, "한글변수명": "", **{c: qoq[c] for c in metrics_cols}},
        {"변수명": lgbm_name, "한글변수명": "", **{c: lgbm[c] for c in metrics_cols}},
    ])
    lift_cand = cand[["변수명", "한글변수명"]].copy()
    for col in metrics_cols:
        lift_cand[col] = cand[col].to_numpy() - lgbm[col]
    lift_cand = lift_cand.sort_values("WAPE", ascending=True, kind="mergesort")
    lift_cand["변수명"] = lift_cand["변수명"].map(lambda x: f"+ {x}")

    absolute = perf[["변수명", "한글변수명", *metrics_cols, "변수 수", "N", "결측률"]].copy()
    absolute["변수명"] = absolute["변수명"].map(
        lambda x: x if x in fixed_names else f"+ {x}")
    absolute = absolute.rename(columns={"Macro_F1": "Macro-F1", "Precision": "Precision@Top20%", "N": "표본 수"})
    for col in ("WAPE", "MdAPE", "Precision@Top20%"):
        absolute[col] = absolute[col].map(lambda x: f"{x:.2%}")
    absolute["Macro-F1"] = absolute["Macro-F1"].map(lambda x: f"{x:.4f}")
    absolute["결측률"] = absolute["결측률"].map(
        lambda x: "" if pd.isna(x) else f"{x:.1%}")

    lift_fixed_fmt = lift_fixed.copy()
    lift_cand_fmt = lift_cand.copy()
    for col in ("WAPE", "MdAPE", "Precision"):
        lift_fixed_fmt[col] = lift_fixed_fmt[col].map(lambda x: f"{x:.2%}")
        lift_cand_fmt[col] = lift_cand_fmt[col].map(lambda x: f"{x * 100:+.2f}%p")
    lift_fixed_fmt["Macro_F1"] = lift_fixed_fmt["Macro_F1"].map(lambda x: f"{x:.4f}")
    lift_cand_fmt["Macro_F1"] = lift_cand_fmt["Macro_F1"].map(lambda x: f"{x:+.4f}")
    improvement = pd.concat([lift_fixed_fmt, lift_cand_fmt], ignore_index=True).rename(
        columns={"Macro_F1": "Macro-F1", "Precision": "Precision@Top20%"})

    table_no = {2025: 1, 2026: 3}[year]
    print(f"\n<표 {table_no}. {year}년 절대 성능>")
    print(absolute.to_string(index=False))
    print(f"\n<표 {table_no + 1}. {year}년 개선폭>")
    print(improvement.to_string(index=False))
    return absolute, improvement


def main():
    print("Basic EDA 시작")
    panel = load_sales_panel()
    sales_raw = load_raw("sales")
    industry_codes = set(sales_raw["서비스_업종_코드"].dropna().astype(str).str.upper())
    candidate_df = make_candidates(panel, industry_codes)
    panel = panel.merge(candidate_df, on=["market_code", "period"], how="left", validate="one_to_one")
    indexed = panel.set_index(["market_code", "period"]).sort_index()
    s = indexed["sales"]
    g = s.groupby(level=0)
    valid = []
    hist_medians = {}
    for name, lag in (("yoy", 4), ("qoq", 1)):
        rates = ratio(s, g.shift(lag))
        hist = pd.concat([rates.groupby(level=0).shift(k) for k in (3, 7, 11)], axis=1)
        valid.append(hist.notna().all(axis=1))
        hist_medians[name] = hist.median(axis=1).where(hist.notna().all(axis=1))
    keys = pd.MultiIndex.from_frame(panel[["market_code", "period"]])
    panel["same_sample"] = keys.map((valid[0] & valid[1]).to_dict()).fillna(False).to_numpy(dtype=bool)
    panel["historical_qoq"] = keys.map(hist_medians["qoq"].to_dict()).to_numpy(dtype=float)
    print(f"패널·후보변수 준비 완료 (후보 {len(CANDIDATES)}개)")

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(OUTPUT, engine="openpyxl") as writer:
        for year, targets in TEST_PERIODS.items():
            print(f"\n[{year}년] 평가 시작")
            lgbm_pred = evaluate(panel, targets, BASE_FEATURES)
            qoq_pred = evaluate_qoq(panel, targets)
            if not lgbm_pred[["market_code", "target_period"]].equals(
                    qoq_pred[["market_code", "target_period"]]):
                raise ValueError("QoQ 평가 표본이 LightGBM과 다릅니다.")
            lgbm = metrics(lgbm_pred)
            qoq = metrics(qoq_pred)
            rows = []
            test_mask = panel["eligible"] & panel["same_sample"] & panel["target_period"].isin(
                [pd.Period(t, freq="Q") for t in targets])
            for name, korean in CANDIDATES.items():
                prediction = evaluate(panel, targets, BASE_FEATURES + [name])
                if not lgbm_pred[["market_code", "target_period"]].equals(
                        prediction[["market_code", "target_period"]]):
                    raise ValueError(f"{name}: 평가 표본이 기준 모델과 다릅니다.")
                rows.append({"변수명": name, "한글변수명": korean,
                             **metrics(prediction), "결측률": panel.loc[test_mask, name].isna().mean()})
            absolute, improvement = display_year(year, lgbm, qoq, rows)
            absolute.to_excel(writer, sheet_name=f"{year}_절대성능", index=False)
            improvement.to_excel(writer, sheet_name=f"{year}_개선폭", index=False)
    print(f"\n저장: {OUTPUT}")


if __name__ == "__main__":
    main()

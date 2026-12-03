"""서울 상권 Advanced EDA: 외부변수 12개 스크리닝."""

from pathlib import Path

import geopandas as gpd
import lightgbm as lgb
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from sklearn.metrics import f1_score

ROOT = Path(__file__).resolve().parent
MODEL_DIR = ROOT / "data" / "model"
BASIC_DIR = ROOT / "data" / "basic"
ADVANCED_DIR = ROOT / "data" / "advanced"
OUTPUT = ROOT / "outputs" / "eda_advanced_results.xlsx"

PANEL_FILE = MODEL_DIR / "sales_panel__2021_2026.parquet"
SALES_FILE = MODEL_DIR / "sales__2021_2026.parquet"
STORE_FILE = BASIC_DIR / "store__2021_2026.parquet"
STORE_FEATURES_FILE = ADVANCED_DIR / "store_features__2021_2026.parquet"
LANDPRICE_FILE = ADVANCED_DIR / "landprice__2021_2026.parquet"
MARKET_PNU_FILE = ADVANCED_DIR / "market_pnu.parquet"
SUBWAY_FILE = ADVANCED_DIR / "subway_ridership__2021_2026.parquet"
BUS_DAILY_FILE = ADVANCED_DIR / "bus_ridership__2021_2026.parquet"
BUS_FILE = ADVANCED_DIR / "bus_ridership_compressed__2021_2026.parquet"
SUBWAY_XY_FILE = ADVANCED_DIR / "subway_station_xy.parquet"
BUS_XY_FILE = ADVANCED_DIR / "bus_stop_xy.parquet"
BOUNDARY_FILE = ADVANCED_DIR / "area_market_boundary.parquet"

BASE_FEATURES = [
    *(f"log_sales_lag{i}" for i in range(5)),
    "sales_qoq",
    "sales_yoy",
    "log_txn",
    "txn_yoy",
    "log_ticket",
    "ticket_yoy",
]

CANDIDATES = {
    "log_subway_boardings": "지하철승하차인원_log",
    "subway_boardings_yoy": "지하철승하차인원_YoY",
    "subway_weekend_share": "지하철승하차인원_주말비중",
    "log_bus_boardings": "버스승하차인원_log",
    "bus_boardings_yoy": "버스승하차인원_YoY",
    "bus_weekend_share": "버스승하차인원_주말비중",
    "log_landprice_median": "개별공시지가중앙값_log",
    "landprice_median_yoy": "개별공시지가중앙값_YoY",
    "log_store_density": "점포밀집도_log",
    "open_rate": "개업률",
    "net_open_rate": "순개업률",
    "industry_diversity": "업종다양성",
}

MODEL_PARAMS = dict(
    n_estimators=500,
    num_leaves=31,
    learning_rate=0.05,
    min_child_samples=30,
    objective="regression",
    max_depth=-1,
    reg_lambda=0.0,
    subsample=1.0,
    colsample_bytree=1.0,
    random_state=42,
    n_jobs=-1,
    verbosity=-1,
    deterministic=True,
    force_col_wise=True,
)

TEST_PERIODS = {
    2025: [f"2025Q{i}" for i in range(1, 5)],
    2026: ["2026Q1", "2026Q2"],
}


def require_file(path):
    if not path.exists():
        raise FileNotFoundError(f"필요한 파일이 없습니다: {path.relative_to(ROOT)}")
    return path


def number(series):
    return pd.to_numeric(
        series.astype("string").str.replace(",", "", regex=False),
        errors="coerce",
    )


def ratio(current, previous):
    return (current / previous - 1).where(previous > 0).replace(
        [np.inf, -np.inf], np.nan
    )


def share(numerator, denominator):
    return (numerator / denominator).where(denominator > 0).replace(
        [np.inf, -np.inf], np.nan
    )


def normalize_code(series):
    return (
        series.astype("string")
        .str.strip()
        .str.replace(r"\.0$", "", regex=True)
        .replace({"": pd.NA, "<NA>": pd.NA, "nan": pd.NA, "None": pd.NA})
    )


def normalize_line(series):
    return (
        series.astype("string")
        .str.strip()
        .str.replace(r"\([^)]*\)", "", regex=True)
        .str.replace("수도권", "", regex=False)
        .str.replace(r"\s+", "", regex=True)
    )


def normalize_station(series):
    return (
        series.astype("string")
        .str.strip()
        .str.replace(r"\([^)]*\)", "", regex=True)
        .str.replace(r"\s+", "", regex=True)
        .str.replace(r"역$", "", regex=True)
    )


def period_from_code(series):
    code = normalize_code(series)
    quarter_format = code.str.fullmatch(r"\d{4}Q[1-4]", na=False)
    period_text = code.str[:4] + "Q" + code.str[-1]
    period_text = period_text.where(~quarter_format, code)
    return pd.PeriodIndex(period_text, freq="Q")


def load_sales_panel():
    panel = pd.read_parquet(require_file(PANEL_FILE))
    required = BASE_FEATURES + [
        "market_code",
        "period",
        "target_period",
        "sales",
        "sales_lag0",
        "sales_lag3",
        "target_sales",
        "eligible",
    ]
    missing = [column for column in required if column not in panel.columns]
    if missing:
        raise ValueError(f"sales_panel 필수 열 누락: {missing}")
    panel = panel.copy()
    panel["market_code"] = normalize_code(panel["market_code"])
    panel["period"] = pd.PeriodIndex(panel["period"].astype(str), freq="Q")
    panel["target_period"] = pd.PeriodIndex(
        panel["target_period"].astype(str), freq="Q"
    )
    return panel


def load_market_boundary():
    boundary = gpd.read_parquet(require_file(BOUNDARY_FILE))
    boundary = boundary[["market_code", "geometry"]].copy()
    boundary = gpd.GeoDataFrame(
        boundary, geometry="geometry", crs=boundary.crs
    )
    if boundary.crs is None:
        boundary = boundary.set_crs("EPSG:5181")
    elif boundary.crs.to_epsg() != 5181:
        boundary = boundary.to_crs("EPSG:5181")
    boundary["market_code"] = normalize_code(boundary["market_code"])
    boundary = boundary.dropna(subset=["market_code"])
    boundary = boundary.loc[
        boundary.geometry.notna() & ~boundary.geometry.is_empty
    ].drop_duplicates("market_code")
    if boundary.empty:
        raise ValueError("상권 경계 데이터가 비어 있습니다.")
    return boundary


def map_points_to_market(points, key_columns, lon_col, lat_col, boundary):
    work = points[key_columns + [lon_col, lat_col]].copy()
    for column in key_columns:
        work[column] = (
            normalize_code(work[column])
            if column.endswith("_key")
            else work[column]
        )
    work["_x"] = number(work[lon_col])
    work["_y"] = number(work[lat_col])
    work = work.dropna(subset=key_columns + ["_x", "_y"])
    work = work.drop_duplicates(key_columns).reset_index(drop=True)
    if work.empty:
        raise ValueError("좌표 데이터가 비어 있습니다.")
    work["_point_id"] = np.arange(len(work))

    geographic = (
        work["_x"].between(-180, 180).all()
        and work["_y"].between(-90, 90).all()
    )
    point_crs = "EPSG:4326" if geographic else boundary.crs
    point_geometry = gpd.points_from_xy(work["_x"], work["_y"])
    point_gdf = gpd.GeoDataFrame(
        work[["_point_id"] + key_columns],
        geometry=point_geometry,
        crs=point_crs,
    ).to_crs(boundary.crs)

    mapped = gpd.sjoin_nearest(
        point_gdf,
        boundary[["market_code", "geometry"]],
        how="left",
        max_distance=300,
        distance_col="distance_m",
    )
    mapped = mapped.sort_values(
        ["_point_id", "distance_m", "market_code"],
        na_position="last",
    ).drop_duplicates("_point_id")
    mapped = mapped.dropna(subset=["market_code"])
    result = pd.DataFrame(mapped[key_columns + ["market_code"]]).copy()
    result["market_code"] = normalize_code(result["market_code"])
    return result.drop_duplicates(key_columns)


def parse_dates(series):
    text = series.astype("string").str.replace(r"\.0$", "", regex=True)
    dates = pd.to_datetime(text, format="%Y%m%d", errors="coerce")
    fallback = pd.to_datetime(text, errors="coerce")
    return dates.fillna(fallback)


def aggregate_ridership(path, key_specs):
    parquet_file = pq.ParquetFile(require_file(path))
    source_columns = [
        "USE_YMD",
        "GTON_TNOPE",
        "GTOFF_TNOPE",
        *[source for source, _, _ in key_specs],
    ]
    missing = [column for column in source_columns if column not in parquet_file.schema.names]
    if missing:
        raise ValueError(f"{path.name} 필수 열 누락: {missing}")

    key_columns = [target for _, target, _ in key_specs]
    group_columns = key_columns + ["period"]
    partials = []

    for batch in parquet_file.iter_batches(
        batch_size=500_000,
        columns=source_columns,
    ):
        frame = batch.to_pandas()
        frame["_date"] = parse_dates(frame["USE_YMD"])
        frame = frame.dropna(subset=["_date"])
        if frame.empty:
            continue

        for source, target, normalizer in key_specs:
            frame[target] = normalizer(frame[source])

        frame = frame.dropna(subset=key_columns)
        if frame.empty:
            continue

        frame["period"] = frame["_date"].dt.to_period("Q")
        frame["_boardings"] = (
            number(frame["GTON_TNOPE"]).fillna(0)
            + number(frame["GTOFF_TNOPE"]).fillna(0)
        )
        frame["_weekend_boardings"] = frame["_boardings"].where(
            frame["_date"].dt.day_of_week >= 5, 0
        )
        part = (
            frame.groupby(group_columns, as_index=False)
            .agg(
                boardings=("_boardings", "sum"),
                weekend_boardings=("_weekend_boardings", "sum"),
            )
        )
        partials.append(part)

    if not partials:
        raise ValueError(f"{path.name}에서 승하차 데이터를 읽지 못했습니다.")

    result = pd.concat(partials, ignore_index=True)
    result = (
        result.groupby(group_columns, as_index=False)[
            ["boardings", "weekend_boardings"]
        ]
        .sum()
    )
    return result


def add_yoy(frame, value_column, result_column):
    previous = frame[["market_code", "period", value_column]].copy()
    previous["period"] = previous["period"] + 4
    previous = previous.rename(columns={value_column: "_previous_year"})
    frame = frame.merge(
        previous,
        on=["market_code", "period"],
        how="left",
        validate="one_to_one",
    )
    frame[result_column] = ratio(frame[value_column], frame["_previous_year"])
    return frame.drop(columns="_previous_year")


def make_market_ridership_features(aggregated, point_map, key_columns, mode):
    mapped = aggregated.merge(
        point_map,
        on=key_columns,
        how="left",
        validate="many_to_one",
    )
    mapped = mapped.dropna(subset=["market_code"])
    if mapped.empty:
        raise ValueError(f"{mode} 승하차 데이터와 상권 매핑 결과가 없습니다.")

    market = (
        mapped.groupby(["market_code", "period"], as_index=False)[
            ["boardings", "weekend_boardings"]
        ]
        .sum()
    )
    market["weekend_share"] = share(
        market["weekend_boardings"], market["boardings"]
    )
    market[f"log_{mode}_boardings"] = np.log1p(
        market["boardings"].clip(lower=0)
    )
    market = add_yoy(
        market,
        "boardings",
        f"{mode}_boardings_yoy",
    )
    return market[
        [
            "market_code",
            "period",
            f"log_{mode}_boardings",
            f"{mode}_boardings_yoy",
            "weekend_share",
        ]
    ].rename(columns={"weekend_share": f"{mode}_weekend_share"})


def build_subway_features(boundary):
    raw = aggregate_ridership(
        SUBWAY_FILE,
        [
            ("SBWY_ROUT_LN_NM", "line_key", normalize_line),
            ("SBWY_STNS_NM", "station_key", normalize_station),
        ],
    )
    points = pd.read_parquet(require_file(SUBWAY_XY_FILE))
    points["line_key"] = normalize_line(points["line_name"])
    points["station_key"] = normalize_station(points["station_name"])
    points = points.dropna(subset=["line_key", "station_key"])
    points = points.drop_duplicates(["line_key", "station_key"])
    point_map = map_points_to_market(
        points,
        ["line_key", "station_key"],
        "lon",
        "lat",
        boundary,
    )
    return make_market_ridership_features(
        raw,
        point_map,
        ["line_key", "station_key"],
        "subway",
    )


def load_bus_ridership():
    """분기 압축본 사용. 없으면 일별 원본으로 1회 생성(원본은 유지)."""
    if BUS_FILE.exists():
        print("버스 분기 압축본 로드")
        raw = pd.read_parquet(BUS_FILE)
    else:
        print("버스 분기 압축본 없음 → 일별 원본으로 생성 중")
        raw = aggregate_ridership(
            require_file(BUS_DAILY_FILE),
            [("STOPS_ID", "stop_key", normalize_code)],
        )
        raw.to_parquet(BUS_FILE, index=False)
        print(f"버스 분기 압축본 저장: {BUS_FILE.relative_to(ROOT)}")
    raw = raw.copy()
    raw["stop_key"] = normalize_code(raw["stop_key"])
    raw["period"] = pd.PeriodIndex(raw["period"].astype(str), freq="Q")
    return raw[["stop_key", "period", "boardings", "weekend_boardings"]]


def build_bus_features(boundary):
    raw = load_bus_ridership()
    points = pd.read_parquet(require_file(BUS_XY_FILE))
    points["stop_key"] = normalize_code(points["STND_BSST_ID"])
    points = points.dropna(subset=["stop_key"]).drop_duplicates("stop_key")
    point_map = map_points_to_market(
        points, ["stop_key"], "lon", "lat", boundary
    )
    return make_market_ridership_features(
        raw,
        point_map,
        ["stop_key"],
        "bus",
    )


def normalize_pnu(series):
    value = (
        series.astype("string")
        .str.replace(r"\.0$", "", regex=True)
        .str.replace(r"\D", "", regex=True)
    )
    return value.where(value.ne(""), pd.NA).str.zfill(19)


def build_landprice_features(panel):
    raw = pd.read_parquet(require_file(LANDPRICE_FILE))
    pnu_map = pd.read_parquet(require_file(MARKET_PNU_FILE))

    pnu_map["market_code"] = normalize_code(pnu_map["market_code"])
    pnu_map["pnu"] = normalize_pnu(pnu_map["pnu"])
    pnu_map = pnu_map[["market_code", "pnu"]].dropna().drop_duplicates()

    landprice = pd.DataFrame(
        {
            "pnu": normalize_pnu(raw["토지코드"]),
            "landprice": number(raw["공시지가(원/㎡)"]),
            "year": pd.to_numeric(raw["기준년도"], errors="coerce"),
            "base_mon": raw["기준년월"].astype("string"),
        }
    )
    landprice = landprice.dropna(subset=["pnu", "landprice", "year"])
    landprice = landprice.loc[
        landprice["pnu"].str.fullmatch(r"\d{19}")
        & landprice["landprice"].gt(0)
    ].copy()
    landprice["year"] = landprice["year"].astype(int)
    landprice = (
        landprice.sort_values(["pnu", "year", "base_mon"])
        .drop_duplicates(["pnu", "year"], keep="first")
    )

    linked = pnu_map.merge(landprice, on="pnu", how="inner")
    if linked.empty:
        raise ValueError("market_pnu와 개별공시지가 조인 결과가 없습니다.")

    annual = (
        linked.groupby(["market_code", "year"], as_index=False)
        .agg(landprice_median=("landprice", "median"))
    )

    keys = panel[["market_code", "period"]].drop_duplicates().copy()
    keys["year"] = [
        period.year - 1 if period.quarter == 1 else period.year
        for period in keys["period"]
    ]
    features = keys.merge(
        annual,
        on=["market_code", "year"],
        how="left",
        validate="many_to_one",
    )

    previous = annual.copy()
    previous["year"] += 1
    previous = previous.rename(
        columns={"landprice_median": "_previous_year"}
    )
    features = features.merge(
        previous,
        on=["market_code", "year"],
        how="left",
        validate="many_to_one",
    )
    features["log_landprice_median"] = np.log1p(
        features["landprice_median"].clip(lower=0)
    )
    features["landprice_median_yoy"] = ratio(
        features["landprice_median"], features["_previous_year"]
    )
    return features[
        [
            "market_code",
            "period",
            "log_landprice_median",
            "landprice_median_yoy",
        ]
    ]


def build_industry_diversity():
    sales = pd.read_parquet(require_file(SALES_FILE))
    store = pd.read_parquet(require_file(STORE_FILE))

    industry_codes = set(
        normalize_code(sales["서비스_업종_코드"]).dropna().str.upper()
    )
    if not industry_codes:
        raise ValueError("매출 데이터에서 업종코드를 확인할 수 없습니다.")

    data = pd.DataFrame(
        {
            "market_code": normalize_code(store["TRDAR_CD"]),
            "period": period_from_code(store["STDR_YYQU_CD"]),
            "industry": normalize_code(store["SVC_INDUTY_CD"]).str.upper(),
            "store_count": number(store["STOR_CO"]),
        }
    )
    data = data.dropna(
        subset=["market_code", "period", "industry", "store_count"]
    )
    data = data.loc[
        data["industry"].isin(industry_codes)
        & data["store_count"].gt(0)
    ].copy()
    data = data.drop_duplicates()
    if data.duplicated(["market_code", "period", "industry"]).any():
        raise ValueError("점포 데이터 상권×분기×업종 중복이 있습니다.")
    if data.empty:
        raise ValueError("매출 업종코드와 일치하는 점포 데이터가 없습니다.")

    by_industry = (
        data.groupby(
            ["market_code", "period", "industry"], as_index=False
        )["store_count"]
        .sum()
    )
    by_industry["total_stores"] = by_industry.groupby(
        ["market_code", "period"]
    )["store_count"].transform("sum")
    by_industry["share"] = (
        by_industry["store_count"] / by_industry["total_stores"]
    )
    by_industry["entropy_component"] = -(
        by_industry["share"] * np.log(by_industry["share"])
    )
    diversity = (
        by_industry.groupby(
            ["market_code", "period"], as_index=False
        )["entropy_component"]
        .sum()
    )
    diversity["industry_diversity"] = (
        diversity["entropy_component"] / np.log(len(industry_codes))
        if len(industry_codes) > 1
        else 0
    )
    # 정보 누수 방지: 관측 분기를 +1해 다음 분기에 연결
    diversity["period"] = diversity["period"] + 1
    return diversity[
        ["market_code", "period", "industry_diversity"]
    ]


def build_store_features():
    raw = pd.read_parquet(require_file(STORE_FEATURES_FILE))
    required = [
        "market_code",
        "period",
        "store_density",
        "open_rate",
        "net_open_rate",
    ]
    missing = [column for column in required if column not in raw.columns]
    if missing:
        raise ValueError(
            f"{STORE_FEATURES_FILE.name} 필수 열 누락: {missing}"
        )

    features = raw[required].copy()
    features["market_code"] = normalize_code(features["market_code"])
    features["period"] = pd.PeriodIndex(
        features["period"].astype(str), freq="Q"
    )
    if features.duplicated(["market_code", "period"]).any():
        raise ValueError("store_features 상권×분기 중복 데이터가 있습니다.")

    features["log_store_density"] = np.log1p(
        number(features["store_density"]).clip(lower=0)
    )
    diversity = build_industry_diversity()
    features = features.merge(
        diversity,
        on=["market_code", "period"],
        how="left",
        validate="one_to_one",
    )
    return features[
        [
            "market_code",
            "period",
            "log_store_density",
            "open_rate",
            "net_open_rate",
            "industry_diversity",
        ]
    ]


def build_candidate_features(panel):
    boundary = load_market_boundary()
    subway = build_subway_features(boundary)
    bus = build_bus_features(boundary)
    landprice = build_landprice_features(panel)
    store = build_store_features()

    features = panel[["market_code", "period"]].drop_duplicates().copy()
    for frame in (subway, bus, landprice, store):
        features = features.merge(
            frame,
            on=["market_code", "period"],
            how="left",
            validate="one_to_one",
        )
    missing = [column for column in CANDIDATES if column not in features.columns]
    if missing:
        raise ValueError(f"외부 변수 생성 실패: {missing}")
    return features[["market_code", "period", *CANDIDATES]]


def add_same_sample(panel):
    indexed = panel.set_index(["market_code", "period"]).sort_index()
    sales = indexed["sales"]
    group = sales.groupby(level=0)
    valid = []
    historical_qoq = None

    for name, lag in (("yoy", 4), ("qoq", 1)):
        rates = ratio(sales, group.shift(lag))
        history = pd.concat(
            [rates.groupby(level=0).shift(k) for k in (3, 7, 11)],
            axis=1,
        )
        valid.append(history.notna().all(axis=1))
        if name == "qoq":
            historical_qoq = history.median(axis=1).where(
                history.notna().all(axis=1)
            )

    keys = pd.MultiIndex.from_frame(panel[["market_code", "period"]])
    valid_sample = valid[0] & valid[1]
    panel = panel.copy()
    panel["same_sample"] = (
        keys.map(valid_sample.to_dict())
        .fillna(False)
        .to_numpy(dtype=bool)
    )
    panel["historical_qoq"] = keys.map(
        historical_qoq.to_dict()
    ).to_numpy(dtype=float)
    return panel


def evaluate(panel, targets, columns):
    """타깃 분기마다 학습구간을 늘리는 Expanding Window Walk-Forward."""
    frames = []
    for quarter in targets:
        target = pd.Period(quarter, freq="Q")
        train = panel.loc[
            panel["eligible"]
            & panel["target_period"].between(
                pd.Period("2022Q2"), target - 1
            )
        ]
        test = panel.loc[
            panel["eligible"]
            & panel["same_sample"]
            & panel["target_period"].eq(target)
        ]
        if train.empty or test.empty:
            raise ValueError(f"{quarter}: 학습 또는 평가 데이터가 없습니다.")

        model = lgb.LGBMRegressor(**MODEL_PARAMS)
        x_train = train[columns].replace([np.inf, -np.inf], np.nan)
        x_test = test[columns].replace([np.inf, -np.inf], np.nan)
        model.fit(x_train, np.log1p(train["target_sales"]))
        prediction = np.maximum(
            0, np.expm1(model.predict(x_test))
        )
        frames.append(
            pd.DataFrame(
                {
            "market_code": test["market_code"].to_numpy(),
            "target_period": quarter,
            "y_true": test["target_sales"].to_numpy(dtype=float),
            "sales_lag3": test["sales_lag3"].to_numpy(dtype=float),
            "y_pred": prediction,
                }
            )
        )
    return pd.concat(frames, ignore_index=True)


def evaluate_qoq(panel, targets):
    frames = []
    for quarter in targets:
        target = pd.Period(quarter, freq="Q")
        test = panel.loc[
            panel["eligible"]
            & panel["same_sample"]
            & panel["target_period"].eq(target)
        ]
        if test.empty:
            raise ValueError(f"{quarter}: QoQ 평가 데이터가 없습니다.")
        prediction = (
            test["sales_lag0"] * (1 + test["historical_qoq"])
        ).to_numpy(dtype=float)
        frames.append(
            pd.DataFrame(
                {
            "market_code": test["market_code"].to_numpy(),
            "target_period": quarter,
            "y_true": test["target_sales"].to_numpy(dtype=float),
            "sales_lag3": test["sales_lag3"].to_numpy(dtype=float),
            "y_pred": prediction,
                }
            )
        )
    return pd.concat(frames, ignore_index=True)


def metrics(predictions):
    actual = predictions["y_true"].to_numpy(dtype=float)
    predicted = predictions["y_pred"].to_numpy(dtype=float)
    previous = predictions["sales_lag3"].to_numpy(dtype=float)
    precision = []

    for _, frame in predictions.groupby("target_period"):
        n = max(1, int(len(frame) * 0.2))
        codes = frame["market_code"].astype(str).to_numpy()
        real_growth = (
            frame["y_true"].to_numpy()
            / frame["sales_lag3"].to_numpy()
            - 1
        )
        estimated_growth = (
            frame["y_pred"].to_numpy()
            / frame["sales_lag3"].to_numpy()
            - 1
        )
        true_top = set(codes[np.lexsort((codes, -real_growth))[:n]])
        predicted_top = set(
            codes[np.lexsort((codes, -estimated_growth))[:n]]
        )
        precision.append(len(true_top & predicted_top) / n)

    return {
        "WAPE": np.abs(actual - predicted).sum() / actual.sum(),
        "MdAPE": np.median(np.abs(actual - predicted) / actual),
        "Macro_F1": f1_score(
            actual > previous,
            predicted > previous,
            average="macro",
            zero_division=0,
        ),
        "Precision": float(np.mean(precision)),
        "N": len(predictions),
    }


def display_year(year, lgbm, qoq, rows):
    metrics_columns = ["WAPE", "MdAPE", "Macro_F1", "Precision"]
    lgbm_name = "LightGBM (기준모델)"
    qoq_name = "QoQ (벤치마크)"
    fixed_names = (qoq_name, lgbm_name)

    fixed = pd.DataFrame(
        [
            {
                "변수명": qoq_name,
                "한글변수명": "",
                **qoq,
                "변수 수": 2,
                "결측률": np.nan,
            },
            {
                "변수명": lgbm_name,
                "한글변수명": "",
                **lgbm,
                "변수 수": 11,
                "결측률": np.nan,
            },
        ]
    )
    candidates = pd.DataFrame(rows).sort_values(
        "WAPE", ascending=True, kind="mergesort"
    )
    candidates["변수 수"] = len(BASE_FEATURES) + 1
    performance = pd.concat([fixed, candidates], ignore_index=True)

    lift_fixed = pd.DataFrame(
        [
            {
                "변수명": qoq_name,
                "한글변수명": "",
                **{column: qoq[column] for column in metrics_columns},
            },
            {
                "변수명": lgbm_name,
                "한글변수명": "",
                **{column: lgbm[column] for column in metrics_columns},
            },
        ]
    )
    lift_candidates = candidates[["변수명", "한글변수명"]].copy()
    for column in metrics_columns:
        lift_candidates[column] = (
            candidates[column].to_numpy() - lgbm[column]
        )
    lift_candidates = lift_candidates.sort_values(
        "WAPE", ascending=True, kind="mergesort"
    )
    lift_candidates["변수명"] = lift_candidates["변수명"].map(
        lambda value: f"+ {value}"
    )

    absolute = performance[
        [
            "변수명",
            "한글변수명",
            *metrics_columns,
            "변수 수",
            "N",
            "결측률",
        ]
    ].copy()
    absolute["변수명"] = absolute["변수명"].map(
        lambda value: value if value in fixed_names else f"+ {value}"
    )
    absolute = absolute.rename(
        columns={
            "Macro_F1": "Macro-F1",
            "Precision": "Precision@Top20%",
            "N": "표본 수",
        }
    )
    for column in ("WAPE", "MdAPE", "Precision@Top20%"):
        absolute[column] = absolute[column].map(
            lambda value: f"{value:.2%}"
        )
    absolute["Macro-F1"] = absolute["Macro-F1"].map(
        lambda value: f"{value:.4f}"
    )
    absolute["결측률"] = absolute["결측률"].map(
        lambda value: "" if pd.isna(value) else f"{value:.1%}"
    )

    lift_fixed_formatted = lift_fixed.copy()
    lift_candidates_formatted = lift_candidates.copy()
    for column in ("WAPE", "MdAPE", "Precision"):
        lift_fixed_formatted[column] = lift_fixed_formatted[column].map(
            lambda value: f"{value:.2%}"
        )
        lift_candidates_formatted[column] = lift_candidates_formatted[
            column
        ].map(lambda value: f"{value * 100:+.2f}%p")
    lift_fixed_formatted["Macro_F1"] = lift_fixed_formatted[
        "Macro_F1"
    ].map(lambda value: f"{value:.4f}")
    lift_candidates_formatted["Macro_F1"] = lift_candidates_formatted[
        "Macro_F1"
    ].map(lambda value: f"{value:+.4f}")
    improvement = pd.concat(
        [lift_fixed_formatted, lift_candidates_formatted],
        ignore_index=True,
    ).rename(
        columns={
            "Macro_F1": "Macro-F1",
            "Precision": "Precision@Top20%",
        }
    )

    table_no = {2025: 1, 2026: 3}[year]
    print(f"\n<표 {table_no}. {year}년 절대 성능>")
    print(absolute.to_string(index=False))
    print(f"\n<표 {table_no + 1}. {year}년 개선폭>")
    print(improvement.to_string(index=False))
    return absolute, improvement


def main():
    print("Advanced EDA 시작")
    panel = load_sales_panel()
    candidate_features = build_candidate_features(panel)
    panel = panel.merge(
        candidate_features,
        on=["market_code", "period"],
        how="left",
        validate="one_to_one",
    )
    panel = add_same_sample(panel)
    print(f"패널·후보변수 준비 완료 (후보 {len(CANDIDATES)}개)")

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(OUTPUT, engine="openpyxl") as writer:
        for year, targets in TEST_PERIODS.items():
            print(f"\n[{year}년] 평가 시작")
            base_prediction = evaluate(panel, targets, BASE_FEATURES)
            qoq_prediction = evaluate_qoq(panel, targets)
            if not base_prediction[
                ["market_code", "target_period"]
            ].equals(
                qoq_prediction[["market_code", "target_period"]]
            ):
                raise ValueError("QoQ 평가 표본이 LightGBM과 다릅니다.")

            base_metrics = metrics(base_prediction)
            qoq_metrics = metrics(qoq_prediction)
            test_mask = (
                panel["eligible"]
                & panel["same_sample"]
                & panel["target_period"].isin(
                    [pd.Period(value, freq="Q") for value in targets]
                )
            )
            candidate_rows = []

            for name, korean in CANDIDATES.items():
                prediction = evaluate(
                    panel,
                    targets,
                    BASE_FEATURES + [name],
                )
                if not base_prediction[
                    ["market_code", "target_period"]
                ].equals(
                    prediction[["market_code", "target_period"]]
                ):
                    raise ValueError(
                        f"{name}: 기준 모델과 평가 표본이 다릅니다."
                    )
                candidate_rows.append(
                    {
                    "변수명": name,
                    "한글변수명": korean,
                        **metrics(prediction),
                        "결측률": panel.loc[test_mask, name].isna().mean(),
                    }
                )

            absolute, improvement = display_year(
                year,
                base_metrics,
                qoq_metrics,
                candidate_rows,
            )
            absolute.to_excel(
                writer,
                sheet_name=f"{year}_절대성능",
                index=False,
            )
            improvement.to_excel(
                writer,
                sheet_name=f"{year}_개선폭",
                index=False,
            )

    print(f"\n저장: {OUTPUT}")


if __name__ == "__main__":
    main()

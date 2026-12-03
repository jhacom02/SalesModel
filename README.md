# 서울 상권 매출 추정

서울시 상권분석서비스 추정매출로 **다음 분기 월평균 추정매출액**을 예측한다.  
기준 모델 비교 → Basic 외부 변수 스크리닝 → Advanced 외부 변수 스크리닝 순으로 구성돼 있다.

## 디렉토리 구조

```text
SalesModel/
├── data                                    # 캐시된 원본·파생 데이터
│   ├── advanced                            # Advanced 외부변수·공간매핑
│   │   ├── area_market.parquet             # 상권영역(코드)
│   │   ├── area_market_boundary.parquet    # 상권경계(폴리곤)
│   │   ├── bus_ridership__2021_2026.parquet              # 버스 승하차(일별 원본, 깃 제외)
│   │   ├── bus_ridership_compressed__2021_2026.parquet   # 버스 승하차(분기 압축)
│   │   ├── bus_stop_xy.parquet             # 버스정류소 좌표
│   │   ├── landprice__2021_2026.parquet    # 개별공시지가
│   │   ├── market_pnu.parquet              # 상권–필지(PNU) 매핑
│   │   ├── store_features__2021_2026.parquet  # 점포 파생변수
│   │   ├── subway_ridership__2021_2026.parquet  # 지하철 승하차
│   │   └── subway_station_xy.parquet       # 지하철역 좌표
│   ├── basic                               # Basic 외부변수 원본
│   │   ├── apartment__2021_2026.parquet    # 아파트
│   │   ├── change_index__2021_2026.parquet # 상권변화지표
│   │   ├── facility__2021_2026.parquet     # 집객시설
│   │   ├── floating_pop__2021_2026.parquet # 길단위(유동)인구
│   │   ├── resident_pop__2021_2026.parquet # 상주인구
│   │   ├── store__2021_2026.parquet        # 점포
│   │   └── workplace_pop__2021_2026.parquet # 직장인구
│   └── model                               # 기준 모델용 매출 데이터
│       ├── sales__2021_2026.parquet        # 추정매출 원본
│       └── sales_panel__2021_2026.parquet  # 상권×분기 학습 패널
├── outputs                                 # 결과·출처 문서
│   ├── eda_advanced_data_sources.md        # Advanced 데이터 출처
│   ├── eda_advanced_results.md             # Advanced EDA 결과
│   ├── eda_advanced_results.xlsx
│   ├── eda_basic_data_sources.md           # Basic 데이터 출처
│   ├── eda_basic_results.md                # Basic EDA 결과
│   ├── eda_basic_results.xlsx
│   ├── forward_selection_results.md        # Forward Selection 결과
│   ├── forward_selection_results.xlsx
│   ├── model_compare_results.md            # 기준 모델 비교 결과
│   ├── model_compare_results.xlsx
│   └── sales_growth.md                     # 매출·건수 성장률 요약
├── .env                                    # API 키
├── .env.example                            # API 키 예시
├── eda_advanced.py                         # Advanced 외부변수 스크리닝
├── eda_basic.py                            # Basic 외부변수 스크리닝
├── forward_selection.py                    # 선별 변수 forward selection
├── model_compare.py                        # YoY·QoQ·LightGBM 비교
├── README.md
└── requirements.txt                        # Python 의존성

```

## 환경

```powershell
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

`.env`에 필요한 키를 넣는다.

| 키 | 용도 |
|---|---|
| `SEOUL_OPEN_API_KEY` | 서울열린데이터광장 |

## 실행 순서

```powershell
python model_compare.py
python eda_basic.py
python eda_advanced.py
python forward_selection.py
```

| 파일 | 내용 |
|---|---|
| `model_compare.py` | 추정매출 패널을 만들고 YoY·QoQ·LightGBM을 2025·2026 Walk-Forward로 비교한다. |
| `eda_basic.py` | 기준 LightGBM 11개 변수에 Basic 후보를 하나씩 추가해 2025·2026 개선 여부를 본다. |
| `eda_advanced.py` | 기준 LightGBM 11개 변수에 Advanced 후보를 하나씩 추가해 2025·2026 개선 여부를 본다. |
| `forward_selection.py` | Basic·Advanced 최종 후보 변수로 최적 조합을 탐색한다. |

## 로우데이터

| 폴더 | 파일 | 내용 |
|---|---|---|
| `data/model/` | `sales__2021_2026.parquet`, `sales_panel__2021_2026.parquet` | 추정매출 원본·상권×분기 학습 패널 |
| `data/basic/` | `store__2021_2026.parquet`, `floating_pop__2021_2026.parquet`, `workplace_pop__2021_2026.parquet`, `resident_pop__2021_2026.parquet`, `change_index__2021_2026.parquet`, `facility__2021_2026.parquet`, `apartment__2021_2026.parquet` | 점포·유동/직장/상주인구·상권변화·집객시설·아파트 |
| `data/advanced/` | `subway_ridership__2021_2026.parquet`, `subway_station_xy.parquet`, `bus_ridership__2021_2026.parquet`(일별·깃제외), `bus_ridership_compressed__2021_2026.parquet`(분기), `bus_stop_xy.parquet`, `landprice__2021_2026.parquet`, `store_features__2021_2026.parquet`, `area_market.parquet`, `area_market_boundary.parquet`, `market_pnu.parquet` | 지하철·버스·개별공시지가·점포파생·상권/좌표/필지 매핑 |

## 결과

| 파일 | 내용 |
|---|---|
| `outputs/model_compare_results.md` | 기준 모델(YoY·QoQ·LightGBM) 비교 결과 |
| `outputs/model_compare_results.xlsx` | 기준 모델 비교 결과 (표) |
| `outputs/eda_basic_data_sources.md` | Basic 데이터 출처·변수 |
| `outputs/eda_basic_results.md` | Basic 외부변수 스크리닝 결과 (2025·2026) |
| `outputs/eda_basic_results.xlsx` | Basic 스크리닝 결과 (표) |
| `outputs/eda_advanced_data_sources.md` | Advanced 데이터 출처·매핑·변수 |
| `outputs/eda_advanced_results.md` | Advanced 외부변수 스크리닝 결과 (2025·2026) |
| `outputs/eda_advanced_results.xlsx` | Advanced 스크리닝 결과 (표) |
| `outputs/forward_selection_results.md` | Basic·Advanced 최종 후보 Forward Selection 결과 |
| `outputs/forward_selection_results.xlsx` | Forward Selection 결과 (표) |
| `outputs/sales_growth.md` | 매출액·매출건수 YoY/QoQ 성장률 요약 |

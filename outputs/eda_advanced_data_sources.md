# Advanced 데이터 출처 및 변수

## 데이터셋

| 데이터셋 | 대표변수 | 기간 | 데이터 수 | 출처 | OpenAPI |
|---|---|---|---|---|---|
| 지하철승하차 | 지하철승하차인원 | 2021Q1~2026Q2 | 1,223,622 | 서울열린데이터광장 | `CardSubwayStatsNew` |
| 버스승하차 | 버스승하차인원 | 2021Q1~2026Q2 | 80,423,426 | 서울열린데이터광장 | `CardBusStatisticsServiceNew` |
| 개별공시지가 | 개별공시지가중앙값 | 2021~2026 | 5,389,208 | 서울열린데이터광장 | `IndividuallyPostedLandPriceService` |
| 점포-상권 | 점포밀집도, 개업률, 순개업률, 업종다양성 | 2021Q1~2026Q2 | 1,680,756 | 서울열린데이터광장 | `VwsmTrdarStorQq` |

## 매핑

| 매핑대상 | 데이터셋 | 출처 | 파일명 | 매핑방식 |
|---|---|---|---|---|
| 상권코드 | 상권영역 | 서울열린데이터광장 | `area_market.parquet` | 원본 상권코드를 모델에서 쓰는 상권코드 형식으로 맞춤 |
| 상권경계 | 상권영역 | 서울열린데이터광장 | `area_market_boundary.parquet` | 상권 경계를 기준으로, 특정 좌표가 어느 상권에 속하는지 판별 |
| 필지경계 | 연속지적도형정보, 상권영역 | 국토교통부, 서울열린데이터광장 | `market_pnu.parquet` | 필지와 상권 경계를 겹쳐 보고, 겹치는 면적이 가장 큰 상권에 필지를 배정 |
| 버스좌표 | 버스정류소위치정보 | 서울열린데이터광장 | `bus_stop_xy.parquet` | 정류장 ID로 위치를 붙인 뒤, 특정 상권 경계 안이면 그 상권, 밖이면 300m 안 가장 가까운 상권에 배정 |
| 지하철좌표 | 지하철역좌표정보 | 서울교통빅데이터플랫폼 | `subway_station_xy.parquet` | 역명·호선으로 위치를 붙인 뒤, 특정 상권 경계 안이면 그 상권, 밖이면 300m 안 가장 가까운 상권에 배정 |
| 업종코드 | 추정매출-상권 | 서울열린데이터광장 | `sales__2021_2026.parquet` | 매출 데이터에 실제로 존재하는 업종코드 63개만 점포 집계에 사용 |

## 상세변수

1. 지하철승하차
- 원본 링크: https://data.seoul.go.kr/dataList/OA-12914/F/1/datasetView.do
- 원본 변수: USE_YMD (사용일자), SBWY_ROUT_LN_NM (호선명), SBWY_STNS_NM (역명), GTON_TNOPE (승차인원), GTOFF_TNOPE (하차인원), REG_YMD (등록일자)
- 사용한 변수: subway_boardings (지하철승하차인원), log_subway_boardings (지하철승하차인원_log), subway_boardings_yoy (지하철승하차인원_YoY), subway_weekend_share (지하철승하차인원_주말비중)

2. 버스승하차
- 원본 링크: https://data.seoul.go.kr/dataList/OA-12912/A/1/datasetView.do
- 원본 변수: USE_YMD (사용일자), RTE_ID (노선ID), RTE_NO (노선번호), RTE_NM (노선명), STOPS_ID (정류장ID), STOPS_ARS_NO (정류장ARS번호), SBWY_STNS_NM (정류장명), GTON_TNOPE (승차인원), GTOFF_TNOPE (하차인원), REG_YMD (등록일자)
- 사용한 변수: bus_boardings (버스승하차인원), log_bus_boardings (버스승하차인원_log), bus_boardings_yoy (버스승하차인원_YoY), bus_weekend_share (버스승하차인원_주말비중)

3. 개별공시지가
- 원본 링크: https://data.seoul.go.kr/dataList/OA-1180/A/1/datasetView.do
- 원본 변수: 시도명 (시도명), 시군구명 (시군구명), 법정동명 (법정동명), 토지코드 (토지코드), 공시지가(원/㎡) (공시지가), 시군구코드 (시군구코드), 법정동코드 (법정동코드), 필지구분코드 (필지구분코드), 필지구분명 (필지구분명), 본번 (본번), 부번 (부번), 기준년도 (기준년도), 기준년월 (기준년월)
- 사용한 변수: landprice_median (개별공시지가중앙값), log_landprice_median (개별공시지가중앙값_log), landprice_median_yoy (개별공시지가중앙값_YoY)

4. 점포-상권
- 원본 링크: https://data.seoul.go.kr/dataList/OA-15577/F/1/datasetView.do
- 원본 변수: STDR_YYQU_CD (기준_년분기_코드), TRDAR_SE_CD (상권_구분_코드), TRDAR_SE_CD_NM (상권_구분_코드_명), TRDAR_CD (상권_코드), TRDAR_CD_NM (상권_코드_명), SVC_INDUTY_CD (서비스_업종_코드), SVC_INDUTY_CD_NM (서비스_업종_코드_명), SIMILR_INDUTY_STOR_CO (유사_업종_점포_수), STOR_CO (점포_수), FRC_STOR_CO (프랜차이즈_점포_수), OPBIZ_RT (개업_율), OPBIZ_STOR_CO (개업_점포_수), CLSBIZ_RT (폐업_률), CLSBIZ_STOR_CO (폐업_점포_수)
- 사용한 변수: store_density (점포밀집도), log_store_density (점포밀집도_log), open_rate (개업률), net_open_rate (순개업률), industry_diversity (업종다양성)

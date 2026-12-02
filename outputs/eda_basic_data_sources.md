# Basic 데이터 출처 및 변수

## 데이터셋

| 데이터셋 | 대표변수 | 기간 | 데이터 수 | 출처 | OpenAPI |
|---|---|---|---|---|---|
| 추정매출-상권 | 매출액, 매출건수 | 2021Q1~2026Q2 | 481,462 | 서울열린데이터광장 | `VwsmTrdarSelngQq` |
| 점포-상권 | 점포수 | 2021Q1~2026Q2 | 1,680,756 | 서울열린데이터광장 | `VwsmTrdarStorQq` |
| 길단위인구-상권 | 유동인구 | 2021Q1~2026Q2 | 36,281 | 서울열린데이터광장 | `VwsmTrdarFlpopQq` |
| 직장인구-상권 | 직장인구 | 2021Q1~2026Q2 | 36,027 | 서울열린데이터광장 | `VwsmTrdarWrcPopltnQq` |
| 상주인구-상권 | 상주인구 | 2021Q1~2026Q2 | 35,908 | 서울열린데이터광장 | `VwsmTrdarRepopQq` |
| 상권변화지표-상권 | 운영영업개월, 폐업영업개월 | 2021Q1~2026Q2 | 36,300 | 서울열린데이터광장 | `VwsmTrdarIxQq` |
| 집객시설-상권 | 집객시설수, 교통시설수 | 2021Q1~2026Q2 | 34,716 | 서울열린데이터광장 | `VwsmTrdarFcltyQq` |
| 아파트-상권 | 아파트단지수, 아파트평균시세 | 2021Q1~2026Q2 | 32,253 | 서울열린데이터광장 | `InfoTrdarAptQq` |

## 상세변수

1. 추정매출-상권
- 원본 링크: https://data.seoul.go.kr/dataList/OA-15572/F/1/datasetView.do
- 원본 변수: STDR_YYQU_CD (기준_년분기_코드), TRDAR_SE_CD (상권_구분_코드), TRDAR_SE_CD_NM (상권_구분_코드_명), TRDAR_CD (상권_코드), TRDAR_CD_NM (상권_코드_명), SVC_INDUTY_CD (서비스_업종_코드), SVC_INDUTY_CD_NM (서비스_업종_코드_명), THSMON_SELNG_AMT (당월_매출_금액), THSMON_SELNG_CO (당월_매출_건수), MDWK_SELNG_AMT (주중_매출_금액), WKEND_SELNG_AMT (주말_매출_금액), MON_SELNG_AMT (월요일_매출_금액), TUES_SELNG_AMT (화요일_매출_금액), WED_SELNG_AMT (수요일_매출_금액), THUR_SELNG_AMT (목요일_매출_금액), FRI_SELNG_AMT (금요일_매출_금액), SAT_SELNG_AMT (토요일_매출_금액), SUN_SELNG_AMT (일요일_매출_금액), TMZON_00_06_SELNG_AMT (시간대_00~06_매출_금액), TMZON_06_11_SELNG_AMT (시간대_06~11_매출_금액), TMZON_11_14_SELNG_AMT (시간대_11~14_매출_금액), TMZON_14_17_SELNG_AMT (시간대_14~17_매출_금액), TMZON_17_21_SELNG_AMT (시간대_17~21_매출_금액), TMZON_21_24_SELNG_AMT (시간대_21~24_매출_금액), ML_SELNG_AMT (남성_매출_금액), FML_SELNG_AMT (여성_매출_금액), AGRDE_10_SELNG_AMT (연령대_10_매출_금액), AGRDE_20_SELNG_AMT (연령대_20_매출_금액), AGRDE_30_SELNG_AMT (연령대_30_매출_금액), AGRDE_40_SELNG_AMT (연령대_40_매출_금액), AGRDE_50_SELNG_AMT (연령대_50_매출_금액), AGRDE_60_ABOVE_SELNG_AMT (연령대_60_이상_매출_금액), MDWK_SELNG_CO (주중_매출_건수), WKEND_SELNG_CO (주말_매출_건수), MON_SELNG_CO (월요일_매출_건수), TUES_SELNG_CO (화요일_매출_건수), WED_SELNG_CO (수요일_매출_건수), THUR_SELNG_CO (목요일_매출_건수), FRI_SELNG_CO (금요일_매출_건수), SAT_SELNG_CO (토요일_매출_건수), SUN_SELNG_CO (일요일_매출_건수), TMZON_00_06_SELNG_CO (시간대_00~06_매출_건수), TMZON_06_11_SELNG_CO (시간대_06~11_매출_건수), TMZON_11_14_SELNG_CO (시간대_11~14_매출_건수), TMZON_14_17_SELNG_CO (시간대_14~17_매출_건수), TMZON_17_21_SELNG_CO (시간대_17~21_매출_건수), TMZON_21_24_SELNG_CO (시간대_21~24_매출_건수), ML_SELNG_CO (남성_매출_건수), FML_SELNG_CO (여성_매출_건수), AGRDE_10_SELNG_CO (연령대_10_매출_건수), AGRDE_20_SELNG_CO (연령대_20_매출_건수), AGRDE_30_SELNG_CO (연령대_30_매출_건수), AGRDE_40_SELNG_CO (연령대_40_매출_건수), AGRDE_50_SELNG_CO (연령대_50_매출_건수), AGRDE_60_ABOVE_SELNG_CO (연령대_60_이상_매출_건수)
- 사용한 변수: sales (매출액), txn (매출건수), sales_lag0 (매출액_lag0), sales_lag1 (매출액_lag1), sales_lag2 (매출액_lag2), sales_lag3 (매출액_lag3), sales_lag4 (매출액_lag4), target_sales (다음분기매출액), log_sales_lag0 (매출액_lag0_log), log_sales_lag1 (매출액_lag1_log), log_sales_lag2 (매출액_lag2_log), log_sales_lag3 (매출액_lag3_log), log_sales_lag4 (매출액_lag4_log), sales_qoq (매출성장률_QoQ), sales_yoy (매출성장률_YoY), log_txn (매출건수_log), txn_yoy (매출건수_YoY), log_ticket (건당매출액_log), ticket_yoy (건당매출액_YoY)

2. 점포-상권
- 원본 링크: https://data.seoul.go.kr/dataList/OA-15577/F/1/datasetView.do
- 원본 변수: STDR_YYQU_CD (기준_년분기_코드), TRDAR_SE_CD (상권_구분_코드), TRDAR_SE_CD_NM (상권_구분_코드_명), TRDAR_CD (상권_코드), TRDAR_CD_NM (상권_코드_명), SVC_INDUTY_CD (서비스_업종_코드), SVC_INDUTY_CD_NM (서비스_업종_코드_명), SIMILR_INDUTY_STOR_CO (유사_업종_점포_수), STOR_CO (점포_수), FRC_STOR_CO (프랜차이즈_점포_수), OPBIZ_RT (개업_율), OPBIZ_STOR_CO (개업_점포_수), CLSBIZ_RT (폐업_률), CLSBIZ_STOR_CO (폐업_점포_수)
- 사용한 변수: sales_store_co (점포수), log_sales_store_co (점포수_log), sales_store_yoy (점포수_YoY), log_sales_per_store (점포당매출액_log), close_rate (폐업률), franchise_share (프랜차이즈비중)

3. 길단위인구-상권
- 원본 링크: https://data.seoul.go.kr/dataList/OA-15568/F/1/datasetView.do
- 원본 변수: STDR_YYQU_CD (기준_년분기_코드), TRDAR_SE_CD (상권_구분_코드), TRDAR_SE_CD_NM (상권_구분_코드_명), TRDAR_CD (상권_코드), TRDAR_CD_NM (상권_코드_명), TOT_FLPOP_CO (총_유동인구_수), ML_FLPOP_CO (남성_유동인구_수), FML_FLPOP_CO (여성_유동인구_수), AGRDE_10_FLPOP_CO (연령대_10_유동인구_수), AGRDE_20_FLPOP_CO (연령대_20_유동인구_수), AGRDE_30_FLPOP_CO (연령대_30_유동인구_수), AGRDE_40_FLPOP_CO (연령대_40_유동인구_수), AGRDE_50_FLPOP_CO (연령대_50_유동인구_수), AGRDE_60_ABOVE_FLPOP_CO (연령대_60_이상_유동인구_수), TMZON_00_06_FLPOP_CO (시간대_00_06_유동인구_수), TMZON_06_11_FLPOP_CO (시간대_06_11_유동인구_수), TMZON_11_14_FLPOP_CO (시간대_11_14_유동인구_수), TMZON_14_17_FLPOP_CO (시간대_14_17_유동인구_수), TMZON_17_21_FLPOP_CO (시간대_17_21_유동인구_수), TMZON_21_24_FLPOP_CO (시간대_21_24_유동인구_수), MON_FLPOP_CO (월요일_유동인구_수), TUES_FLPOP_CO (화요일_유동인구_수), WED_FLPOP_CO (수요일_유동인구_수), THUR_FLPOP_CO (목요일_유동인구_수), FRI_FLPOP_CO (금요일_유동인구_수), SAT_FLPOP_CO (토요일_유동인구_수), SUN_FLPOP_CO (일요일_유동인구_수)
- 사용한 변수: flpop (유동인구), log_flpop (유동인구_log), flpop_yoy (유동인구_YoY), flpop_weekend_share (유동인구_주말비중), flpop_lunch_share (유동인구_점심시간비중)

4. 직장인구-상권
- 원본 링크: https://data.seoul.go.kr/dataList/OA-15569/F/1/datasetView.do
- 원본 변수: STDR_YYQU_CD (기준_년분기_코드), TRDAR_SE_CD (상권_구분_코드), TRDAR_SE_CD_NM (상권_구분_코드_명), TRDAR_CD (상권_코드), TRDAR_CD_NM (상권_코드_명), TOT_WRC_POPLTN_CO (총_직장_인구_수), ML_WRC_POPLTN_CO (남성_직장_인구_수), FML_WRC_POPLTN_CO (여성_직장_인구_수), AGRDE_10_WRC_POPLTN_CO (연령대_10_직장_인구_수), AGRDE_20_WRC_POPLTN_CO (연령대_20_직장_인구_수), AGRDE_30_WRC_POPLTN_CO (연령대_30_직장_인구_수), AGRDE_40_WRC_POPLTN_CO (연령대_40_직장_인구_수), AGRDE_50_WRC_POPLTN_CO (연령대_50_직장_인구_수), AGRDE_60_ABOVE_WRC_POPLTN_CO (연령대_60_이상_직장_인구_수), MAG_10_WRC_POPLTN_CO (남성연령대_10_직장_인구_수), MAG_20_WRC_POPLTN_CO (남성연령대_20_직장_인구_수), MAG_30_WRC_POPLTN_CO (남성연령대_30_직장_인구_수), MAG_40_WRC_POPLTN_CO (남성연령대_40_직장_인구_수), MAG_50_WRC_POPLTN_CO (남성연령대_50_직장_인구_수), MAG_60_ABOVE_WRC_POPLTN_CO (남성연령대_60_이상_직장_인구_수), FAG_10_WRC_POPLTN_CO (여성연령대_10_직장_인구_수), FAG_20_WRC_POPLTN_CO (여성연령대_20_직장_인구_수), FAG_30_WRC_POPLTN_CO (여성연령대_30_직장_인구_수), FAG_40_WRC_POPLTN_CO (여성연령대_40_직장_인구_수), FAG_50_WRC_POPLTN_CO (여성연령대_50_직장_인구_수), FAG_60_ABOVE_WRC_POPLTN_CO (여성연령대_60_이상_직장_인구_수)
- 사용한 변수: work (직장인구), log_work (직장인구_log), work_yoy (직장인구_YoY), work_repop_ratio (직장인구_상주인구비중)

5. 상주인구-상권
- 원본 링크: https://data.seoul.go.kr/dataList/OA-15584/F/1/datasetView.do
- 원본 변수: STDR_YYQU_CD (기준_년분기_코드), TRDAR_SE_CD (상권_구분_코드), TRDAR_SE_CD_NM (상권_구분_코드_명), TRDAR_CD (상권_코드), TRDAR_CD_NM (상권_코드_명), TOT_REPOP_CO (총_상주인구_수), ML_REPOP_CO (남성_상주인구_수), FML_REPOP_CO (여성_상주인구_수), AGRDE_10_REPOP_CO (연령대_10_상주인구_수), AGRDE_20_REPOP_CO (연령대_20_상주인구_수), AGRDE_30_REPOP_CO (연령대_30_상주인구_수), AGRDE_40_REPOP_CO (연령대_40_상주인구_수), AGRDE_50_REPOP_CO (연령대_50_상주인구_수), AGRDE_60_ABOVE_REPOP_CO (연령대_60_이상_상주인구_수), MAG_10_REPOP_CO (남성연령대_10_상주인구_수), MAG_20_REPOP_CO (남성연령대_20_상주인구_수), MAG_30_REPOP_CO (남성연령대_30_상주인구_수), MAG_40_REPOP_CO (남성연령대_40_상주인구_수), MAG_50_REPOP_CO (남성연령대_50_상주인구_수), MAG_60_ABOVE_REPOP_CO (남성연령대_60_이상_상주인구_수), FAG_10_REPOP_CO (여성연령대_10_상주인구_수), FAG_20_REPOP_CO (여성연령대_20_상주인구_수), FAG_30_REPOP_CO (여성연령대_30_상주인구_수), FAG_40_REPOP_CO (여성연령대_40_상주인구_수), FAG_50_REPOP_CO (여성연령대_50_상주인구_수), FAG_60_ABOVE_REPOP_CO (여성연령대_60_이상_상주인구_수), TOT_HSHLD_CO (총_가구_수), APT_HSHLD_CO (아파트_가구_수), NON_APT_HSHLD_CO (비_아파트_가구_수)
- 사용한 변수: repop (상주인구), log_repop (상주인구_log), repop_yoy (상주인구_YoY), work_repop_ratio (직장인구_상주인구비중)

6. 상권변화지표-상권
- 원본 링크: https://data.seoul.go.kr/dataList/OA-15576/F/1/datasetView.do
- 원본 변수: STDR_YYQU_CD (기준_년분기_코드), TRDAR_SE_CD (상권_구분_코드), TRDAR_SE_CD_NM (상권_구분_코드_명), TRDAR_CD (상권_코드), TRDAR_CD_NM (상권_코드_명), TRDAR_CHNGE_IX (상권_변화_지표), TRDAR_CHNGE_IX_NM (상권_변화_지표_명), OPR_SALE_MT_AVRG (운영_영업_개월_평균), CLS_SALE_MT_AVRG (폐업_영업_개월_평균), SU_OPR_SALE_MT_AVRG (서울_운영_영업_개월_평균), SU_CLS_SALE_MT_AVRG (서울_폐업_영업_개월_평균)
- 사용한 변수: opr_sale_mt (운영영업개월평균), cls_sale_mt (폐업영업개월평균)

7. 집객시설-상권
- 원본 링크: https://data.seoul.go.kr/dataList/OA-15580/F/1/datasetView.do
- 원본 변수: STDR_YYQU_CD (기준_년분기_코드), TRDAR_SE_CD (상권_구분_코드), TRDAR_SE_CD_NM (상권_구분_코드_명), TRDAR_CD (상권_코드), TRDAR_CD_NM (상권_코드_명), VIATR_FCLTY_CO (집객시설_수), PBLOFC_CO (관공서_수), BANK_CO (은행_수), GEHSPT_CO (종합병원_수), GNRL_HSPTL_CO (일반_병원_수), PARMACY_CO (약국_수), KNDRGR_CO (유치원_수), ELESCH_CO (초등학교_수), MSKUL_CO (중학교_수), HGSCHL_CO (고등학교_수), UNIV_CO (대학교_수), DRTS_CO (백화점_수), SUPMK_CO (슈퍼마켓_수), THEAT_CO (극장_수), STAYNG_FCLTY_CO (숙박_시설_수), ARPRT_CO (공항_수), RLROAD_STATN_CO (철도_역_수), BUS_TRMINL_CO (버스_터미널_수), SUBWAY_STATN_CO (지하철_역_수), BUS_STTN_CO (버스_정거장_수)
- 사용한 변수: facility_co (집객시설수), log_facility (집객시설수_log), transport_co (교통시설수)

8. 아파트-상권
- 원본 링크: https://data.seoul.go.kr/dataList/OA-15566/F/1/datasetView.do
- 원본 변수: STDR_YYQU_CD (기준_년분기_코드), TRDAR_SE_CD (상권_구분_코드), TRDAR_SE_CD_NM (상권_구분_코드_명), TRDAR_CD (상권_코드), TRDAR_CD_NM (상권_코드_명), APT_HSMP_CO (아파트_단지_수), AE_66_SQMT_BELO_HSHLD_CO (아파트_면적_66_제곱미터_미만_세대_수), AE_66_SQMT_HSHLD_CO (아파트_면적_66_제곱미터_세대_수), AE_99_SQMT_HSHLD_CO (아파트_면적_99_제곱미터_세대_수), AE_132_SQMT_HSHLD_CO (아파트_면적_132_제곱미터_세대_수), AE_165_SQMT_HSHLD_CO (아파트_면적_165_제곱미터_세대_수), PC_1_HDMIL_BELO_HSHLD_CO (아파트_가격_1_억_미만_세대_수), PC_1_HDMIL_HSHLD_CO (아파트_가격_1_억_세대_수), PC_2_HDMIL_HSHLD_CO (아파트_가격_2_억_세대_수), PC_3_HDMIL_HSHLD_CO (아파트_가격_3_억_세대_수), PC_4_HDMIL_HSHLD_CO (아파트_가격_4_억_세대_수), PC_5_HDMIL_HSHLD_CO (아파트_가격_5_억_세대_수), PC_6_HDMIL_ABOVE_HSHLD_CO (아파트_가격_6_억_이상_세대_수), AVRG_AE (아파트_평균_면적), AVRG_MKTC (아파트_평균_시가)
- 사용한 변수: apt_avg_price (아파트평균시세), apt_hshld_total (아파트가구수), log_apt_price (아파트평균시세_log), log_apt_hshld (아파트가구수_log)

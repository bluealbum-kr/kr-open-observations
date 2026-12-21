# 국내 시간별 기상 관측자료

[기상청 날씨누리 지역별 상세 관측자료](https://www.weather.go.kr/w/obs-climate/land/aws-obs.do)에서 공개한 지점별 정시 관측값을 최근 16일 범위에서 정리합니다. 출처는 기상청입니다. 원문이나 위치 정보는 포함하지 않습니다.

hourly.json의 observations는 관측소 번호와 한국 시각 YYYYMMDDHH로 조회합니다. 값은 기온(℃), 10분 평균 풍속(m/s), 직전 한 시간 강수량(mm), 일 강수량(mm) 순서입니다. null은 결측입니다. 갱신 시각과 관측 시각은 다를 수 있습니다.

[기상청 저작권 정책](https://www.weather.go.kr/kma/guide/copyright.jsp)

## 공공자료 집계

한국 시각 매시 9분에 기상청 정시 관측을, 매시 17분에 공공자료 집계를 요청합니다. 실행 대기와 기관별 발표 지연이 있을 수 있습니다. 자료의 최신 여부는 각 항목의 기준 시각을 확인합니다.

`indicators.json`의 각 항목은 수집 시각(유닉스 밀리초)과 집계자료로 구성됩니다. 미수신과 정상 0건은 서로 구분합니다. 공공데이터포털에서 제공하는 아래 통계를 가공했으며 수입량과 입항량의 단위가 다릅니다.

| 항목 | 자료 출처 | 집계 단위 |
| --- | --- | --- |
| customs | [관세청 품목별 수출입실적](https://www.data.go.kr/) | HS 코드, 월, 수입중량(kg) |
| port | [해양수산부 항만 물동량](https://www.data.go.kr/) | 월, 품목군, 입항량(원자료 단위) |
| price | [조달청 가격정보](https://www.data.go.kr/) | 품목, 공고일, 단위, 응답 표본의 가격 중앙값(원), 표본 수 |
| bid | [조달청 입찰공고](https://www.data.go.kr/) | 공종 분류, 공고일, 건수 |
| permit | [국토교통부 건축HUB 인허가](https://www.data.go.kr/) | 용도군, 연면적 구간(0 미상, 1은 3만㎡ 미만, 2는 그 이상), 일자, 착공 여부, 건수 |
| wells | [국가지하수정보센터](https://www.gims.go.kr/) | 관측정 수, 유효 관측정 수, 수위 중앙값(m) |
| traffic | 지자체 교통정보센터 | 돌발 정보 건수, 도로 통제 건수 |
| river | [한강홍수통제소](https://www.hrfco.go.kr/) | 유효 관측소 수, 기준 도달 수, 최저·최고 수위(m). 시각은 관측 기준 |

집계는 조회 대상과 수신한 표본 범위에 한정합니다. 원문, 사업명, 주소, 개인정보, 인증 정보는 포함하지 않습니다.

## 수치 예보

매시 9분 수집 작업에서 [NOAA GFS from dynamical.org](https://dynamical.org/catalog/noaa-gfs-forecast/)의 공개 격자 한 지점과 기상 변수 6종을 추려 `forecast.json`에 정리합니다. [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)으로 제공되는 자료입니다. `run`은 모델 초기 시각이고 `lead`는 그 시각부터 지난 예보 시간입니다. 예보는 관측과 구분해 사용합니다.

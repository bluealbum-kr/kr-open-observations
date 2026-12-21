# 국내 시간별 기상 관측자료

[기상청 날씨누리 지역별 상세 관측자료](https://www.weather.go.kr/w/obs-climate/land/aws-obs.do)에서 공개한 지점별 정시 관측값을 최근 16일 범위에서 정리합니다. 출처는 기상청입니다. 원문이나 위치 정보는 포함하지 않습니다.

hourly.json의 observations는 관측소 번호와 한국 시각 YYYYMMDDHH로 조회합니다. 값은 기온(℃), 10분 평균 풍속(m/s), 직전 한 시간 강수량(mm), 일 강수량(mm) 순서입니다. null은 결측입니다. 갱신 시각과 관측 시각은 다를 수 있습니다.

[기상청 저작권 정책](https://www.weather.go.kr/kma/guide/copyright.jsp)

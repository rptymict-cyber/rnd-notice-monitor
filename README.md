# R&D 과제 공고 모니터

공식 R&D·기업지원 공고를 하루 3회(08:07·12:07·18:07 KST, 실제 실행은 지연 가능) 확인해 `data/notices.json`에 누적하고 GitHub Pages로 보여 줍니다.

- 화면: `index.html` / 데이터: `data/notices.json` / 수집기: `scripts/collect.py`
- 자동 실행: `.github/workflows/collect.yml` (Actions 탭에서 수동 실행 가능)
- 공식 원문 링크를 항상 함께 저장하며, 요약·가공은 하지 않습니다.

## 사용 및 운영

- 사이트: https://rptymict-cyber.github.io/rnd-notice-monitor/
- 로그인 없는 공개 사이트입니다. noindex는 검색 제외 요청이며 접근 제한이 아닙니다.
- 화면의 갱신 버튼은 배포된 JSON만 다시 읽습니다. 수집은 저장소 Actions → collect-and-deploy → Run workflow에서 실행합니다.
- Settings → Pages → Source는 GitHub Actions입니다. 수집·검증·데이터 커밋·Pages 배포가 같은 워크플로에 있습니다.
- 공개 Linux Actions와 GitHub Pages만 사용합니다. 유료 API·AI 요약·신용카드·서버측 수동갱신 서비스는 사용하지 않습니다. 무료 정책이나 사이트 개편에 따라 정비는 필요하며 3~5년 무정비 운영을 보장하지 않습니다.

## 인증 정보 등록 (값은 채팅·코드·로그에 넣지 않기)

저장소 **Settings → Secrets and variables → Actions → Secrets → New repository secret**에서 아래 이름을 정확히 입력합니다. 이름만 기록하고 값은 공개하지 않습니다.

| Secret | 발급 경로 | 현재 검증 범위 |
|---|---|---|
| `NTIS_RSS_URL` | NTIS 국가R&D통합공고에서 RSS 신청 후 받은 HTTPS 주소 전체 | 실제 발급 RSS 미연결 |
| `BIZINFO_API_KEY` | [기업마당 정책정보 개방](https://bizinfo.go.kr/apiDetail.do?id=bizinfoApi) → 지원사업정보 API → 사용신청 | 기업마당 자체 발급 키가 필요. 실인증 미검증 |
| `DATA_GO_KR_KEY` | [공공데이터포털 과기정통부 사업공고](https://www.data.go.kr/data/15074634/openapi.do) → 로그인 → 활용신청 → 승인 → 일반 인증키(Decoding) | 실제 인증 응답과 필드 매핑 미검증 |

등록 후 Actions를 수동 실행하고 수집 출처 화면에서 결과를 확인합니다. 키가 없어도 오류 없이 연결 대기로 남습니다. 사이트 화면에는 키 입력란이 없습니다. 인증 실패 시 응답 원문·요청 URL을 로그로 출력하지 않습니다. 기업마당 키와 공공데이터포털 키를 혼동하지 마세요.

`EXCERPT_MAX`는 Settings → Secrets and variables → Actions → **Variables**에 등록할 수 있는 공개 설정입니다. 기본 `100`, `0`이면 발췌 수집·카드 표시를 끕니다. 첨부파일·이미지·문의처는 수집하지 않습니다. 발췌는 지정된 본문 영역의 원문에서만 가져옵니다.

## 수집 결과 해석

- `ok`: 관련 후보 1건 이상. `partial_failure`이면 일부 상세/보조 경로 확인 필요.
- `empty`: 접속 성공·분류 0건. 원문 공고 부재 또는 목록·분류 문제인지 사람이 확인해야 합니다.
- `fail`: HTTP/robots/파싱 실패. 다른 출처 수집은 계속하고 기존 공고는 유지합니다.
- `disabled`: 키·RSS 주소 미등록 또는 1차 제외(IRIS).
- `raw_count`: 필터 전 목록 수, `count`: 분류 후 후보 수(기관 간 중복 제거 전).
- `requests`에는 robots 허용 여부와 HTTP 코드만 기록합니다. 인증 URL·본문·개인연락처는 기록하지 않습니다.
- 마지막 갱신은 관련 공식 후보를 성공적으로 확인한 수집 완료 시각입니다. 모두 실패하거나 0건이면 이전 시각을 유지하고 `last_attempt_at`만 기록합니다. 26시간 이상 경과 또는 활성 출처 전체 실패 시 경고합니다.
- 정식공고의 시작일 또는 마감일이 없으면 **일정 확인 필요**입니다. 날짜를 추정하지 않습니다. 마감 시각·일자 계산은 KST 기준입니다.
- 원본 게시물 ID → 원문 URL → 기관·연도 포함 공고번호 순으로 병합합니다. 제목·기관·일정 일치는 중복 가능성만 기록합니다. 재공고는 별도 기록으로 연결하고 변경 전후 마감일·시각을 보존합니다.
- 사용자 원본 레코드는 유지합니다. 초안이 오분류한 자동 기록은 삭제하지 않고 `excluded_reason`으로 보관하여 목록에서 제외합니다.
- 농진청은 현재 메인 화면 노출분만 시범 수집합니다. IPET·IITP 차단, KOAT robots 확인 불가, KEIT 동적 목록 등은 우회하지 않습니다. NTIS·과기부 API가 해당 기관 공고를 얼마나 보완하는지는 연결 후 확인해야 합니다.

## 개발 검증

```sh
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
node --test tests/ui.test.cjs
python scripts/collect.py
python -m http.server 8765 --bind 127.0.0.1
```

로컬 화면은 `http://127.0.0.1:8765/`에서 확인합니다. 테스트의 샘플 XML/HTML은 합성 자료이며 운영 데이터가 아닙니다. 실제 키가 없는 API 테스트는 실연결 검증이 아닙니다.

## 월 1회 점검

1. Actions에서 가장 최근 실행이 성공했는지, 예약 실행이 꺼지지 않았는지 확인합니다. 공개 저장소는 60일간 활동이 없으면 예약 실행이 비활성화될 수 있습니다. 자동 데이터 커밋만으로 이를 예방한다고 가정하지 않습니다.
2. 사이트 마지막 갱신과 출처 상태를 확인하고 정상 공고 2~3건을 공식 원문과 대조합니다. 파싱 0건·실패가 지속되면 해당 어댑터를 점검합니다.
3. 키 만료·API 변경·GitHub 무료 정책 변경 여부를 확인합니다. 모바일에서도 같은 갱신 시각과 공고가 보이는지 확인합니다. 관심 공고는 기기별 저장입니다.
4. 월별 JSON 분할·분야 사전 점수·외부 장애 감시는 이후 별도 안정화 범위입니다. 7일 21회 실행 추적은 이번 배포 검증에 포함하지 않습니다.

GitHub 안내: [예약 실행 지연과 비활성화](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule), [Pages Actions 배포](https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages).

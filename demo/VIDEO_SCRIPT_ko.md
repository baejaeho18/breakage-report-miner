# 데모 영상 대본 (약 4분, 한국어)

화면: 터미널(VS Code 통합 터미널 권장, 글자 크게) + 브라우저 탭 1개(GitHub 이슈).
녹화 전: `.venv` 활성화, `ANTHROPIC_API_KEY` 설정, `data/threads.jsonl`과 `data/records.jsonl`이 이미 있는 상태.
(키가 화면에 나오지 않게 미리 설정해 두세요.)

## 0:00–0:40 문제 소개
- 화면: GitHub uAssets 이슈 #34237 (delfi.ee 로그인 깨짐)
- 말: "저는 광고·트래커 차단 때문에 웹사이트가 깨지는 문제와 mixed tracking script 수리를 연구합니다.
  필터 리스트 저장소에는 이런 breakage 신고가 수만 건 있는데, 어떤 기능이 깨졌고, 어떤 규칙이 무엇을 막았고,
  어떻게 고쳤는지가 신고, 댓글, 다른 저장소의 커밋에 흩어져 있습니다. 지금까지는 손으로 옮겼습니다."

## 0:40–1:20 수집
- 명령: `python -m brminer collect --limit 100`
- 말: "GitHub API로 신고, 댓글, 라벨, 그리고 수정 커밋의 patch까지 모읍니다. 전부 캐시되어 재실행 비용이 없습니다."

## 1:20–2:20 구조화 추출과 검증
- 명령: 저장된 결과를 보여 주기 `findstr 34237 data\records.jsonl` 와 `python -m brminer verify`
  (주의: `mine --force`는 기존 records.jsonl을 덮어쓰므로 녹화 중에는 쓰지 마세요. LLM 출력은 실행마다 조금씩 달라집니다.)
- 말: "LLM이 스레드 하나를 스키마가 고정된 레코드로 바꿉니다. 깨진 기능, 원인 리스트, 원인 리소스,
  수정 방식, mixed script 여부와 근거 인용문까지 나옵니다. 중요한 건 마지막 줄의 검증입니다.
  인용문이 원문에 실제로 있는지, 수정 필터가 실제 커밋에 있는지, 원인 리스트가 메인테이너 라벨과 같은지를
  LLM을 믿지 않고 코드로 확인합니다."
- #34237 결과를 짚기: Piano identity 엔드포인트 → login_auth, EasyPrivacy(라벨과 일치), 인용 5/5 확인. mixed는 "unclear"로 나온 이유(신고자가 "might"라고만 씀)도 한계로 언급.

## 2:20–3:20 새 신고 triage (RAG)
- 명령: `python -m brminer triage --file samples/new_report.md`
- 말: "새 신고가 들어왔을 때, 제 데이터셋에서 비슷한 해결 사례를 찾아 근거로 쓰고, 원인과 uBO 필터를 제안합니다.
  인용한 과거 사례 번호도 실제로 검색된 것인지 확인합니다."
- 이어서 `python -m brminer triage --issue 32857 --min-sim 0` : 과거 DataDome 사례(#28983)를 근거로 EasyPrivacy와 DataDome 예외 필터를 맞히고, 아래에 실제 수정 커밋이 출력되는 화면을 보여 주기.

## 3:20–4:00 평가와 한계
- 화면: `reports/triage_eval.md` 표, `reports/dataset_report.md`의 mixed-script 사례 목록
- 말: "같은 모델이라도 제 데이터셋을 붙였을 때와 안 붙였을 때를 비교했습니다. 원인 리스트 정확도는
  휴리스틱 5/37, LLM 단독 7/37, 데이터셋을 붙이면 11/37이고, 추출 단계에서는 라벨 일치가 34/37입니다.
  처음에는 LLM이 디스크에 있던 정답 파일을 읽어서 점수가 부풀었는데, 도구를 끄고 다시 쟀습니다.
  한계는, mixed 여부에는 정답이 없어서 제가 직접 검토해야 하고, 스크린샷에만 있는 정보는 못 본다는 점입니다.
  그래도 데이터셋을 늘리는 가장 지루한 부분을 대신해 주기 때문에 과제 후에도 계속 쓸 생각입니다."

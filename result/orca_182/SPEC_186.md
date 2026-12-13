# 추가 조회 지시 · 요청 #186 (#184 재개)

작성: Claude Code (Opus 5.5, Orca 조정자) · 2026-12-14

## 브라우저 경로 변경

- Codex의 Chrome 브라우저 도구(@Browser, unified-computer-use)는 **쓰지 않는다**. Orca에서 띄운 Codex에는 브라우저 접근 호스트가 주어지지 않는다(Codex 버그, stablyai/orca#38117, openai/codex#57641).
- 대신 **Orca 내장 브라우저**를 `orca` CLI로 조작한다. 격리 프로필 `네이버 판매자`(id `c707133d-757b-4464-8643-4d0e0f4008c4`)의 탭을 쓴다.
  - 탭 확인: `orca tab list --json` → `profileLabel`이 `네이버 판매자`인 탭만 쓴다. 판매자센터 `sell.smartstore.naver.com`, 네이버애즈 `ads.naver.com`.
  - 전환: `orca tab switch --page <browserPageId>`
  - 읽기: `orca snapshot`, `orca get --what text|url|title`, `orca screenshot --format png`
  - 이동: `orca goto --url <URL>`, `orca click --element @eN`(조회용 메뉴·탭·날짜 선택·다운로드 버튼만), `orca scroll`, `orca wait`
  - 새 탭이 필요하면 `orca tab create --url <URL>` 후 `orca tab profile set`으로 `네이버 판매자` 프로필에 붙인다. Default 프로필은 쓰지 않는다.
- 사용자가 이 프로필에서 taejun 계정으로 로그인해 두었다. 첫 단계에서 판매자센터 화면에 '로그인하기'가 보이면 **로그인하지 말고** 멈춰 HANDOFF_186.md에 적고 `worker_done`으로 보고한다. 비밀번호 입력·2단계 인증·.env 사용은 금지다.
- `orca fill`, `type`, `inserttext`, `upload`, `eval`은 날짜·검색어 입력처럼 조회에 꼭 필요한 경우만 쓴다. 저장·신청·제출 버튼은 누르지 않는다.

## 할 일

`result/orca_182/SPEC_184.md`의 "할 일" 2~4번을 그대로 수행한다(A3·A2 우선, A4·A5·B5 CSV, B3·C2·E1·C1·C4·C5·B4·C8, D1, D2). 금지 사항은 `SPEC.md` 4절 전체를 따른다.
- CSV 다운로드가 Orca 브라우저에서 파일로 떨어지지 않으면, 화면 표를 `orca snapshot`/`get --what text`로 읽어 CSV로 옮기고 행 수·합계를 화면 합계와 대조한다.
- 캡처는 `result/orca_182/captures/`에 `184_*.png`로 저장한다. 구매자 정보·계정 이메일이 보이면 저장하지 않는다.
- 결과는 `result/orca_182/HANDOFF_186.md`(기존 HANDOFF 8개 항목 형식)와 `channel_matrix.csv` 상태 갱신. 공유 기록 파일은 수정하지 않고 커밋하지 않는다.
- 차단·보안 확인 화면이 나오면 멈추고 기록한다. 같은 실패를 반복 시도하지 않는다.

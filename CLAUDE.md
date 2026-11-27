# CLAUDE.md — translateViewer

한국어 설교 음성을 실시간으로 다국어 자막(프로젝터/OBS/모바일)으로 송출하는 시스템.
FastAPI + WebSocket, 온라인(Gemini Live) / 오프라인(Qwen3-ASR + TranslateGemma) 2-track.

---

## ★ 작업 시작 전 필수 — 협력보고서를 먼저 읽는다

이 저장소는 **여러 Claude 에이전트가 번갈아 작업**합니다.
무엇을 하든 **먼저** [`docs/collaboration-report.md`](docs/collaboration-report.md) 를 읽으세요.
(영문: `docs/collaboration-report.en.md` — 두 파일은 항상 같은 내용을 유지합니다.)

핵심 규칙 요약 (자세한 내용은 보고서 0장·0.1장):

1. **착수 전** — 8장 "Live Work Log" 에 3줄을 적는다 (시작 / 계획 / 다음 단계).
   **코드를 만지기 전에** 적습니다. 사용량 만료·크래시는 예고 없이 오므로,
   끝난 뒤에 쓰려던 기록은 남지 않습니다.
2. **복구 정보 먼저** — 중단되면 다음 에이전트가 어디서부터 이어받을지 함께 적는다
   (건드린 파일, 브랜치명, 되돌리는 법).
3. **작업 보드** — 4장에서 해당 항목을 `🔴 미착수` → `🟡 진행중`(이름·날짜) → `🟢 완료` 로 옮긴다.
4. **완료 후** — 3장에 결과를 요약하고, **무엇으로 검증했는지** 적는다 (주장만 쓰지 않는다).
5. **파일 소유권** — 5장 "파일별 점유 현황" 을 확인한다. 다른 Agent 소유 파일은 임의로 고치지 않고
   6장 "인계 메모" 에 먼저 남긴다. (예: `docs/analysis-report*.md` 는 Agent A 소유)

---

## 실행 / 종료

```bash
./start.sh     # 가상환경 활성화 + 서버 실행 (별칭: sermon)
./stop.sh      # 포트를 잡고 있는 고아 서버 정리
```

- 포트(기본 8000)가 이미 쓰이면 `start.sh` 가 물어봅니다 → `y` 를 누르면 기존 서버를 정리하고 실행.
- `[Errno 48] address already in use` 가 반복되면 **고아 서버(PPID=1)** 입니다. `./stop.sh` 로 정리하세요.
- 브라우저 탭을 닫아도 서버는 **종료되지 않습니다**. 종료는 터미널 `Ctrl+C` 또는 `./stop.sh`.
- 설정은 `.env` (예시는 `.env.example`). `.env` 는 절대 커밋하지 않습니다.

## 테스트

```bash
GEMINI_API_KEY=test .venv/bin/python -m pytest tests/ -q
```

현재 **125개 통과**. 코드를 바꿨으면 커밋 전에 반드시 전부 통과시킵니다.

---

## 구조

```
server/
  ws_server.py          FastAPI 앱 · lifespan · 라우트 · WS 엔드포인트 (+ 하위 모듈 재노출)
  constants.py          전역 상수 (쿨다운 · 한도 · 라벨 · 경로)
  hub.py                WS 연결 관리 (브로드캐스트 · 접속 상한)
  validation.py         입력 검증 (색상 · 언어 · 스타일 살균)
  app_state.py          AppState · LangWorker — 런타임 상태
  orchestration.py      오디오 파이프라인 · 백엔드 전환 · 하트비트 · 유휴 자동 종료
  commands.py           운영자 명령 처리 (쿨다운 포함)
  logging_setup.py      로깅 설정
  translation_backend.py / live_session.py / local_backend.py   백엔드 구현
  audio_input.py        오디오 입력 · 입력 게인 · 레벨 측정
  subtitle_engine.py / sermon_script.py / glossary.py / config.py
web/
  operator/   운영자 대시보드   subtitle-overlay/  송출 화면(OBS/프로젝터)
  mobile/     모바일 자막       qr-view/           QR 안내
docs/   collaboration-report(★) · handover · setup-guide · analysis-report · troubleshooting-log
```

### ⚠️ 모듈 참조 주의

`ws_server.py` 는 하위 모듈을 `__all__` 로 **재노출**만 합니다.
따라서 테스트에서 `monkeypatch.setattr(ws_server, "MAX_WS_CLIENTS", 0)` 같은 패치는 **효과가 없습니다.**
상수·함수를 패치하거나 직접 참조할 때는 **실제 정의된 모듈**을 대상으로 하세요.

```python
import hub as hub_module                               # ✅ 실제 정의 모듈
monkeypatch.setattr(hub_module, "MAX_WS_CLIENTS", 0)
```

임포트 경로는 `tests/conftest.py` 가 **`server/` 폴더 자체를 `sys.path` 에 넣습니다.**
그래서 패키지 접두사 없이 `import hub`, `from constants import ...` 처럼 씁니다
(`from server import hub` 가 아닙니다).

---

## 이 프로젝트에서 자주 틀리는 것

- **"전사가 안 된다" ≠ 백엔드 버그.** 오프라인 VAD 임계값은
  `local_backend.SILENCE_RMS` (환경변수 `STT_SILENCE_RMS`, 기본 0.015 ≈ -36.5 dBFS)인데 게이지 바닥은 -60 dBFS 라, 소리가 작으면 조용히 아무 일도 안 일어납니다.
  입력 볼륨/게인을 먼저 확인하세요.
- **온라인 백엔드는 음성을 받지 않습니다.** `live_session.py` 의 `response_modalities=["TEXT"]` 는
  비용 때문에 의도적입니다. 임의로 `AUDIO` 를 켜지 마세요.
- **온라인/오프라인 대칭성** — 한쪽만 고치면 전환했을 때 깨집니다. 둘 다 확인하세요.
- **문서는 한/영 쌍** — `*.md` 를 고치면 `*.en.md` 도 같이 고칩니다.
- **추측 금지, 실측 우선** — 로그·테스트·실제 실행으로 확인한 뒤에 결론을 적습니다.

---

## 커밋 / 푸시

작업이 끝나면 **에이전트가 직접 커밋·푸시**합니다 (협력보고서 0장 4번).

- 논리적 단위로 나눠 커밋하고, 메시지에 **원인·조치·검증**을 담습니다.
- ⚠️ **푸시 전 민감정보 점검 필수**:
  ```bash
  git diff --name-only origin/main..HEAD | grep -iE '\.env$|token|^data/|secret|\.key$'
  ```
  `.env` · 토큰 · `data/` 가 섞이지 않았는지 확인합니다. (과거 사고 — 보고서 3.2 참고)
- 푸시 실패 시 `git pull --rebase` 후 재시도.
- **이력 재작성(force push, filter-repo)은 사용자 승인 필요** — 다른 Agent 작업을 깨뜨릴 수 있습니다.

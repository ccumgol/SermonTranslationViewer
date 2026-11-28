# Collaboration Report

> **Shared status document for multiple AI agents / developers working on this project concurrently.**
> 한국어: [collaboration-report.md](collaboration-report.md)
> Related: [analysis-report.en.md](analysis-report.en.md) (findings) · [handover.en.md](handover.en.md) (design background) · [setup-guide.en.md](setup-guide.en.md) (operations)

**Last updated**: 2026-07-26 · By: Claude (Agent C, Opus 4.8) · Baseline: commit `978f0fb` + uncommitted work

---

## 0. How to use this document (important)

**Read this before starting work, and update it when you finish.** The goal is to
**prevent duplicated effort and conflicts**.

1. **Before starting**: check that the item is `🔴 Not started` in section 4 (Work Board),
   flip it to `🟡 In progress`, and add your name (agent) and date.
2. **After finishing**: flip to `🟢 Done` and add one line in section 5 describing **how you
   verified it**. (Don't just claim it works — state what you ran.)
3. **File conflicts**: check "File ownership" in section 5. If you'll touch a file another
   agent is working on, leave a note in section 6 first.
4. **Commit policy (changed 2026-07-08)**: agents **commit and push directly** when work is done.
   - Commit in logical units (split mixed concerns); messages state **cause, action, verification**.
   - ⚠️ **Check for secrets before pushing**: run `git diff --name-only origin/main..HEAD` and
     confirm no `.env`, tokens, or `data/` files are included. (See incident §3.2)
   - On push rejection, `git pull --rebase` and retry (concurrent agents).
   - **History rewrites (force push, filter-repo) require user approval** — they can break
     other agents' work.
   - (The previous policy was "the user commits"; now automated.)
5. **Write "recovery info" when you START** (⚠️ most important — see 0.1 below).
   Usage limits and crashes arrive without warning, so **notes written only at the end never get written.**

---

## 0.1 Interruption protocol (usage limits, crashes, forced exit) ★required

Agent work can stop mid-task at any time due to **token/usage exhaustion, session expiry, or
crashes**. With only an "update when done" rule, the board is left showing `🟡 In progress`,
and another agent assumes **"someone is on it, don't touch"** — so the work stalls.

### Rule A — Write 3 lines the moment you start (write-ahead)
When you start, **before touching code**, add this to section 8 (Live Work Log):
```
- [START 2026-07-08 14:30 / Agent B] H-3 command rate limit
  Plan: add a cooldown check at the top of _handle_command in ws_server.py / 2s threshold
  Next step: confirm cooldown value → implement → spam repro test → update docs
```
Even if you're cut off, **this note survives** so the next agent can pick it up.

### Rule B — Update one line per step for long tasks
For anything over ~30 minutes, update just the `Next step:` line as each step completes.
(The last update marks **where it stopped**.)

### Rule C — How the next agent decides
If an item is `🟡 In progress` but the owner seems gone or stale, **verify with evidence** —
don't guess:

```bash
# 1) Uncommitted changes = traces of work in progress (what was being touched)
git status --short
git diff                     # how far it got

# 2) File mtimes = last activity (estimate when it stopped)
ls -lt server/*.py web/**/*.html docs/*.md | head

# 3) Leftovers
git stash list               # may have stashed before stopping
git branch --no-merged main  # unmerged work branches

# 4) Is the code actually in a working state? (may be half-edited)
python3 -m py_compile server/*.py
GEMINI_API_KEY=test python3 -m pytest tests/ -q
```

**Suggested decision table**
| Situation | Verdict | Action |
|---|---|---|
| Uncommitted changes + mtime **hours old** | Interrupted | Read section 8, take over. Mark `🟡 In progress (took over: you)` |
| No uncommitted changes + board says `🟡` | **Stopped right after starting** | Effectively not started → reset to `🔴` and start fresh |
| Tests/compile fail | **Half-edited state** | Finish or revert that part first (report to the user) |
| Ambiguous | — | **Ask the user** (don't revert on your own) |

### Rule D — Discarding work requires user approval
**Never discard another agent's uncommitted work** (`git checkout --`, `git stash drop`)
without user approval. It may be unfinished work and, being uncommitted, is unrecoverable.

### Rule E — Minimum the user can do
If an agent stops abruptly, one line from the user is enough:
```
- [INTERRUPTED 2026-07-08 15:10] Agent B stopped (usage limit). Item above needs a new owner.
```

---

## 1. Participants and roles

| Participant | Responsibility / contribution | Last active |
|---|---|---|
| **User (owner)** | Requirements & prioritization, real-device testing, billing & API keys, direction approval | Ongoing |
| **Agent A** (analysis) | In-depth codebase analysis → [analysis-report.en.md](analysis-report.en.md) (found 2 CRITICAL security issues) | 2026-07-07 |
| **Agent B / Claude** (implementation) | Initial full implementation + documentation; verified analysis findings and implemented **security hardening phase 1** | 2026-07-08 |
| **Agent C / Claude** (Opus 4.8) | Operator-screen usability (scrolling, volume warning, gain, connection state, 1920x1080 layout, OBS URL copy), operational stability (port-conflict prevention, stop.sh, idle auto-stop, token UX), code quality (`logging` migration, **ws_server split into 7 modules**), documentation upkeep | 2026-08-13 |

> Working model: **Agent A diagnoses → user prioritizes → Agent B implements & verifies.**
> This worked well (both CRITICAL findings were reproduced as real vulnerabilities).

---

## 2. Current project state

> As of: 2026-08-13

| Area | State |
|---|---|
| Features | **Production-usable**: online/offline dual track, 1–3 languages, mobile subtitles & QR, script correction, input level & gain, idle auto-stop (optional), OBS URL copy |
| Tests | **106 passing** — pure logic + 11 WS/auth + 8 abuse-limit + 10 style + 16 info-exposure + 7 VAD-join + level/gain + 8 device-fallback, etc. |
| Code structure | `ws_server.py` **split into 7 modules** (constants/hub/validation/app_state/orchestration/commands + ws_server at 460 lines), `print`→`logging`, ruff adopted |
| Docs | README · setup-guide · troubleshooting · handover · analysis · collaboration (KO/EN). **This document is the single source of truth for detailed history** |
| Security | **C-1·C-2·H-1·H-3·H-4·M-1·M-2·M-3·M-5·L-1 done**. Remaining: H-2 (HTTPS/WSS) — only needed if exposed publicly (deferred, LAN-only) |
| Operations | start.sh port pre-check (y/N), `stop.sh` (cleans up orphaned servers), token sessionStorage, single-screen 1920x1080 layout |
| Deployment | LAN-only assumption. `main` is stable; risky changes go on branches then merge `--no-ff` |

---

## 3. Recently completed (2026-07-08, security phase 1)

CRITICAL findings from Agent A's analysis were **reproduced → fixed → re-verified**.

### Vulnerabilities actually reproduced before the fix
```
✅ Connected (Origin=evil.example.com was NOT rejected)
⚠️  Broadcast stopped WITHOUT a token → active = False
```
> This proved the "trusted LAN" assumption alone does not protect the server.
> Agent A's diagnosis was accurate.

### Fixes applied
| ID | Change | Files |
|---|---|---|
| **C-1** | Validate **WebSocket Origin** before accept; close `4403` on mismatch. Allows same host (Host header) & localhost, allows non-browser clients (no Origin), extra allowlist via `ALLOWED_ORIGINS` | `server/ws_server.py` |
| **C-2** | **Auto-generate token** (`secrets.token_urlsafe(18)`) when exposed on LAN → the "no auth" state no longer exists. Prints the access URL and writes `data/runtime/operator_url.txt` (mode 600); `start.sh` opens that URL | `server/config.py`, `server/ws_server.py`, `start.sh` |
| **H-1** | `hmac.compare_digest` constant-time compare + **close connection after 5 auth failures** + 0.5s delay per failure | `server/ws_server.py` |

### Verification after the fix (actually executed)
```
C-1 external Origin   : ✅ blocked (InvalidStatus)
C-2 command w/o token : ✅ rejected (auth_error)
Legit operator (token): ✅ works (active=False)      ← no functional regression
H-1 brute force       : ✅ connection closed (ConnectionClosedError)
Mobile subtitles (LAN): ✅ works (verified via 192.168.1.190)
Unit tests            : ✅ 20 passed
```

### Design decisions other agents should know
1. Chose **token auto-generation over fail-fast startup** — a server that refuses to start
   right before a service is the bigger risk. Operator experience is unchanged
   (`start.sh` opens the tokenized URL automatically).
2. **Origin rule = "same as the Host the browser connected to"** — so phones opening `/m`
   via the LAN IP keep working. Use `ALLOWED_ORIGINS` for proxies/other domains.
3. `WS_HOST=127.0.0.1` (local-only) **does not generate a token** — no exposure, no friction.
4. The token file was later moved **outside the repo** ($TMPDIR) — see incident §3.2.

### Commit status
Security phase 1 landed in commit `a3f4fe0` (committed by the user). Follow-up work was pushed as
`a8ae88d` (token-file incident fix) · `de0f376` (security tests) · `5c52954` (collaboration report).
`docs/analysis-report.md/.en.md` are Agent A's output and were not modified by Agent B.

---

### 3.1 WS/auth integration tests (2026-07-08, Agent B)

Added **regression tests** now that security logic has landed.

- New file: `tests/test_ws_security.py` (11 tests)
  - Origin: external blocked / same host allowed / **mobile LAN IP allowed** / no-Origin allowed / `ALLOWED_ORIGINS`
  - Auth: missing & wrong token rejected / valid token works / **connection closed after repeated failures**
  - Token auto-gen: created when exposed on LAN / not created for local-only
- Isolation: `lifespan` opens audio devices/models, so **`pipeline` is mocked** to avoid touching
  real hardware or external APIs (reuse this pattern when adding tests).
- **Effectiveness verified (mutation testing)** — security code was deliberately disabled to confirm the tests catch it:
  ```
  Origin check disabled → 1 failed  (good: catches the hole)
  Token check disabled  → 3 failed  (good)
  After restore         → 31 passed, code restored (diff verified)
  ```
  → Confirms these aren't vacuous always-pass tests.
- Dependency: `httpx` required by `fastapi.testclient`; added to `requirements-dev.txt`.

---

### 3.2 ⚠️ Incident: token file committed to a PUBLIC repo (2026-07-08, resolved)

**Recorded so nobody repeats it.**

- **What happened**: while implementing C-2, the operator URL containing the token was written to
  `data/runtime/operator_url.txt`; that file landed in commit `a3f4fe0` and was **pushed to the
  PUBLIC repository**.
- **Why it wasn't prevented (2 root causes)**
  1. `.gitignore` had `data/runtime/   # comment` — **gitignore treats a trailing inline comment
     as part of the pattern**, so the rule never matched. (Verify with `git check-ignore -v <file>`.)
  2. Meanwhile the file had already been `git add`ed, and **tracked files cannot be excluded**
     by `.gitignore`.
- **Actual risk: low.** Auto-generated tokens are **regenerated on every startup**, so the leaked
  value was already invalid (verified: committed value ≠ current value). Had a fixed
  `OPERATOR_TOKEN` been in use, this would have been a **serious incident requiring rotation**.
- **Actions taken**
  1. `git rm --cached` to untrack (file kept on disk — needed at runtime).
  2. Moved the `.gitignore` comment to **its own line** so the rule actually works.
  3. **Root fix**: moved the token file outside the repo (`$TMPDIR/translateviewer/`) →
     **there is no in-repo path to commit**. `start.sh` updated to read the new location.
- **Lessons / rules for other agents**
  - Store secrets **outside the repository** (`tempfile.gettempdir()`).
  - **Never use inline comments in `.gitignore`**; after adding a rule, confirm with
    `git check-ignore -v <file>`.
  - Check `git status` for unexpected files before committing.

---

### 3.3 Abuse limits H-3 / H-4 (2026-07-08, Agent B)

Thresholds applied after user approval.

| Item | Value | Behavior |
|---|---|---|
| Command cooldown | **2s** (set_backend **10s**) | Broadcasts `command_throttled`, ignores the command |
| Cooldown scope | set_languages·set_backend·set_broadcast·set_device·set_script | Harmless ones (reset, list_devices) excluded |
| Max script | **100,000 chars** | Truncated + `script_truncated` notice |
| Max connections | **100** | New connections closed with `4429` |
| Max message | **512KB** | uvicorn `ws_max_size` (both entrypoints) |

- All tunable via env (`COMMAND_COOLDOWN_SEC`, etc. — see `.env.example`).
- Operator UI shows throttle/truncate notices (KO/EN).
- Tests: `tests/test_ws_limits.py` (8). **Mutation-verified**: disabling the cooldown,
  script cap, or connection cap each caused exactly 1 failure. Total **39 passed**.
- Real-server check: spamming a command gives `script_state → command_throttled(retry_after=2.0)`.

**Testing pitfall (hit for real)**: waiting on `receive_json()` after a command that may send
no response (`set_device` returns silently when `state.capture is None`) makes the test **hang
forever**. Use a command that always responds, or assert on **server state/results** instead.

---

### 3.4 M-2 style validation + mobile language persistence (2026-07-08, Agent B)

**M-2 `set_style` whitelist validation** — previously arbitrary keys were merged into state and
color length was unbounded, so junk values could propagate to every client (including the output screen).

| Field | Allowed |
|---|---|
| `fontSize` | number, clamped 1–20 |
| `padding` | number, 0–30 |
| `maxLines` | int, 0–10 |
| `region` | only `full`/`bottom`/`top` |
| `bgColor` | only `#RGB` or `#RRGGBB` |
| any other key | **dropped** |

- Explicitly rejects `bool` (since `bool` is a subclass of `int` in Python).
- Language colors (`_sanitize_languages`) now use the same `_is_hex_color` check
  (previously only checked a leading `#`).
- Real-server check: malicious input
  `{evil:"<script>", bgColor:"#zzz…3000 chars", fontSize:99999, region:"diagonal", maxLines:9999}`
  → result `{fontSize:20, bgColor:"#000000", padding:4, region:"full", maxLines:10}` (all blocked/clamped)
- Tests: `tests/test_style_validation.py` (10). **Mutation-verified**: disabling the whole
  validator fails 7, disabling only the color check fails 2. Total **49 passed**.

**7.2 Mobile language persistence** — the chosen language is saved in `localStorage` and restored
on reconnect/refresh (the auto-selected language on first visit is saved too). Wrapped in
`try/catch` so private-browsing storage failures don't break anything.

---

### 3.5 Info exposure & endpoint hardening M-1 / M-3 / L-1 (2026-07-08, Agent B)

**M-1 init split** — previously unauthenticated connections (attendee phones, output screen)
also received the device list, backend name, and script term count, exposing internals to anyone
who knows the URL.

| Payload | Contents |
|---|---|
| public `init` (no auth) | `style`, `output_enabled`, `layout`, `languages` — only what screens need |
| `operator_init` (after auth, once) | `devices`, `current_device`, `backend`, `broadcasting`, `script_terms`, `default_colors`, `max_languages` |

- The operator screen sends a harmless command (`list_devices`) right after `init` to **trigger
  auth**, then receives `operator_init` and behaves exactly as before.
- ⚠️ **Note for other agents**: on first successful auth, `operator_init` arrives **first**, so
  code/tests waiting for a command reply must skip it. Three existing tests broke for this
  reason; their helpers (`_send`/`_cmd`) now skip `operator_init`.

**M-3 `/qr.svg` length cap** — over 512 chars (`MAX_QR_TEXT_CHARS`) returns 400. Without a cap,
arbitrary text could be used to mass-generate QR codes and burn CPU (open-proxy abuse).

**L-1 security headers** — every HTTP response gets `X-Frame-Options: SAMEORIGIN`,
`X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`
(the last one prevents **tokenized URLs** from leaking outward).

**Real-server verification**
```
L-1 headers   : x-frame-options: SAMEORIGIN / nosniff / no-referrer  ✅
M-3 QR        : 26 chars → 200 · 600 chars → 400  ✅
M-1 pre-auth  : no leaked fields, only 4 public fields  ✅
M-1 post-auth : operator_init received (6 devices)  ✅
```
Tests: `tests/test_info_exposure.py` (11). **Mutation-verified**: disabling M-1 fails 1, M-3
fails 2, L-1 fails 4. Total **60 passed**.

---

### 3.6 M-5 lockfile · mobile accessibility · VAD re-assembly (2026-07-08, Agent B)

**M-5 dependency pinning + vulnerability scan — found and fixed real CVEs.**
```
pip-audit → Found 3 known vulnerabilities in 1 package
  pyasn1 0.6.3  PYSEC-2026-3455 / 3456 / 3457  (fix: 0.6.4)
→ upgraded to 0.6.4, rescan: No known vulnerabilities found ✅
→ full test suite still passes (no regression)
```
- Created `requirements.lock` (73 pinned) — use it in production for a reproducible set.
- Documented lockfile usage and `pip-audit` in `requirements.txt`.
- Pinned `pyasn1>=0.6.4` (indirect dependency, but it had the CVEs).

**Mobile accessibility (`/m`)** — for senior attendees.
- Top bar: **`A−` / `A+`** (3 text sizes: 1 / 1.3 / 1.6×), **`◐`** (high contrast: white bg, black text)
- Choices persist in `localStorage`. Implemented via a CSS variable (`--scale`) so the existing
  vw-based responsive sizing still works.

**VAD sentence re-assembly** — when the 8-second force-cut split a sentence, fragments were
translated separately, breaking context and causing mistranslations. Now fragments are
**joined until the sentence ends** and translated once.
- Flush immediately (to avoid subtitle lag) when: ends with sentence punctuation / the cut came
  from silence (likely a sentence end) / `STT_MAX_JOIN_SEGMENTS` (default 2) reached.
- **The Korean display still updates per fragment** for responsiveness — only translation waits.
- Set `STT_MAX_JOIN_SEGMENTS=0` to restore the old behavior if latency matters more.
- Tests: `tests/test_vad_join.py` (7, the flush rules). Total **67 passed**.

**Environment note**: after a USB re-plug the audio device **index changed 2→4**, so the local
backend failed to start. Fixed by setting `.env` to the device **name**
(`AUDIO_INPUT_DEVICE=Vocaster Two USB`). Prefer names — indices shift on re-connect.

---

### 3.7 ⚠️ Regression: cached screens made features look missing (2026-07-08, fixed)

**Symptom**: on the operator screen the **audio device could not be selected** and the
**online/offline backend toggle was gone** (badge showed `…` with an "operator token required" warning).

**Root cause**
1. The server was fine — verified directly over WebSocket: `operator_init` (devices=6) arrived.
2. The served HTML was fine — it contained the `operator_init` handler.
3. **No `Cache-Control` header.** FastAPI's `FileResponse` sets `ETag`/`Last-Modified`, so the
   browser **reused the old JS via 304**. The old JS had no `operator_init` handler, so the
   device list and backend badge never got filled.
   → The M-1 (init split) change regressed **only on cached pages**.

**Fix**
- HTML screens (`/`, `/operator`, `/m`, `/qr-view`) now send
  `Cache-Control: no-store, must-revalidate` and drop `ETag`/`Last-Modified`.
- QR/icons still cacheable (avoid needless re-downloads).
- Implementation pitfall: Starlette's `MutableHeaders` has **no `pop()`** → caused a 500; use `del`.
- Added 5 tests (`test_info_exposure.py`): no-store + validator removal on 4 screens, QR cacheable.

**Lesson**: if a frontend change makes features "disappear", **suspect caching first** and check
headers with `curl -sI`. Fixing it **server-side** beats asking users to hard-refresh.

---

### 3.8 ⚠️ Real cause: auto token changed on every restart (2026-07-08, fixed)

After the §3.7 cache fix, the **device selector stayed empty and the backend toggle was still
missing**. Re-diagnosis showed the cause was **not caching but the token**.

**How it was narrowed down (no guessing)**
1. Checked the server directly over WebSocket → `operator_init` (devices=6, backend=local) arrived fine.
2. Opened the latest tokenized URL in a real browser → **worked** (6 devices, badge shown).
3. The two user screenshots had **different tokens** (`a8gBuEv8…` → `E1sBjShyz…`)
   → the token was **regenerated on every restart**, invalidating already-open tabs.
4. Reproduced with an old token → `auth_error` → no `operator_init` → empty device list.
   **Exactly the reported symptom.**

**Fix**
- Persist the auto-generated token (`$TMPDIR/translateviewer/operator_token`, mode 600) and
  reuse it across restarts, so open tabs/bookmarks stay valid. Verified: same token before/after restart.
- Show a **large red banner** explaining the cause and the fix when the token is invalid
  (previously only a small warning that was easy to miss).

**Lesson**: when told "still broken after your fix", don't assume your change caused it —
**reproduce the symptom from scratch**. §3.7 (caching) was a real issue, but not the cause here.

### 3.9 Requested features: system audio · automatic transcript saving (2026-07-08)

- **System sound input**: already possible via virtual devices (BlackHole etc.), but hard to
  recognize — the device list now marks them **🔊 system audio** (`system_audio` flag).
  Useful for testing with YouTube videos.
- **Automatic transcript saving**: `LOG_TRANSCRIPTS` now defaults to **on** (the user judged
  transcription quality more critical than translation). Two formats are written:
  - `data/logs/sermon-<time>.txt` — human-readable `[10:56:21] (한국어) …`
  - `data/logs/sermon-<time>.jsonl` — machine-readable
  The path is printed at startup. Disable with `LOG_TRANSCRIPTS=0`.

---

### 3.10 Input level meter — "BlackHole selected but nothing transcribes" (2026-07-26, resolved)

**Symptom (user)**: operator screen looked fine, BlackHole 2ch was selectable, but nothing
was transcribed. "There seems to be no input signal."

**Diagnosis**: measured instead of guessing. Captured 3s from BlackHole →
`29 callbacks, peak RMS = 0.000000`. The stream opened and callbacks fired, but **every
sample was zero**. `system_profiler` showed the macOS default output was still the speakers.

**Cause**: not a code bug. BlackHole is an output→input loopback device, so unless
**macOS System Settings → Sound → Output** is switched to BlackHole, no audio ever flows in.
Selecting the input device is not enough.

**The real problem was unobservability**: everything looked correct on screen, so there was
no way to see that the signal was zero. That is exactly why the user asked for a meter.

**Implementation**
| Layer | What |
|-------|------|
| `audio_input.py` | Accumulate per-chunk RMS as a peak in the audio callback; `pop_level()` consumes and resets. `rms_to_dbfs()` floors at -60dB. Peak resets on device switch so the old device's signal can't look live |
| `ws_server.py` | `Hub._operators` tracks **authenticated operator sockets only**. `_level_heartbeat()` pushes `{"type":"level", dbfs, silent}` every 0.2s to those sockets only (5×/s to dozens of phones would be waste) |
| `operator/index.html` | Colour-scaled bar + dB readout. After 4s of silence, a hint **tailored to the selected device** (🔊 computer audio → change the macOS output; mic → check power/connection) |

**Two design calls**
- **Peak, not average**: averaging buries short speech in the surrounding silence and the bar
  barely moves.
- **No gradient on the bar itself**: the first version put the green→red gradient on the bar,
  and when the bar shrank the colours compressed so **green-yellow-red repeated three times**
  (caught in a screenshot). A colour scale must stay fixed regardless of bar length, so the
  gradient now lives on the container and an **overlay masks the not-yet-reached portion**.

**Verification** (measured in-browser)
- Vocaster → `-24 dB`, bar 59% (real room noise)
- BlackHole → `silent`, bar 0%, correct warning text
- Mapping: -60dB→0% / -30dB→50% / -3dB→95% (red zone)
- 85 tests pass (11 new level tests + 2 operator-only delivery tests)

**Note for other Agents**: `Hub` now has an `_operators` set. `unregister()` must remove from
both sets (otherwise we keep sending to dead sockets), and frequently-updating operator-only
data should use `send_operators()` rather than `broadcast()`.

### 3.11 Transcript/translation panes growing without bound + offline "no transcription" diagnosis (2026-07-26, Agent C)

**Issue 2 — operator transcript/translation panes expanded vertically forever (done)**
- Cause: the server's `RollingTranscript` keeps a 16-line / 1200-char tail, but `.source` and
  `.target-line` in `operator/index.html` had no `max-height`/`overflow`, so the cards grew off
  screen — the top of the dashboard was pushed away and you had to scroll to see the latest line.
- Fix: `max-height` on both panes (source 7.5em=150px / target 6em=126px) + `overflow-y:auto`
  + `overscroll-behavior:contain`. On new subtitles (`case "source"`/`"subtitle"`),
  `scrollTop=scrollHeight` **auto-scrolls to the bottom so the newest text is always visible**.
- Verification (measured in-browser, file://): injecting 16 lines gives `maxHeight=150px,
  overflowY=auto, isOverflowing=true, scrolledToBottom=true`; `target-line` confirmed at `maxHeight=126px`.

**Issue 1 — nothing transcribed from BlackHole after switching offline (cause confirmed + observability warning added, done)**
- Measured: `/health` → `backend=local, audio_device=6` (BlackHole); screenshot input level **-42dB**.
- Key diagnosis: the VAD silence threshold `SILENCE_RMS=0.015` = **-36.5 dBFS**. A -42dB signal
  is below it, so everything was judged silence → no utterance windows → `transcribe()` never called.
- **Confirmed by the user**: raising the system **volume to 100% started transcription.** Not a
  switching bug — the **input volume was below the STT threshold**. Online (Gemini) transcribes
  quiet audio thanks to its own gain handling, while offline STT discards sub-threshold signal
  entirely → "works online, not offline".
- The switching logic is correct in code (`switch_backend`→`GeminiBackend.aclose`→recreate
  `LocalBackend`→fanout preserved→KoreanSTT restarted). No fix needed.
- **Observability improvement (prevents recurrence)**: added a **`too_quiet` warning** for the
  dead zone between the meter floor (-60dB) and the STT threshold (-36.5dB), where the bar looks
  green but nothing transcribes. The server judges it with `_is_too_quiet(rms, online, silent)`
  only while offline and rides it on the level message; the operator screen shows "sound is too
  quiet to transcribe, raise the volume" (KO/EN) after 3 seconds. The silence (-60dB and below)
  warning takes precedence. Same observability philosophy as §3.10 — remove "looks fine on screen
  but doesn't work" situations.
- Verification: 4 new server tests (`test_audio_level.py`, covering threshold boundary, online,
  and silence branches — **89 passed**). Client state machine simulated in the browser
  (quiet 3s / silent 4s / precedence / recovery), no console errors.
- Files: `server/ws_server.py` (`_is_too_quiet` + `too_quiet` in the level message),
  `web/operator/index.html` (warning state machine silent|quiet|none + i18n), `tests/test_audio_level.py`.
- Not adopted (unnecessary for now): lowering `STT_SILENCE_RMS` trades off false positives on
  noise, so it was deferred. Raising the volume plus the warning is enough; it stays env-tunable.

### 3.12 Preventing repeated port conflicts + clearer token message (2026-07-26, Agent C)

**Background**: the user ran `sermon` (start.sh) repeatedly without stopping the existing server
→ each run failed silently with `[Errno 48] address already in use` (three consecutive failure
logs). Worse, every failed startup printed "🔐 An operator token was auto-generated" with a
different token, making it look like the token kept changing.

**Diagnosis (measured)**:
- Only one real server was LISTENing on 8000, `PID 60004` (started 11:10). The repeated runs
  died immediately on the port conflict (confirmed with `ps` — dead PIDs).
- The token-reuse logic (`config._load_or_create_token`) was **working correctly**: the token
  file value `I21T0zGQ8C…` **matched** the operator URL in the screenshot and the value the
  running server used (measured). It was being reused.
- The problem was that the `token_autogenerated` flag did not distinguish reuse from creation,
  so the message always said "auto-generated" (the source of the confusion). The token mismatch
  in the logs was an early artifact from before the file was established.

**Fixes**:
1. **start.sh port pre-check** (user's choice: ask, then kill): before starting, check with
   `lsof -ti:PORT -sTCP:LISTEN` → if occupied, ask "Stop it and start a new one? [y/N]" → on
   yes, `kill` (wait up to 5s, then `kill -9`) and continue; on no, print the existing URL and
   `exit 0`. The check is skipped when `lsof` is unavailable.
2. **Token message branching**: `_load_or_create_token → (token, reused)` tuple plus
   `Settings.token_reused`. ws_server now prints "reusing the saved operator token" on reuse and
   "was auto-generated" for a new one.

**Verification**:
- start.sh decline (N) path measured: existing server on 8000 (60004) detected → prompt →
  "cancelled" → `exit 0`, **existing server preserved** (not killed, as expected for N).
  `bash -n` syntax OK.
- 3 token-reuse tests added (`test_parsing.py`): creates & saves a new token / reuses the same
  value across restarts (regression guard for open tabs) / ignores a too-short file.
  **92 passed**. `py_compile` OK.
- Files: `start.sh`, `server/config.py`, `server/ws_server.py`, `tests/test_parsing.py`.

**Lesson (handover note strengthened)**: the section-6 pitfall "check the port when restarting"
is now **prevented in code**. Re-running `sermon` prompts instead of failing pointlessly.

**Extra diagnosis — orphaned "ghost" servers were the root cause of the repeated conflicts**
(answering the user's question "does closing the browser tab stop the server? since when has the
current one been running?"), measured:
- **Closing a tab ≠ stopping the server**: the operator screen is only a WebSocket client; the
  server (uvicorn) is a separate process. Closing the tab just drops the connection
  (`hub.unregister`). To stop the server you must `Ctrl+C`/`kill` that process.
- The server holding 8000, `PID 60004`, **started at 11:10:14 today** with **PPID=1** — an
  **orphaned process** whose original terminal had already exited, so it kept running in the
  background with no terminal. That is the reality behind "I closed the terminal/tab but the
  server is still up".
- It had been started with **`python server/ws_server.py` directly**, not `sermon`
  (= `python -m server`) — confirmed from the `ps` command line (the README's alternate run
  method, or another path).
- Startup history today (from transcript log filenames): **10:54:42 (server A) → 11:10:15
  (server B = the current 60004)**. The user's first `sermon` conflict (~10:59) was caused by
  the already-running **server A** → "it conflicted from the very beginning" is correct.
- **Conclusion**: an uncleaned ghost server had claimed the port, so every later startup failed.
  The start.sh pre-check in §3.12 addresses exactly this. In operation, **keep the terminal that
  started the server open and end it there with `Ctrl+C`** to avoid orphaning.

### 3.13 Code quality phase 1: print → logging (2026-07-26, Agent C)

Per the user's choice (code quality / LAN-only → H-2 deferred), done as a **pure refactor**
(zero functional change). **Phase 1 of 2 complete.**

**Changes**:
- New `server/logging_setup.py`: `setup_logging()` — configures the root logger once (repeat
  calls ignored), format `%(asctime)s %(levelname)-7s [%(name)s] %(message)s`, adjustable via the
  `LOG_LEVEL` env var.
- Each module uses `logging.getLogger("server"/"local"/"live"/"audio"/"config"/"transcript")`.
  The **logger name** now plays the role of the old `[server]` tags.
- `print(...)` → `log.info/warning` by level: operational info = info, failures and ⚠ warnings =
  warning. **34 conversions** total (ws_server 18 · local 7 · audio 2 · live 4 · config 1 ·
  transcript 1 · script cap 1).
- **Deliberately kept as print**: (1) the **operator token URL banner** at server start
  (user-facing notice) and (2) the CLI diagnostic output of `audio_input.py` (`--list`/`--monitor`).
- `setup_logging()` is called from the entrypoints (`__main__.py`, `ws_server.py __main__`) and
  from `lifespan`, so logging is guaranteed on any run path. Removed an unused `import sys` in
  `audio_input`.

**Verification**:
- Real output checked: `18:10:09 INFO [server] 파이프라인 시작 …` renders correctly.
  With `LOG_LEVEL=WARNING`, info is suppressed and only warnings print (level filter works).
- `py_compile` OK, **92 passed** (no functional regression); the only remaining prints are the
  intentional ones above.

**Next (phase 2)**: split `ws_server.py` (1000+ lines) into modules — handled separately
(higher regression risk, so done carefully).

### 3.14 Four follow-ups: stop.sh · idle auto-stop · input gain · WS reconnect (2026-07-27, Agent C)

At the user's request, four follow-ups from the day's issues, each as an **independent commit**
(pure improvements).

1) **stop.sh** (commit 45e1c2e) — finds a server left orphaned by a closed terminal via
   `lsof -sTCP:LISTEN` and shuts it down safely (graceful first, up to 5s wait, then force).
   Reflected in the README run summary.
2) **Idle auto-stop of the broadcast** (commit 71b1286) — `IDLE_STOP_MIN` (default 0 = off).
   When there has been no speech for N minutes while broadcasting, it stops automatically to
   avoid online cost. Judged by `_should_auto_stop()`, re-judged under `reconfig_lock` (so speech
   in the meantime doesn't cause a wrong stop), and `last_speech_at` resets on restart. Operator
   `auto_stopped` notice (KO/EN), documented in `.env.example`.
3) **Input gain slider** (commit e82895a) — amplifies a weak signal 1–8× in the app (int16
   clipping prevents overflow; meter and transcription both reflect it). The finishing piece for
   the too_quiet warning. `set_gain` command (excluded from cooldown — it is a dragged slider),
   state synced via `gain_state`/`operator_init`.
4) **Stronger WS reconnect/connection state** (this commit) — shows the retry count on
   disconnect ("Reconnecting (N)"), and after 5+ attempts "No response from server — check that
   it is running". Gentle backoff (+1.5s per try, capped at 6s).

**Verification**: `py_compile` + `pytest` at each step (**98 passed** at the end, +8 tests from
the gain and idle pure functions) + browser file:// checks of the slider, wording, and a clean
console. stop.sh checked with `bash -n` and the "no server" path (the actual kill was not run, to
protect the user's running server).

### 3.15 Server survives with no audio device + recovery from the dashboard (2026-07-27, Agent B)

**How it surfaced**: the user asked to "verify the OBS browser source works properly" — found
during that verification. `AUDIO_INPUT_DEVICE=Vocaster Two USB` in `.env` was not plugged in, so
`AudioCapture.__aenter__` raised `ValueError: No input device matching …`. Because `lifespan`
never checked the result of `create_task(pipeline(...))`, **the exception vanished without a log**
and only the pipeline died quietly.

**Why the symptom is dangerous**: the server returns `200 OK`, `/health` says `status: ok` (with
`backend: null`), and the operator screen looks normal — **subtitles simply never appear.** It
happens whenever the USB is not plugged in or a cable comes loose right before a service, with no
on-screen clue at all. The same **unobservability** problem as §3.10 (level meter) and §3.11 (too_quiet).

**User's suggestion (adopted and implemented)**: "couldn't the dashboard scan for devices, so
that plugging one in mid-service and hitting 'refresh list' recovers?" — the right direction. But
at the time `state.capture is None` made `_switch_device` **return without even a response**, so
picking a device did nothing. Keeping the capture object alive was therefore implemented first as
a precondition.

**Implementation**
| File | Change |
|---|---|
| `audio_input.py` | `__aenter__` no longer raises. Named device fails → **fall back to the default device** → if that also fails, record `error` only and keep the object. `error` clears automatically when `_open_stream` succeeds (recovery reflected). New `error` property |
| `ws_server.py` | `task.add_done_callback(_log_pipeline_failure)` — pipeline exceptions are **always logged**. `device_error` is carried in `operator_init`·`device_list`·`device_state` |
| `operator/index.html` | Red `device-warn` banner (stronger color than the level warning — a failed startup is more urgent). Clears automatically once the device switch succeeds |

**Design call**: exceptions from `set_device` are **propagated as before** (the existing
`device_error` path must tell the operator about the failure). The fallback applies only at
startup (`__aenter__`) — silently substituting a different device than the one an operator
explicitly picked would be more confusing.

**Verification** (measured)
- TDD: wrote `tests/test_audio_fallback.py` (8) first → all RED (problem reproduced) → implement → GREEN
- Real startup with a nonexistent device: `/health` shows `backend: gemini` (previously `null`) —
  **the pipeline survives**. The log prints `⚠ the specified input device could not be opened …
  falling back to the default input device`
- Browser check: banner appears (including the failed device name), device list shows 6 entries,
  selecting BlackHole gives `switched input device → [1]` and the **banner clears automatically**
- **106 passed** overall

**Side check — OBS browser source (the user's original question)**: verified end to end with a
real OBS 32.2.0. The existing "worship" scene's browser source (URL `http://localhost:8000/`,
1920x1080, transparent-background CSS) was configured correctly (properties were only viewed and
cancelled — the user's settings were not changed). Korean TTS was routed through the BlackHole
loopback, passing the whole STT → translation → display path, and **the subtitle rendered in the
OBS preview** ("God loves us. Today, we will share that love together."). Also confirmed the
browser source **reconnects automatically** when the server restarts (the §3.14 reconnect logic
working for real).
⚠️ **Caution**: do **not** tick the browser source's "Local file" box — the Origin becomes `null`
and the WebSocket is blocked (measured: 403). With a URL the Origin is same-origin and passes.

### 3.16 Code quality phase 2: ws_server.py module split complete (2026-07-27, Agent C, branch)

Done on branch `refactor/ws-server-split` at the user's request (a full split). Pure refactor
(zero functional change). **A single 1020+ line file → 7 modules** by concern; ws_server shrank
to 460 lines.

Result (one-directional dependencies, no cycles):
```
constants.py(71)      configuration constants
hub.py(68)            WebSocket broadcast hub
validation.py(73)     pure input-validation functions
app_state.py(158)     AppState·LangWorker·global state
orchestration.py(281) backend switching·pipeline·heartbeats
commands.py(163)      operator command handling
ws_server.py(460)     FastAPI app·lifespan·HTTP routes·ws_endpoint (entrypoint)
```

Method and safeguards:
- Step-by-step commits (constants→hub→validation→app_state→orchestration→commands), with
  **106 passed at every step**.
- ws_server re-exports (+`__all__`) so existing `from ws_server import …` still works → most
  tests needed no change.
- **Only white-box tests (monkeypatch)** were retargeted: connection cap→hub, idle→orchestration,
  cooldown & script cap→commands (re-exports bind values, so monkeypatching them has no effect).
- Adopted ruff and cleaned up 18 imports that became unused after the moves (re-exports protected
  by `__all__`).
- Verified **no import cycles** by actually loading the modules; py_compile OK; final **106 passed**.

★ Note for other agents: server symbols now live in their own modules. `from ws_server import X`
still works through re-exports, but **monkeypatching and direct references must target the real
module** (hub / app_state / orchestration / commands, etc.).

### 3.17 Token input UX (2026-07-27, Agent C)
The operator token was only passed via the URL `?token=`, so a long address was needed every time
and any address without the token failed to authenticate. Improvements:
- **URL > sessionStorage precedence**: if the URL has a token, use it and save it to
  sessionStorage; otherwise use the stored value. → After the first visit through the URL
  `start.sh` opens, it is stored, so plain `/operator` (no token) and later revisits work too.
- **Prompt on auth_error**: if the token is missing or wrong, ask for it once and store it (keep
  operating without editing the URL or reconnecting). Entering a new one means it asks again on
  the next failure (with repeat suppression when spammed).
- Storage failures (private browsing, etc.) are handled harmlessly with `try/catch` (the URL token
  keeps working).
- i18n `tokenPrompt` (KO/EN). Verification: URL precedence, reuse of the stored value, and storing
  all checked in the browser, no console errors.
- File: `web/operator/index.html`. (Covers the sessionStorage part of H-2; HTTPS/WSS stays
  deferred since this is LAN-only.)

### Template (copy this)
```
- [START 2026-07-08 14:30 / Agent B] H-3 operator command rate limit
  Plan: add per-command cooldown (2s) at the entry of _handle_command in ws_server.py
  Next step: confirm threshold with user → implement → spam repro test → update README
```

### Interrupted / handed over
> Record confirmed interruptions here (Rules C & E). The agent taking over appends here too.

```
(none)
```

### 3.18 Operator dashboard fits 1920x1080 on one screen (2026-07-27, Agent C)
Eight operator cards stacked vertically exceeded 1080 and needed scrolling. Reworked into two
columns to use the 1920 width.
- **2-column grid**: `.full` removed from most cards (only the status bar and output controls stay
  full width) → audio | mobile, languages | script, transcript | translation side by side.
  `align-items:start` aligns cards of differing heights.
- **Tighter spacing**: body padding 24→12/18, grid gap 16→10, card padding 16→11, smaller h1 and
  label margins, slightly reduced `.source`/`.target-line` max-height and font, script textarea
  rows 4→2.
- **Verification (measured at 1920x1080)**: last card bottom at 644px when empty, and `overflow 0`
  (one screen) even in the **worst case** (Korean transcript full + 3 languages full). Layout and
  readability checked on screenshots.
- Files: `web/operator/index.html` (operator screen only). The output subtitles (`/`) and mobile
  (`/m`) are unchanged.
- **Final re-layout (2026-08-13, requested table structure)**: status bar (full) / **audio (left) ·
  mobile+script (right `.col`)** / translation languages (full) / output controls (full) /
  transcript · translation. Languages moved down to full width and the left column holds audio
  alone; the right `.col` stacks the sermon script under the mobile subtitle URL. `overflow 0`
  confirmed at 1920x1080.

### 3.19 OBS browser-source URL copy button in the output controls (2026-08-13, Agent C)
Feeding subtitles into an OBS "Browser" source was always possible (type the URL by hand), but
volunteers found typing the address accurately awkward. Button added per the user's choice
(option A: copy convenience).
- A **"📋 Copy OBS URL"** button in the output controls. Click → copies the output screen (`/`)
  URL (`http://localhost:PORT/`) to the clipboard (clipboard API, `execCommand` fallback) with a
  confirmation message.
- Fetches the LAN IP from `/lan-info` and also tells you "if OBS runs on another PC, use
  `http://<IP>:PORT/`".
- The message includes the recommended settings (width 1920 · height 1080, green-screen
  background + OBS chroma key). i18n KO/EN.
- Values come from `location` and the server's lan-info, and are rendered only via
  `textContent` (XSS-safe).
- Automating OBS over its WebSocket (option C) was rejected as environment-dependent and complex.
  File: `web/operator/index.html`.
- Verification: button and message rendering, sample message contents, clean console. The actual
  copy works on the real server (localhost).

### 3.20 Root `CLAUDE.md` — automatic entry point for agents (2026-11-05, Agent C)
The collaboration rules (this report) were in good shape, but **a new Agent had no way to find
them on its own.** Claude Code reads `CLAUDE.md` at the repo root automatically, so that file
is now the entry point.
- Contents: one-line project summary / ★the five read-the-report-first rules (log before touching
  code, recovery info, board, verification, file ownership) / run & stop (`./start.sh`, `./stop.sh`,
  including the orphan-server and browser-tab misconceptions) / test command / the 7-module layout /
  commit & push policy with the sensitive-file check command.
- Calls out the **module reference pitfall**: `ws_server` only re-exports, so patches and direct
  references must target the defining module (`import hub as hub_module`). This actually broke
  tests during the module split.
- Excludes anything already covered by the user's global `~/.claude/CLAUDE.md` (language, coding
  style, security) — **repo-specific information only**, 108 lines.
- Verified: all 16 referenced server modules and 13 docs/web paths exist; `response_modalities=["TEXT"]`
  and `SILENCE_RMS` checked against the real code; the sensitive-file command run (exit 1 = none);
  `git check-ignore` confirms the file is trackable. Two errors in the draft (`from server import hub`
  — actually `import hub`; the VAD constant's location) were caught by actually running the imports.

### 3.21 Cleanup of 56 ruff findings (2026-11-26, Agent C)
The project has no ruff config, so **ruff 0.16 default rules** (broad: S, DTZ, UP, RUF...) apply. 56 findings under them.
- **47 auto-fixed** (`ruff check --fix`): unused `noqa` (RUF100), import order, quoted annotations, `collections.abc`, `__all__` order.
- **11 manual**: `__aenter__ -> Self` · 5 swallowed exceptions (config & 2 in ws_server → `log.debug`; local_backend → `contextlib.suppress`; orchestration runs every 0.2s so `noqa: S112` with reason to avoid log flooding) · `%` format → f-string · merged nested if · 3× `datetime.now()` kept as local time on purpose (`noqa: DTZ005` + reason; adding tz would change the jsonl format).
- Verified: `ruff check server/` → All checks passed, `pytest` 106 passed, `py_compile` OK. No behavior change (besides added debug logs).
- ⚠️ Next agent: no config file was added, so default rules may shift with ruff upgrades.

### 3.22 Offline translation hallucination guard (2026-11-26, Agent C)
Idea #1 from the GoGospelNow analysis. Small models (TranslateGemma) sometimes echo the prompt, loop on a phrase, or return the source untranslated; such output could reach the display (no prior check).
- New `server/translation_guard.py` — pure `check_translation(source, output, target)`. Reasons: `empty`, `prompt_echo`, `repetition` (same word ×5 / phrase ×4 in a row), `too_long` (>8× input, 40-char floor), `untranslated` (identical to source or >50% Hangul; skipped when target is ko).
- `local_backend.translate()` — on rejection **retries once at temperature 0.2→0.6**, and if it still fails returns an empty string (**discard**: blank beats a wrong caption). Reason and a snippet go to `log.warning`. The online (Gemini) backend is speech→translation in one model, so there is no text step to guard — an asymmetry by nature.
- Design: Hangul gloss ("Lord (주님)") is allowed; short inputs ("아멘") protected by the length floor; legit repeats like "Hallelujah ×3" pass (<5 in a row).
- Verified: TDD (tests first → saw them fail → implement). `tests/test_translation_guard.py` 18 tests (15 judgement + 3 translate integration). Real Ollama `translategemma:12b`, 10 en/ja sentences → **0 false positives, 0 warnings**. Full suite **124 passed**, ruff clean.
- Limits: thresholds (8×, 50%, ×5) are conservative guesses. If `번역 출력 거부` logs are frequent or valid sentences get rejected, tune the module constants.

### 3.23 Translation model comparison and gemma4:26b adoption (2026-11-27, Agent C)
Follow-up to the GoGospelNow analysis. Seven models installed in Ollama (translategemma:12b · gemma4 e4b/12b/26b · qwen3.5:9b · qwen3.6:35b-a3b · qwen3.8:27b-mlx) were compared on 17 sermon sentences (names, theology terms, verse refs, spoken style) for en·ja. No reference translations — a **small-sample, subjective** judgment by the agent.
- **Speed**: all 0.2–0.6 s per sentence, 0 guard rejections → latency does not discriminate; quality decides.
- **Quality ranking**: ① gemma4:26b (natural en/ja, consistent polite register) ② qwen3.6:35b-a3b (name errors, adds "キリスト") ③ translategemma:12b (added content not in source for the justification sentence) = gemma4:e4b (mistranslated "rise together" as waking up) ⑤ gemma4:12b (denied→"はねのけた") ⑥ qwen3.5:9b (成化 typo, invented 聖霊) ⑦ qwen3.8:27b-mlx (である-style mixing, "裏切った").
- **Proper nouns**: no model rendered "므비보셋" correctly in Japanese → solve with the **glossary**, not by swapping models.
- **Applied**: ① `"think": False` in the `translate()` payload — gemma4/qwen3 default to thinking, costing **8.3–18 s per sentence** (measured) vs 0.24 s when off; translategemma accepts the flag too (measured). 1 test added. ② `MT_MODEL=gemma4:26b` in this machine's `.env` (gitignored). ③ Listed as an option in `.env.example` and setup-guide.
- **Code default stays `translategemma:4b`**: setup-guide tells users to pull 4b, so fresh installs match. (This machine simply lacks 4b; my earlier remark that the default was "broken" was wrong — corrected.) gemma4:26b needs ~17 GB, not advised on low-RAM PCs.
- **Verified**: `MT_MODEL=gemma4:26b` loads via the real `ws_server` import path, 3 en/ja sentences at **0.23–0.25 s**, full suite **125 passed**, ruff clean.
- **Unverified (follow-up)**: latency/memory with Qwen3-ASR loaded and 3 languages translating at once; quality for languages beyond en·ja (es, zh...). A rehearsal before service is recommended.

---

### 3.24 Comprehensive work report written (2026-11-27, Agent B)

User request: "Pull all the work so far into a report. Document how features are implemented and
how to use them in enough detail that **the documentation alone explains the project**." The
filename was specified (`docs/work-report_20261127.md`).

**Problem**: the information already existed but was **spread across three documents** — handover
(design intent), setup-guide (operations), collaboration report 3.1–3.23 (history). A newcomer had
to cross-read all three to form a whole picture. So this is a **synthesis, not a duplicate**;
the existing documents stay as they are.

**Structure** (9 chapters + appendix; 786 lines KO / 810 EN)
1 What was built (background, four goals, philosophy) · 2 Overall structure (data flow, three
structural decisions) · 3 **How each feature is implemented** (12 sections: audio, online,
offline, switching, subtitle engine, accuracy, multilingual, WS protocol, screens, security,
observability, operational automation) · 4 **How to use it** (install → pre-service checklist →
troubleshooting → cost) · 5 Configuration reference · 6 Tests · 7 Timeline and turning points ·
8 Limits and remaining work · 9 Code map · Appendix: what people get wrong.

**Writing stance**: favour **why** over what. Examples: why the level meter uses peak rather than
average, why script correction caps edit distance at 1, why the device fallback applies only at
startup, why the online backend has no hallucination guard (asymmetric but deliberate). The
project's hidden second axis — **removing "looks fine but doesn't work"** (observability) — is
carried consistently through §1, §3.11 and §7.

**Verification** (not claims alone)
- **125 passed** confirmed by running the suite (matches the figure in the document)
- Code map line counts for **all 20 files checked against actual `wc -l`** — all match
- All 7 relative links confirmed to exist
- Cross-checked against code: `response_modalities=["TEXT"]` · `SILENCE_RMS=0.015` ·
  `"think": False` · `MIN/MAX_GAIN=1.0/8.0` · cooldowns 2/10s · limits (100k chars, 100
  connections, 512KB, 512 chars) · guard thresholds (word run 5 = `{4,}`, phrase loop 4 =
  `{3,}`, 8x, 40 chars, 50% Hangul) — all match. The check surfaced `HARD_MAX_CHARS=2000`,
  missing from the draft, which was added to the table.
- Added a "start here" link at the top of both READMEs so the document does not become an orphan

**Scope**: two new documents plus two README lines. **No code changes.**

## 4. Work Board

Status: 🔴 Not started · 🟡 In progress · 🟢 Done · ⚪ Deferred (intentional)

### 4.1 Security (analysis-report §6)
| ID | Item | Status | Owner | Notes |
|---|---|---|---|---|
| C-1 | WS Origin validation | 🟢 Done | Agent B | 2026-07-08, verified by repro test |
| C-2 | Token auto-gen / enforced auth | 🟢 Done | Agent B | Auto-generation approach |
| H-1 | Constant-time compare + failure limit | 🟢 Done | Agent B | Close after 5 failures |
| H-2 | Token in URL → HTTPS/WSS · sessionStorage | 🔴 Not started | — | Pair with UX 7.1 |
| H-3 | Rate limit on operator commands | 🟢 Done | Agent B | 2026-07-08 · 2s (backend 10s), mutation-verified |
| H-4 | WS message size / connection caps | 🟢 Done | Agent B | 2026-07-08 · script 100k chars · 100 conns · 512KB msg |
| M-1 | Send internal info in `init` only after auth | 🟢 Done | Agent B | 2026-07-08 · split public init / operator_init |
| M-2 | Whitelist-validate `set_style` | 🟢 Done | Agent B | 2026-07-08 · keys/types/ranges/color format, mutation-verified |
| M-3 | `/qr.svg` length limit | 🟢 Done | Agent B | 2026-07-08 · 512-char cap (400 over) |
| M-5 | Dependency lockfile + pip-audit | 🟢 Done | Agent B | 2026-07-08 · **found & fixed 3 real CVEs** (pyasn1) |
| L-1 | Security headers middleware | 🟢 Done | Agent B | X-Frame-Options·nosniff·Referrer-Policy |
| L-2–3 | Endpoint exposure · script length | ⚪ Deferred | — | Script length covered by H-4; /health acceptable on LAN |

### 4.2 Usability (analysis-report §7)
| Priority | Item | Status | Owner |
|---|---|---|---|
| High | Token input UX (sessionStorage) | 🟢 Done | Agent C (2026-07-27) · URL > stored value precedence, prompt on auth_error |
| High | Auto-stop broadcast on idle (`IDLE_STOP_MIN`) | 🟢 Done | Agent C (2026-07-27) · off by default, re-judged under reconfig_lock |
| High | Input gain slider (software amplification 1–8×) | 🟢 Done | Agent C (2026-07-27) · completes the too_quiet story |
| Low | stop.sh shutdown script (orphaned processes) | 🟢 Done | Agent C (2026-07-27) |
| High | Persist mobile language choice (localStorage) | 🟢 Done | Agent B (2026-07-08) |
| Medium | First-run onboarding (3-step mini guide) | 🔴 Not started | — |
| Medium | Stronger WS connection-state badge | 🟢 Done | Agent C (2026-07-27) · retry count, server-down hint, backoff |
| Medium | Mobile accessibility (font size / contrast) | 🟢 Done | Agent B (2026-07-08) |
| Low | Presets / show original text toggle | 🔴 Not started | — |
| High | Server survives a missing audio device + dashboard recovery | 🟢 Done | Agent B (2026-07-27) · fallback + banner, user's suggestion adopted |
| High | Transcript/translation panes growing forever → scroll fitted to the window | 🟢 Done | Agent C (2026-07-26) |
| High | Meter warning for input volume below the STT threshold | 🟢 Done | Agent C (2026-07-26) |
| Medium | Prevent repeated port conflicts (start.sh pre-check, ask before killing) | 🟢 Done | Agent C (2026-07-26) |
| Low | Token message distinguishes reuse from new | 🟢 Done | Agent C (2026-07-26) |

### 4.3 Quality & tech debt (analysis-report §8)
| Item | Status | Notes |
|---|---|---|
| **WS/auth integration tests** | 🟢 Done | Agent B, 2026-07-08 · `tests/test_ws_security.py` (11). **Mutation-tested** for effectiveness |
| Split `ws_server.py` (1020+ lines → 7 modules) | 🟢 Done | Agent C (2026-07-27) · constants/hub/validation/app_state/orchestration/commands, ws_server 460 lines, 106 passed |
| `print` → `logging` | 🟢 Done | Agent C (2026-07-26) · logging_setup + 34 conversions, LOG_LEVEL env, 92 passed |
| Defensive handling of preview SDK fields | 🔴 Not started | Session-resumption regression risk |

### 4.4 Feature improvements (handover §9)
| Item | Status | Notes |
|---|---|---|
| VAD sentence re-assembly (accuracy↑) | 🟢 Done | Agent B · 2026-07-08, STT_MAX_JOIN_SEGMENTS=2 (0 disables) |
| i18n locale file split | 🔴 Not started | When 3+ UI languages |
| Logs → SQLite + review UI | 🔴 Not started | Currently JSONL |
| STT acceleration (draft model) | 🔴 Not started | |
| **Split transcription and translation + free engine mixing** | 💡 Idea | See 4.5 below (discussed 2026-08-13, review only for now) |

### 4.5 💡 Idea: split transcription and translation + free engine mixing (discussed 2026-08-13)

> **Status: idea stage (not started).** This was only discussed with the user; measurement and a
> PoC are required before starting.

**Background — Gemini 3.5 Transcribe appeared (preview, 2026-08-26)**
- A **transcription-only** speech-to-text model (no translation). WER 4.0% streaming / 2.6%
  non-streaming, 85+ languages, about $0.005/min. Comes as a pair:
  `gemini-3.5-transcribe` (recordings, Interactions API) and
  `gemini-3.5-transcribe-live` (real time, Live API).
- Built on the same Gemini 3 Pro base as the current online backend
  `gemini-3.5-live-translate`, but a **separate model**. live-translate is a **single
  audio-to-audio** model (not a transcribe→translate cascade), while Transcribe is a
  transcription-only model with **added capabilities** (not just the transcription half carved out).
- Transcribe features that bear **directly on this project's past workarounds**:
  1. **Custom vocabulary** — the problem behind troubleshooting 6-2 ("hallucination when Bible
     terms are injected into STT context"), which we abandoned in favour of post-correction, may
     now be supported at the model level
  2. **Filler removal / self-correction cleanup** — directly related to 6-3 ("filler hallucination")
  3. Multi-speaker, word timestamps, function calling

**The idea — generalize the backend into two axes, `Transcriber` and `Translator`**
- The offline backend is **already split this way**: `KoreanSTT` (transcription) → "sentence"
  event → `LocalSession` → `translate()`. One transcription → N translations. The online
  `GeminiBackend`, by contrast, ties speech→translation into **one model** and cannot be split.
- Breaking this into `Transcriber`/`Translator` protocols assembled by
  `CompositeBackend(transcriber, translator)` would allow **free mixing**:
  - Transcription: Qwen3-ASR (offline) / Gemini 3.5 Transcribe (online)
  - Translation: TranslateGemma (offline) / Gemini text (online) / **an external LLM such as Claude** (online)
  - Hybrids that choose online/offline **independently** for each stage (up to 4 combinations)

**Expected benefits**
1. **Removes the handover §9 limitation**: "online, Gemini produces the translation itself, so
   script correction only fixes the displayed Korean, not the translation" → transcribe first,
   then **translate the corrected text**, so the translation is correct too (applying the
   structure offline already uses to the online path).
2. **Multi-language cost efficiency**: one transcription + N translations may beat the current
   "one live-translate session per language" (≈$0.037/min × languages) — needs measurement.
3. Better transcription (filler removal, custom vocabulary) and better translation (freedom to
   pick an LLM strong on theological terms and context).

**Risks / things to examine (mandatory before starting)**
- **Latency**: a two-stage pipeline (transcribe→translate) plus an LLM round trip may hurt
  real-time performance, possibly losing to live-translate's single model → **must be measured in a PoC**.
- **The price of hybrids**: if either stage is online, **the offline mode's biggest strength —
  working without internet — disappears.** If no-internet resilience is the goal, both stages
  must be offline.
- **Cost**: a translation LLM bills tokens per language × per sentence.
- **Preview dependency**: Transcribe is in preview → SDK fields and stability may shift (by this
  project's convention, measurement is mandatory).
- Scope: generalizing the backend interface + operator UI (pick transcriber and translator
  separately) + configuration and docs.

**Recommended order if pursued**: (1) a small PoC measuring Gemini Transcribe's transcription
quality and latency → (2) measure per-sentence latency with one candidate translator → (3) if the
numbers hold up, design the interface generalization.

---

## 5. File ownership (conflict avoidance)

Recently modified files and **cautions**. Leave a note in section 6 before touching these.

| File | Last modified by | Caution |
|---|---|---|
| `server/ws_server.py` | Agent B (security) | **Highest conflict risk** (689 lines, most features pass through). Overlaps with the module-split task |
| `server/config.py` | Agent B (token auto-gen) | `Settings` is a frozen dataclass — adding a field means updating `load()` too |
| `start.sh` | Agent B (tokenized URL) | Reads `data/runtime/operator_url.txt` |
| `.env.example` / `README.md` | Agent B | When behavior changes, **update docs too** (avoid doc/code drift) |
| `docs/analysis-report*.md` | Agent A | Agent B does not modify these (respecting ownership) |
| `web/operator/index.html` | (earlier) Agent B | Uses an i18n dictionary + `tmsg` pattern — new strings need both ko/en entries |

---

## 6. Handover notes / for the next agent

### Good next tasks (recommended order)
1. ~~WS/auth integration tests~~ → **Done** (2026-07-08). Reuse the `client` fixture
   (mocked `pipeline`) in `tests/test_ws_security.py` for new tests.
2. ~~H-3 / H-4~~ → **Done** (2026-07-08). All caps tunable via env.
3. **Token UX (H-2 + 7.1)** — store the token in `sessionStorage` with a one-time input UI.
   Not urgent right now because `start.sh` already opens the tokenized URL.
4. **M-2 whitelist-validate `set_style`** — fairly independent, low conflict risk, easy to test.

### Project conventions to follow
- **Measure, don't guess**: verify model specs / SDK fields with a small script (past issues
  like `en-US` → `1007` and the streaming-STT collapse were all caught by measurement).
- **Preserve online/offline symmetry**: put new features behind `TranslationBackend` when possible.
- **Update docs in the same change**: if behavior changes, fix README / setup-guide wording.
- **Tests must pass**: `GEMINI_API_KEY=test python -m pytest tests/ -q` (currently 106).
  Lint with `ruff check server/`.
- **Check the port on restart**: if an old process holds 8000, **the old build answers** and it
  looks like your change didn't apply. `./start.sh` now **pre-checks and asks whether to stop it**,
  and `./stop.sh` cleans up orphaned processes (manual: `lsof -ti:8000 -sTCP:LISTEN | xargs kill`).
- **References after the module split**: `from ws_server import X` still works through
  re-exports, but **monkeypatching and direct references must target the real module**
  (hub / app_state / orchestration / commands / validation / constants) — re-exports bind values,
  so patching them has no effect.

### Open questions (need user decision)
- Any plan to **expose this server publicly** (ngrok etc.)? → As of 2026-08-13 the project is
  confirmed **LAN-only** and H-2 (HTTPS/WSS) is deferred. If public exposure is planned, H-2
  becomes mandatory.
- Should **splitting transcription and translation + free engine mixing** (idea 4.5) be validated
  with a PoC? (latency and cost need measurement)

### Resolved questions (for the record)
- ~~Add auto-stop on idle?~~ → **Added** (`IDLE_STOP_MIN`, off by default, 2026-07-27).
- ~~Do the `ws_server.py` module split now?~~ → **Done** (7 modules, on a branch then merged, 2026-07-27).

---

## 7. Change log (this document)

| Date | By | Change |
|---|---|---|
| 2026-11-05 | Claude (Agent C) | **Root `CLAUDE.md` added** (§3.20) — an entry point so a new Agent picks up the collaboration rules automatically. Covers the 5 rules, run/stop, tests, module layout, commit policy (sensitive-file check) and the module-reference pitfall. Two draft errors fixed by actually running the imports |
| 2026-08-13 | Claude (Agent C) | **Documentation sweep + wrote up the transcription/translation split idea** (4.5) — handover (module split, env var reference, future work rewritten) · setup-guide (stop.sh, volume warning/gain, OBS URL copy) · analysis-report (diagnosis-snapshot banner) · collaboration report §2 / participants / handover notes brought current |
| 2026-08-13 | Claude (Agent C) | **OBS URL copy button in the output controls** (§3.19) · **dashboard re-layout** (§3.18 follow-up: audio alone, mobile+script stacked, languages full width) |
| 2026-07-27 | Claude (Agent C) | **Operator dashboard fits 1920x1080** (§3.18) — 2-column grid (`.full` removed) + tighter spacing. Zero overflow even in the worst case, single screen |
| 2026-07-27 | Claude (Agent C) | **Token input UX done** (§3.17) — URL > sessionStorage precedence and storing, prompt on auth_error. Works on revisits and on URLs without a token |
| 2026-07-27 | Claude (Agent C) | **Code quality phase 2: ws_server module split done** (§3.16) — 1020+ lines → 7 modules (constants/hub/validation/app_state/orchestration/commands), ws_server 460 lines. Branch then merge, 106 passed at each step, ruff adopted |
| 2026-07-27 | Claude (Agent C) | **Four follow-ups** (§3.14) — stop.sh (kill orphaned server) · idle auto-stop (IDLE_STOP_MIN) · input gain slider (1–8×) · stronger WS reconnect/connection state. Independent commits, 98 passed |
| 2026-07-26 | Claude (Agent C) | **Code quality phase 1** (§3.13) — print→logging (logging_setup, 34 conversions, LOG_LEVEL env). Token banner and CLI output stay as print. 92 passed. Phase 2 (module split) pending |
| 2026-07-26 | Claude (Agent C) | **Added 4 entries to the troubleshooting log** (KO/EN) — 4-3 orphaned-server port conflict, 4-4 token-reuse confusion, 5-4 transcript pane growing forever, 6-7 offline volume too low (blind spot between meter and STT threshold) |
| 2026-07-26 | Claude (Agent C) | **Extra diagnosis** (§3.12) — measured and established that a ghost (orphaned, PPID=1) server holding 8000 was the root cause of the repeated conflicts. Closing a tab ≠ stopping the server; the current server started at 11:10 via `ws_server.py` run directly, etc. (docs only) |
| 2026-07-26 | Claude (Agent C) | **Port-conflict prevention & token message done** (§3.12) — start.sh pre-check (ask before killing), token notice distinguishes reuse from new. 3 token-reuse tests (92 passed). Measurement confirmed the reuse logic was already correct and the message was the source of the confusion |
| 2026-07-26 | Claude (Agent C) | **Two operator-screen usability items done** (§3.11) — transcript/translation panes now scroll instead of growing; offline `too_quiet` warning for low input volume (cause = below the STT threshold, confirmed by raising volume to 100%). 4 tests added (89 passed) |
| 2026-07-08 | Claude (Agent B) | Created. Recorded security phase 1, work board, file ownership, handover notes |
| 2026-07-08 | Claude (Agent B) | **Added interruption protocol (0.1) + Live Work Log (§8)** — closes the gap where usage limits/crashes leave no record |
| 2026-07-08 | Claude (Agent B) | **Real fix (§3.8)**: auto token regenerated on every restart → persisted & reused, plus auth banner |
| 2026-07-08 | Claude (Agent B) | **Requested features (§3.9)**: system-audio device tagging, transcript saving on by default |
| 2026-07-08 | Claude (Agent B) | **Regression fix (§3.7)**: cached HTML hid device select & backend toggle → no-store, 5 tests (72 total) |
| 2026-07-08 | Claude (Agent B) | **M-5 · mobile accessibility · VAD re-assembly done** (§3.6) — 3 pyasn1 CVEs fixed, lockfile, a11y UI, sentence joining + 7 tests (67 total) |
| 2026-07-08 | Claude (Agent B) | **M-1·M-3·L-1 done** (§3.5) — init split, QR cap, security headers, 11 tests (60 total) |
| 2026-07-08 | Claude (Agent B) | **M-2 & mobile language persistence done** (§3.4) — style whitelist + localStorage, 10 tests (49 total) |
| 2026-07-08 | Claude (Agent B) | **H-3 & H-4 done** (§3.3) — cooldown + script/connection/message caps + 8 tests (mutation-verified), 39 passing |
| 2026-07-08 | Claude (Agent B) | **Commit policy changed**: agents now commit/push directly (secret check required before push) |
| 2026-07-08 | Claude (Agent B) | **Incident §3.2**: token file was committed to the public repo → untracked, gitignore fixed, token file moved outside the repo |
| 2026-07-08 | Claude (Agent B) | **Added 11 WS/auth integration tests** (§3.1) — mutation-tested. 31 total passing. Updated §2, board 4.3, handover notes |

---

## 8. Live Work Log ★interruption-safe

> **Rule A**: when you start, write 3 lines here (start / plan / next step) **before touching code**.
> **Rule B**: update the `Next step:` line as steps complete — the last update marks where it stopped.
> When done, delete the entry, set the board item to `🟢 Done`, and summarize in section 3.

### Currently in progress
```
(no active work — translation model applied. See §3.23)
```

### Template (copy this)
```
- [START 2026-07-08 14:30 / Agent B] H-3 rate limit for operator commands
  Plan: add a per-command cooldown (2s) check at the top of _handle_command in ws_server.py
  Next step: confirm the cooldown value with the user → implement → repro test (rapid clicks) → update README
```

### Interrupted / Handed over
> Record confirmed interruptions here (Rules C·E). The agent picking it up appends here too.

```
(none)
```

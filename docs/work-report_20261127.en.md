# Comprehensive Work Report — Sermon Live Multilingual Subtitle System (translateViewer)

> Korean: [work-report_20261127.md](work-report_20261127.md)
> Written 2026-11-27 · baseline commit `67e7bbf` · 125 tests passing
>
> **Purpose**: to let a reader understand what this system does, how it was built, and how to
> operate it **without opening the code**. It consolidates what was spread across
> [handover.en.md](handover.en.md) (design intent), [setup-guide.en.md](setup-guide.en.md)
> (operations manual) and [collaboration-report.en.md](collaboration-report.en.md)
> (work history 3.1–3.23).
>
> Roles: this report is the **synthesis**, the collaboration report is the **single source of
> truth for detailed history**, and the setup guide is the **step-by-step manual**. Where they
> disagree, the collaboration report wins.

---

## Contents

1. [What was built](#1-what-was-built)
2. [Overall structure](#2-overall-structure)
3. [How each feature is implemented](#3-how-each-feature-is-implemented)
4. [How to use it](#4-how-to-use-it)
5. [Configuration reference](#5-configuration-reference-env)
6. [Tests](#6-tests)
7. [Development timeline and turning points](#7-development-timeline-and-turning-points)
8. [Known limits and remaining work](#8-known-limits-and-remaining-work)
9. [Code map](#9-code-map)

---

## 1. What was built

**A system that turns a Korean sermon into live subtitles in several languages at once, pushed
to a projector, OBS, and the congregation's phones.**

### Background

As the church gained more international members, sermons needed live subtitling. Hiring an
interpreter per language is not practical, and general translation apps frequently get the
proper nouns (biblical names and places) and theological terms wrong.

### Four goals

| Goal | Why it matters | How it was met |
|---|---|---|
| **Low latency** | Subtitles are useless if they lag the preacher | A few seconds. Online streams via Gemini Live; offline works per utterance |
| **Accuracy** | In a sermon one word can change the theology | Script-based transcription correction + glossary + translation hallucination guard |
| **Easy operation** | A non-developer volunteer runs it | One browser dashboard. No terminal needed |
| **Cost / offline resilience** | Worship continues even when the internet does not | Online/offline dual track, switchable with one click |

### Core philosophy

> **"Do not place all trust in a single live AI translation."**

AI translation gets things wrong. So: ① the sermon script is loaded ahead of time to correct
proper nouns, ② a glossary pins known fixes, ③ bad translations are filtered before broadcast,
and ④ losing the internet falls back to offline. Each layer works independently, so one failing
does not bring the system down.

### A second axis — removing "looks fine but doesn't work"

The nastiest problems during development were **not bugs but unobservability**. Several times
the server returned 200 OK and every screen looked right, yet no subtitles appeared — and each
time it took far too long to find out why. Hence:

- **Input level meter** — picking a device does not tell you sound is actually arriving
- **"Too quiet" warning** — the dead zone where the meter is green but transcription never fires
- **Device error banner** — a red notice plus how to recover
- **Forced pipeline exception logging** — no more silent death

This is now a design principle here: **when adding a feature, also design how the operator
learns that it failed.**

---

## 2. Overall structure

### Data flow

```
[Mixer / microphone / computer audio]
          │
          ▼
  Audio capture (16kHz mono 16-bit PCM, 100ms chunks)
  · software gain (1–8x)   · level metering (peak RMS)
          │
          ▼
     fan-out (duplicate audio — one stream per language)
          │
    ┌─────┴──────────────────────────┐
    ▼                                 ▼
[Online: GeminiBackend]        [Offline: LocalBackend]
one Live session per language   one shared STT pass (Qwen3-ASR)
speech → translation, one model → N translations (Ollama)
                                 → hallucination guard
    └─────┬──────────────────────────┘
          ▼
  Subtitle stabilisation (RollingTranscript — accumulate, time-based
  line breaks, keep tail) + script correction · glossary
          │
          ▼
  WebSocket broadcast (FastAPI)
          │
    ┌─────┼─────────┬──────────┐
    ▼     ▼         ▼          ▼
   /   /operator   /m      /qr-view
 output  operator  mobile     QR
```

### Three structural decisions

**① Backend abstraction** — online and offline hide behind the `TranslationBackend` protocol.
The audio pipeline, subtitle engine and web UI do not know which one is active. That is what
makes **live switching** possible and lets a new engine be added without touching the rest.

**② Audio fan-out** — there is one input but each language session needs its own audio.
Captured chunks are copied into per-subscriber queues. A slow subscriber must not stall
everyone, so **a full queue simply skips that chunk**.

**③ Global state + broadcast sync** — every screen is a projection of server state
(`AppState`). Opening a screen fetches the whole current state, so restarting OBS or connecting
a new phone immediately shows the correct view.

---

## 3. How each feature is implemented

### 3.1 Audio input

**Capture** — `sounddevice` delivers 16kHz mono 16-bit PCM in 100ms (1600-sample) chunks,
matching the Gemini Live API spec.

**Thread boundary** — the PortAudio callback runs on **its own thread**, which must not touch
the asyncio queue directly, so it hands off via `loop.call_soon_threadsafe`. When the queue is
full the **oldest chunk is dropped**: audio is only useful when fresh, and dropping the newest
would leave a bigger hole in the subtitles.

**Software gain (1–8x)** — amplifies a weak input in software, clipped to `int16` range so it
cannot wrap around. At gain 1.0 the original buffer is returned without copying.

**Level metering** — the callback computes chunk RMS and accumulates a **peak**, pushed to the
operator every 0.2s. Peak rather than average because averaging buries short speech in the
surrounding silence and the bar barely moves. dBFS conversion floors at -60dB (hearing is
logarithmic; a raw linear RMS bar leaves normal speech pinned to the left edge).

**Missing-device fallback** — the server does not die when the device named in `.env` is
unplugged. Requested device fails → **fall back to the default** → if that fails too, record the
error but **keep the capture object alive**. The object must survive so the operator can plug the
device in and recover via "refresh list → select".

> **Design call**: the fallback applies **only at startup**. Silently substituting a different
> device when the operator explicitly picked one would be more confusing, so that case surfaces
> the error instead.

### 3.2 Online backend (Gemini Live Translate)

**Model** — `gemini-3.5-live-translate-preview` performs **speech → translation in a single
model**, which is simpler and more accurate than separate STT and MT stages.

**The 15-minute session limit → session resumption** (the most important online design)

An audio-only session is terminated at 15 minutes. Sermons run 30–45 minutes, so **left alone
the subtitles die mid-sermon**. The fix:

1. Enabling `session_resumption` makes the server emit **resumption handles** periodically
2. The latest handle is retained
3. Shortly before termination a `go_away` signal arrives
4. A **new session is opened with the stored handle**, continuing seamlessly

The caller invokes `run()` once; reconnection is handled internally.

**Text only** — `response_modalities=["TEXT"]` with input/output transcription. Not receiving
translated speech **saves output-token cost (roughly 6x input)** and reduces latency.
⚠️ This is a deliberate cost decision — do not switch on `AUDIO`.

**Short language codes only** — a region suffix in `target_language_code` (`en-US`) is
**rejected with `1007 invalid argument`**. Verified empirically: `en` `ja` `zh` `zh-CN` `es`
`vi` `fr` `ru` work; `en-US` fails.

**Authentication path** — organisation (Workspace) accounts are blocked from issuing API keys by
policy, and Vertex AI does not carry this preview model. → **a personal Google account with an
API key (prepaid billing)** is the only route.

### 3.3 Offline backend (Qwen3-ASR + Ollama)

Runs with no internet and no cost. Requires an Apple Silicon Mac.

**Why this stack** — Qwen3-ASR is CJK-focused (strong Korean) and native to Apple Silicon via
MLX. Translation is served locally through Ollama. Structurally **STT runs once and its output is
translated per language**, which scales better than the online path for multiple languages.

**VAD utterance transcription** (the most important offline design)

Qwen3-ASR's **streaming mode collapses in accuracy** (dropped audio, filler hallucinations),
while whole-file transcription is near perfect. So instead of streaming:

1. Classify speech vs silence from chunk RMS (`STT_SILENCE_RMS`, default 0.015 ≈ -36.5dBFS)
2. Buffer once speech starts
3. End the utterance after **0.9s of silence**
4. Force a split at **8 seconds** if speech never pauses
5. Run `transcribe()` over the **whole** segment → whole-file-grade accuracy

**Sentence re-assembly** — force-split fragments cut sentences in half and break translation
context, so fragments are joined up to the sentence end (**at most 2**, via
`STT_MAX_JOIN_SEGMENTS`). The Korean transcript displays immediately; only translation waits.

**Model warm-up** — the first sentence used to lag ~18 seconds from cold loading. Fixed with one
dummy translation at startup plus `keep_alive`.

**Dedicated thread pool** — running STT on the default pool (`to_thread`) produced
`RuntimeError: Event loop is closed` at shutdown. Fixed with a dedicated `ThreadPoolExecutor`
and explicit `aclose()`.

**Thinking mode off** — gemma4 and qwen3 default to thinking mode, costing **8–18 seconds per
sentence** (measured). Sending `"think": False` brings it to **0.24s**. Essential for live use.

**Translation hallucination guard** — small models sometimes echo the instructions, repeat a
phrase, or return the source unchanged, and that output could reach the screen.
`translation_guard.py` checks five things:

| Reason | Trigger |
|---|---|
| `empty` | Empty output |
| `prompt_echo` | Fragments of the prompt instructions appear |
| `repetition` | Same word 5x in a row / same phrase 4x |
| `too_long` | Over 8x the input length (40-character floor), or past the 2000-character hard cap |
| `untranslated` | Identical to the source, or over 50% Hangul (skipped when target is Korean) |

On rejection it **retries once with temperature raised 0.2 → 0.6**, and if that also fails it
**discards the output** (an empty line beats a nonsense subtitle). Bilingual output
("Lord (주님)") is allowed, short inputs ("Amen") are protected by the length floor, and normal
repetition ("Hallelujah x3") passes under the 5-in-a-row threshold.

> The online backend has no such guard: its single speech-to-translation model has **no
> intermediate text translation step**. The asymmetry is intentional.

### 3.4 Backend switching

Clicking the badge runs `switch_backend()`:

1. `aclose()` the current backend (sessions, models)
2. Construct the new one (offline loads models, ~10s)
3. **Keep the fan-out and audio capture** — audio never stops
4. Restart workers with the same language set
5. Reset screens and broadcast state

Switching carries a **10-second cooldown** (repeated clicks would overlap model loads).

### 3.5 Subtitle stabilisation and rendering

**The problem** — Gemini Live transcription arrives as small deltas, and in continuous speech the
`turn_complete` boundary rarely fires cleanly.

**The fix — time-based line breaks** — instead of sentence boundaries, use **the real time gap
between deltas**. A gap of 2 seconds or more starts a new line. Only the most recent 16 lines /
1200 characters are kept (tail), so the screen cannot grow without bound.

**Bottom-anchored rendering** — subtitles were originally clipped at both top and bottom because
rows were vertically centred. Switching to **absolute bottom anchoring with top-only clipping**
means the newest text is always visible and only old text scrolls away.

**Output region limits** — for a single language the text can be confined to a bottom or top band
with a line-count cap, which is what OBS compositing needs.

### 3.6 Accuracy — script and glossary

**What was abandoned** — the first attempt fed a list of biblical terms into the STT `context`.
The result was **the model reciting that list as a hallucination**. It was removed and everything
moved to post-processing.

**① Script-based correction** — pasting the sermon script extracts terms of 3+ syllables. A
transcribed word within **one syllable of edit distance** of a script term is corrected
("티브리어" → "히브리어"). Korean particles are stripped before comparison and re-attached after.
The distance is capped at 1 **to prevent over-correction** — turning a correct word into a
different script term would be worse than leaving it.

**② Glossary** — `data/glossary/glossary.txt` holds two rule types:

```
fix:  티브리어 => 히브리어      # hard substitution after transcription
term: 아브람 = Abram           # proper-noun hint for translation
```

`fix:` pins recurring misrecognitions; `term:` is passed to the translation model as a
system instruction.

> **Key insight**: if the transcription is right, the translation is usually right too. So the
> corrective effort is concentrated **at the transcription stage**, not translation.

**Online limitation** — online, Gemini produces the translation itself, so script correction only
fixes **the Korean shown on screen**, not Gemini's translation. Offline corrects before
translating, so both are fixed. (See §8 for the "split transcription and translation" idea that
targets this.)

### 3.7 Multiple languages (1–3)

Each language gets a worker (`LangWorker`), all fed the same audio through fan-out.

- **Online**: one Live session per language → **cost and compute scale with language count**
  (stated in the UI)
- **Offline**: STT once, shared; only translation multiplies → more efficient for several
  languages

The output screen splits into one row per language, each with its own text colour. The Korean
transcript is broadcast by **only the primary worker** to avoid duplicates.

### 3.8 WebSocket protocol

**Client → server (operator commands, token included)**

| Command | Purpose | Cooldown |
|---|---|---|
| `reset` | Clear the screen | — |
| `set_output{enabled}` | Hide/show output | — |
| `set_style{style}` | Font, background, padding, region, max lines | — |
| `set_languages{languages}` | Targets `[{code,color}]` | 2s |
| `set_broadcast{active}` | Start/stop the pipeline | 2s |
| `set_backend{backend}` | Online/offline switch | 10s |
| `set_device{device}` | Change audio device | 2s |
| `list_devices` | Refresh device list | — |
| `set_script{text}` | Apply sermon script | 2s |
| `set_gain{gain}` | Input gain 1–8x | — (slider) |

> Gain is exempt from cooldown because slider drags fire constantly and the command is harmless.

**Server → client**

| Message | Purpose |
|---|---|
| `init` | Public initial state (style, output, layout, language list) — no auth |
| `operator_init` | Operator-only state (devices, backend, script terms, gain, device error) — **after auth** |
| `source` | Korean transcription |
| `subtitle{lang,text}` | Translated subtitle |
| `level{dbfs,silent,too_quiet}` | Input level — **operators only**, every 0.2s |
| `layout` `style` `reset` `output_state` `broadcast_state` | Screen state |
| `backend_state` `backend_error` | Backend |
| `device_state` `device_list` `device_error` | Devices |
| `usage` | Elapsed time, estimated cost, idle time |
| `auto_stopped` | Idle auto-stop notice |
| `script_state` `script_truncated` `gain_state` | Script and gain |
| `auth_error` `command_throttled` | Auth failure, cooldown |

> **Levels go only to operators.** Five updates per second to dozens of phones would be pure
> waste, so `Hub` tracks the full set and the operator set separately.

**HTTP endpoints**

`/` output · `/operator` · `/m` mobile · `/qr-view` · `/qr.svg?text=` ·
`/lan-info` · `/health` · `/manifest.webmanifest`

### 3.9 The four screens

| Screen | URL | Notes |
|---|---|---|
| **Output** | `/` | Row per language, flat background (green-screen capable), fullscreen, PWA |
| **Operator** | `/operator` | Every control plus Korean/English i18n. Two-column layout to fit 1920×1080 |
| **Mobile** | `/m` | Member picks a language and sees only that one; choice persists in localStorage. Three font sizes, high-contrast toggle |
| **QR** | `/qr-view` | Large QR in a separate window so the dashboard stays usable |

**Operator layout** — cards stacked vertically overflowed 1080px. They were rearranged into two
columns with tighter spacing so that **even in the worst case (full Korean transcript plus three
full translations) there is no scrolling** (measured overflow 0).

### 3.10 Security

The server is open on the LAN (needed for phone subtitles), so nobody on that network should be
able to operate it. Hardened in response to an external analysis report.

| Item | Implementation |
|---|---|
| **WS Origin check (CSWSH)** | WebSockets bypass same-origin policy, so without this any external page could attach to the LAN server, issue commands, or eavesdrop on the transcript. Allowed when the Origin host matches the request host; non-browser clients (no Origin) allowed; everything else rejected |
| **Token auth** | If exposed externally without a token, one is **generated automatically**. Compared with `hmac.compare_digest` (constant time, defeats timing attacks) |
| **Token persistence** | Regenerating per restart invalidated every open tab → stored in a file and reused. Kept **outside the repository** (OS temp directory) |
| **Brute-force block** | Connection closed after 5 failed attempts |
| **Command cooldown** | Prevents session-restart storms and cost spikes from repeated clicks (2s; 10s for backend) |
| **Input validation** | Style is whitelisted (allowed keys, types, ranges, colour format); language codes validated |
| **Limits** | Script 100k chars · 100 connections · 512KB WS message · 512-char QR text |
| **Information exposure** | Pre-auth `init` carries no device names or backend info (split into `operator_init`) |
| **Security headers** | `X-Frame-Options` · `X-Content-Type-Options` · `Referrer-Policy: no-referrer` (stops token URLs leaking) |
| **No caching** | Screen HTML is `no-store` with validators stripped — caching made fixes look like they had not applied (this actually happened) |
| **Dependencies** | Pinned `requirements.lock` + `pip-audit` (found and fixed 3 real vulnerabilities) |

**How it was verified** — not by assertion. Real attacks were reproduced before and after the
fixes (an unauthenticated command executed from a spoofed cross-origin connection), and
**mutation testing** deliberately disabled the security code to confirm the tests actually fail.

> ⚠️ **Incident on record**: a token file was once committed to the public repository. Two causes:
> ① an **inline comment** in `.gitignore` (`data/runtime/   # comment`) made the rule inert
> (gitignore treats the trailing comment as part of the pattern), and ② the file was already
> tracked. After the fix the token file was moved **outside the repository**, making a repeat
> structurally impossible.

**Outstanding**: H-2 (HTTPS/WSS) is deferred on the assumption of LAN-only use. It becomes
**mandatory if the server is ever exposed externally** (ngrok and similar).

### 3.11 Observability — making failure visible

| Mechanism | What it reveals |
|---|---|
| **Input level meter** | Whether sound is actually arriving. Green = fine, yellow/red = too hot |
| **Silence warning** | After 4s of silence, advice **tailored to the device type** (computer audio → change the macOS output; mic → check power and cabling) |
| **"Too quiet" warning** | The dead zone between the meter floor (-60dB) and the STT threshold (-36.5dB) — a green bar with no transcription (offline only) |
| **Device error banner** | Red notice when the named device is missing, plus the "refresh → select" recovery |
| **Pipeline exception logging** | An unchecked `create_task` loses its exception silently → `add_done_callback` forces it into the log |
| **Automatic transcript saving** | `data/logs/` gets both `.txt` (human: `[10:56:21] (한국어) …`) and `.jsonl` (machine). On by default |
| **Usage badge** | Elapsed time · estimated cost · idle time |
| **WS connection state** | Retry count, "server not responding" after 5 attempts, gentle backoff |

**A note on the meter's colour scale** — the first version put the green→red gradient on the bar
itself, and as the bar shrank the colours compressed so **green-yellow-red repeated three times**.
A colour scale is a *measure*, so it must stay fixed regardless of bar length. The gradient now
lives on the container and **an overlay masks the not-yet-reached portion**.

### 3.12 Operational automation

**`start.sh`** — activates the venv, starts the server, opens the operator screen. If the port is
already taken it asks "stop the existing server and restart? [y/N]". Previously a port clash
**failed silently**, making fixed code look like it had not been applied.

**`stop.sh`** — cleans up a server left as an **orphan process (PPID=1)** after its terminal was
closed.

> **Common misconception**: closing the browser tab does not stop the server. The operator screen
> is just a WebSocket client; the server (uvicorn) is a separate process. Orphaned servers were
> the real cause of the recurring port conflicts.

**Idle auto-stop** — after `IDLE_STOP_MIN` minutes without speech the broadcast stops itself to
avoid online cost. **Off by default** (0), because stopping mid-service is the worse failure. The
decision is re-checked inside the lock so speech in the meantime cancels it.

---

## 4. How to use it

### 4.1 Installation

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
#   recommended for production (exact verified set): pip install -r requirements.lock
cp .env.example .env
```

**Online mode only** — you need an API key. It must come from a **personal Google account** via
[AI Studio](https://aistudio.google.com/apikey) with prepaid billing attached; put it in
`GEMINI_API_KEY`. (Organisation accounts are blocked by policy.)

**Offline mode** — Apple Silicon Mac required.

```bash
pip install -r requirements-offline.txt
brew install ollama ffmpeg
ollama pull translategemma:4b          # fast, default (~3GB)
#   more accurate: translategemma:12b  /  best quality: gemma4:26b (~17GB)
```

### 4.2 Check audio input

```bash
python server/audio_input.py --list       # device list
python server/audio_input.py --monitor    # level bar
```

Put the index (number) or name (text) in `AUDIO_INPUT_DEVICE`.

> **Prefer the name.** Re-plugging USB changes the index (it once shifted 2→4 and the backend
> failed to start). Use `AUDIO_INPUT_DEVICE=Vocaster Two USB`.

### 4.3 Running and stopping

```bash
./start.sh        # mac/linux — activate venv, run, open the browser
./stop.sh         # clean up an orphaned server
```

The cleanest shutdown is **`Ctrl+C` in the terminal that started it**.

| Screen | URL |
|---|---|
| Output subtitles | `http://localhost:8000/` |
| Operator | `http://localhost:8000/operator` |
| Mobile | `http://localhost:8000/m` |

### 4.4 Operator dashboard

Everything during a service is done here. The **EN/한글** button top-right switches the UI
language.

| Control | What it does |
|---|---|
| **▶ Start / ■ Stop broadcast** | Turns the translation pipeline on and off. Stopping **actually halts online cost** (language setup is kept) |
| **Backend badge** | Live online ↔ offline switch. Offline takes ~10s to load models |
| **Audio input source** | Switches instantly without dropping the session. 🔄 refreshes the list |
| **Input level / gain** | Confirm signal; amplify 1–8x if weak |
| **Target languages (1–3)** | Per-language text colour. ⚠️ Online cost scales with the count |
| **Sermon script** | Paste and apply → automatic proper-noun correction (**strongly recommended**) |
| **Subtitle style** | Font size, background, padding, output region, max lines |
| **📋 Copy OBS URL** | Copies the output URL; also shows the LAN IP for OBS on another PC |
| **📱 Mobile URL / QR** | QR for the congregation; can be opened large in its own window |
| **↺ Reset / ⏹ Hide output** | Clear subtitles / blank the screen (pipeline keeps running) |

### 4.5 Using computer audio as input (YouTube and similar)

Pick a device tagged **🔊 computer audio** (BlackHole etc.).

```bash
brew install blackhole-2ch    # if missing
```

> ⚠️ **Selecting the device is not enough.** BlackHole is an output→input loopback, so you must
> also set **macOS System Settings → Sound → Output** to BlackHole. To hear the audio as well,
> create a Multi-Output Device (speakers + BlackHole). Without this the meter reads "silent" and
> the warning appears.

### 4.6 OBS output

1. In OBS, **Add source → Browser**
2. URL `http://localhost:8000/` (use the **📋 Copy OBS URL** button)
3. Width **1920**, height **1080**
4. Set the background to green and apply a **Chroma Key** filter in OBS → only the subtitles
   composite over the video

> ⚠️ **Do not tick "Local file".** It makes the Origin `null` and the server rejects the
> WebSocket (verified: 403). The URL form passes as same-origin.

**Straight to a projector** — move the output window to the projector and click for fullscreen
(removing the address bar and title). For a chrome-less window, install the page as a PWA.

### 4.7 Subtitles on members' phones

From the operator screen use **📱 Mobile URL / QR** and display the QR. Members pick their
language and see only that one (the choice is remembered). Three font sizes and a high-contrast
mode are available.

> If phones cannot connect, check the church Wi-Fi for **client isolation**.

### 4.8 Pre-service checklist

- [ ] Mixer → interface → computer input level healthy (meter green)
- [ ] Wireless mic batteries / wired internet (if online)
- [ ] `./start.sh` → operator shows "connected" and the intended backend badge
- [ ] Paste the sermon script and **apply** it
- [ ] Test phrase → subtitles update within 1–3s
- [ ] **▶ Start broadcast**
- [ ] Show the **📱 QR** if the congregation needs it
- [ ] After the service, **■ Stop broadcast** (halts online cost)

### 4.9 Troubleshooting

| Symptom | Action |
|---|---|
| No subtitles | Check "connected" → did you press **▶ Start broadcast** → check server log |
| **Device list empty, badge shows `…`** | The **operator token in the URL has expired** (old tab). Reopen the URL printed in the server console (a red banner also says so) |
| Sound arrives but nothing transcribes (offline) | **Input is below the STT threshold.** Raise the volume or use gain; failing that, `STT_SILENCE_RMS=0.008` |
| Wrong source | Switch with the audio source dropdown (session survives) |
| Proper nouns wrong | Paste the **sermon script**; add a glossary `fix:` rule |
| Internet drops | Click the **backend badge → offline fallback** |
| Full stops mid-sentence (offline) | Raise `STT_MIN_SILENCE_SEC=1.2` |
| Named device not plugged in | Plug it in, then **🔄 Refresh → select** (no restart needed) |
| Repeated `address already in use` | **Orphaned server** — run `./stop.sh` |
| Last resort | **⏹ Hide output** or **■ Stop broadcast** (the audio service continues) |

### 4.10 Cost

- **Online**: roughly **$0.037/min × number of languages**. A 40-minute sermon ≈ $1.5 for one
  language, ≈ $4.5 for three
- **Offline**: **$0** (electricity and hardware only)

---

## 5. Configuration reference (`.env`)

### Basics

| Variable | Default | Description |
|---|---|---|
| `GEMINI_API_KEY` | — | Online key (not needed for offline-only) |
| `GEMINI_MODEL` | `gemini-3.5-live-translate-preview` | Online model |
| `BACKEND` | `gemini` | Starting backend (`gemini` / `local`) |
| `TARGET_LANGUAGE` | `en` | Starting target language (**short codes only**) |
| `AUDIO_INPUT_DEVICE` | (default input) | Number = index, text = name (**name preferred**) |
| `WS_HOST` / `WS_PORT` | `0.0.0.0` / `8000` | Binding. Use `127.0.0.1` for this PC only |
| `AUTO_START` | `1` | `0` starts with the broadcast stopped (zero cost) |
| `OPEN_BROWSER` | `1` | start.sh opens the browser |
| `LOG_LEVEL` | `INFO` | Log level |
| `LOG_TRANSCRIPTS` | `1` (on) | Automatic transcript saving |

### Security

| Variable | Default | Description |
|---|---|---|
| `OPERATOR_TOKEN` | (auto-generated) | Protects operator commands |
| `ALLOWED_ORIGINS` | — | Extra WS Origin whitelist (for proxies) |
| `COMMAND_COOLDOWN_SEC` / `BACKEND_COOLDOWN_SEC` | `2` / `10` | Anti-spam cooldowns |
| `MAX_SCRIPT_CHARS` / `MAX_WS_CLIENTS` / `WS_MAX_MESSAGE_BYTES` | `100000` / `100` / `512KB` | Abuse limits |
| `MAX_QR_TEXT_CHARS` | `512` | QR text limit |

### Operations

| Variable | Default | Description |
|---|---|---|
| `COST_PER_MIN` / `IDLE_WARN_MIN` | `0.037` / `5` | Usage badge |
| `IDLE_STOP_MIN` | `0` (off) | Auto-stop the broadcast after N idle minutes |
| `LEVEL_PUSH_SEC` | `0.2` | Level meter push interval |

### Offline tuning

| Variable | Default | Description |
|---|---|---|
| `MT_MODEL` | `translategemma:4b` | Translation model. `12b` (accurate) / `gemma4:26b` (best, ~17GB) |
| `STT_MODEL` | `Qwen/Qwen3-ASR-0.6B` | STT model (1.7B is slower and no more accurate) |
| `STT_MIN_SILENCE_SEC` | `0.9` | Silence that ends an utterance. **Higher = fewer mid-sentence stops, more latency** |
| `STT_MAX_SEGMENT_SEC` | `8` | Forced split for unbroken speech |
| `STT_SILENCE_RMS` | `0.015` | Silence threshold (≈-36.5dBFS). **Below this nothing is transcribed** |
| `STT_MAX_JOIN_SEGMENTS` | `2` | Join forced fragments up to the sentence end (`0` = off) |

---

## 6. Tests

```bash
GEMINI_API_KEY=test .venv/bin/python -m pytest tests/ -q     # 125 passing
ruff check server/                                            # lint
```

| Area | Coverage |
|---|---|
| Pure logic | Subtitle engine · glossary · parsing · script correction · VAD re-assembly |
| Security integration | WS auth 11 · abuse limits 8 · style validation 10 · info exposure 16 |
| Audio | Level/gain · device fallback 8 |
| Translation quality | Hallucination guard 18 (15 classification + 3 integration) |

**Testing principles**

- **TDD** — the hallucination guard and device fallback were written test-first, with the
  **RED (problem reproduced)** state confirmed before implementing
- **Mutation testing** — security code was deliberately disabled to confirm the tests really fail
- Test names are Korean sentences stating **what is guaranteed and why**

> ⚠️ **Module reference trap**: `ws_server.py` only **re-exports** its submodules via `__all__`.
> `monkeypatch.setattr(ws_server, "MAX_WS_CLIENTS", 0)` **has no effect** (value binding).
> Patch the defining module instead: `import hub as hub_module`.
> `tests/conftest.py` puts `server/` itself on `sys.path`, so imports have no package prefix
> (`import hub`, not `from server import hub`).

---

## 7. Development timeline and turning points

### How it evolved

1. **MVP** — audio → Gemini Live → console subtitles, 15-minute session resumption
2. **Web output** — WebSocket subtitles + operator screen
3. **Subtitle stabilisation** — delta accumulation, time-based line breaks, bottom anchoring
4. **Multiple languages** — 1–3 at once, per-row colour, fan-out
5. **Operational control** — audio source switching, language/style/reset/output toggles
6. **Offline backend** — Qwen3-ASR + TranslateGemma, backend abstraction, runtime toggle
7. **Offline quality** — VAD transcription, per-utterance translation, warm-up, clean shutdown
8. **Operational comfort** — cost badge, start/stop, transcript logging, `/health`, auto browser
9. **Output screen** — green screen, fullscreen/PWA, region and line limits
10. **Accuracy** — glossary, translation context, **sermon script correction**
11. **Mobile** — `/m`, QR extraction, accessibility
12. **Security hardening** — Origin check, tokens, cooldowns, limits, headers
13. **Observability** — input level meter, too-quiet warning, device fallback and banner
14. **Code quality** — `print`→`logging`, `ws_server.py` split into 7 modules, ruff
15. **Translation quality** — hallucination guard, 7-model comparison → `gemma4:26b`

### Findings that changed direction

| Finding | Change |
|---|---|
| Feeding a term list into the STT `context` made it **recite the list** | Dropped context → moved to **post-processing correction** |
| Qwen3-ASR **streaming mode collapsed** (filler hallucinations) | Dropped streaming → **VAD utterance transcription** |
| Bigger models are not better | STT 1.7B is slower and no more accurate → **kept 0.6B**. MT 12B is 2x slower → smaller default |
| gemma4/qwen3 **thinking mode cost 8–18s per sentence** | `"think": False` → **0.24s** |
| Blind comparison of 7 translation models | All 0.2–0.6s, so speed could not decide → **chosen on quality** (gemma4:26b) |
| **No model** rendered "므비보셋" correctly in Japanese | Not a model problem → belongs to the **glossary** |

### Traps hit more than once

| Symptom | Cause | Lesson |
|---|---|---|
| `1007 invalid argument` | Language code `en-US` | Verify specs **empirically** |
| Subtitles clipped top and bottom | Rows vertically centred | — |
| `Event loop is closed` at shutdown | STT on the default thread pool | Dedicated executor + explicit cleanup |
| First sentence ~18s late | Local MT cold load | Warm-up + keep_alive |
| **Fixes appeared not to apply** | Old server holding port 8000 | `./stop.sh`, or start.sh's port check |
| **Features appeared to vanish** | Screen HTML cached (ETag/304) | `no-store` + strip validators |
| **Device list empty** | Token regenerated per restart → open tabs invalid | Persist the token + red banner |
| **Subtitles never appeared** | Device missing → pipeline died **silently** | Fallback + `add_done_callback` logging |
| Token committed to a public repo | `.gitignore` **inline comment** + already tracked | Keep sensitive files **outside the repo** |

> **Common thread**: the last four are all **"looks fine but doesn't work"**. The cost was not the
> bug but the inability to see the cause, which is why observability (§3.11) kept getting
> investment.

### Way of working

- **Measure, don't guess** — model specs and field names are confirmed with a small script first
- **Multi-agent collaboration** — `docs/collaboration-report.md` is the single source of truth:
  log before starting, update the work board, respect file ownership, and **state how it was
  verified** (never claims alone)
- **Docs come in pairs** — editing `*.md` means editing `*.en.md` too

---

## 8. Known limits and remaining work

### Limits

| Limit | Detail |
|---|---|
| **Online translation cannot be corrected** | Gemini produces the translation, so script correction fixes **only the Korean display**. Offline corrects before translating, fixing both |
| **Offline multilingual latency** | One translation call per language → slower as languages grow (shared GPU) |
| **Quiet input is discarded wholesale** | Offline STT treats anything below `STT_SILENCE_RMS` as silence. The warning and gain mitigate it, but fundamentally **the input level must be right** |
| **VAD can cut sentences** | Re-assembly and previous-sentence context mitigate but do not eliminate this |
| **i18n scalability** | Dictionary-based — beyond three languages, split into locale files |
| **Preview SDK dependency** | 15-minute resumption relies on preview field names and may break with model/SDK changes |
| **Resource use** | Offline leans hard on MLX (Metal) and Ollama. On 24GB prefer 4b; `ollama stop` when idle |

### Remaining work (suggested order)

1. **Rehearsal verification of gemma4:26b** — latency and memory with STT running, three
   languages at once, quality beyond en/ja (not yet verified)
2. **Split transcription and translation** 💡 — a transcription-only model plus a separate
   translator. Would let script correction reach the translation online and improve multilingual
   cost efficiency. Trade-offs in latency and offline strength mean **a PoC must measure first**
3. **H-2 HTTPS/WSS** — **mandatory** if external exposure is ever planned
4. **Defensive preview SDK access** — session resumption fields (reduce regression risk)
5. **UI language expansion** — locale JSON with placeholder/plural handling
6. **Better logging** — SQLite plus a review UI
7. **STT acceleration** — draft model (speculative decoding)
8. **First-run onboarding · preset saving · original-text toggle** — not started

> For the live picture see [STATUS.md](../STATUS.md) and the work board in §4 of the
> collaboration report.

---

## 9. Code map

### `server/`

| File | Role | Notes |
|---|---|---|
| `ws_server.py` (478) | **Entry point** — FastAPI app, lifespan, HTTP routes, `/ws` (Origin check, token auth) | Re-exports submodules via `__all__`. **Patch the real module, not this one** |
| `constants.py` (71) | All configuration constants | Lowest layer — depends on no other server module |
| `hub.py` (67) | `Hub` — broadcast plus an **operator-only channel** | `unregister` removes from both sets |
| `validation.py` (73) | Style, language and colour sanitising | Pure functions → easy to test |
| `app_state.py` (158) | `AppState` · `LangWorker` · the global `state` | Workers produce subtitles and push via hub |
| `orchestration.py` (281) | Pipeline, backend switching, heartbeats, idle auto-stop | **The heart of the runtime** |
| `commands.py` (163) | Operator command handling and cooldowns | Script, gain and device commands live here |
| `config.py` (145) | `.env` loading, device parsing, tokens | Local mode works without an API key. The auto token is **saved to a file and reused** |
| `audio_input.py` (342) | Capture, device switching, **level**, **gain**, fan-out | Callback runs on the PortAudio thread → drop-oldest enqueue. **Object survives a failed start** |
| `translation_backend.py` (81) | `TranslationBackend` protocol + `GeminiBackend` | Session interface: `run` / `set_target_language` / `stop` |
| `live_session.py` (208) | Gemini Live wrapper — **15-minute resumption**, runtime language change | Depends on preview SDK field names — start here when the spec shifts |
| `local_backend.py` (370) | `KoreanSTT` (VAD) + `LocalSession` + `LocalBackend` | Where the offline improvements concentrate |
| `translation_guard.py` (74) | Translation hallucination checks | Pure functions; thresholds are module-level constants |
| `subtitle_engine.py` (83) | `RollingTranscript` — accumulate, time-based breaks, tail | Pure logic |
| `sermon_script.py` (116) | Script term extraction + **syllable edit-distance correction** | Conservative: distance 1 only |
| `glossary.py` (76) | `fix:` substitution / `term:` translation hints | Post-processing (avoids hallucination) |
| `languages.py` (30) | Single definition of supported languages | Shared by server and local backend |
| `transcript_logger.py` (64) | Transcript `.txt` + `.jsonl` | On by default |
| `logging_setup.py` (34) | Logging configuration | Logger names replace the old `[server]` tags |
| `__main__.py` (26) | `python -m server` entry | Used by start.sh |

### `web/`

| Folder | Description |
|---|---|
| `subtitle-overlay/` (200) | Output screen — per-language rows, region/line limits, fullscreen, PWA |
| `operator/` (989) | Operator dashboard — every control plus i18n. **The most complex front end** |
| `mobile/` (156) | Member phones — language choice, accessibility |
| `qr-view/` (44) | Large QR in its own window |

### `data/` (git-ignored)

`sermons/current_script.txt` (script) · `logs/*.txt` and `*.jsonl` (transcripts) ·
`glossary/glossary.txt`. Only `glossary.example.txt` is in the repository.

### `docs/`

| Document | Role |
|---|---|
| **work-report_20261127** (this document) | Synthesis — implementation + usage |
| **collaboration-report** | ★ **Single source of truth for detailed history**, plus the multi-agent rules |
| **handover** | Handover focused on design intent and reasoning |
| **setup-guide** | Step-by-step installation and operations manual |
| **troubleshooting-log** | Catalogue of incidents |
| **analysis-report** | External agent's security/quality analysis (owned by Agent A) |

> Every document is maintained as a Korean/English pair (`*.md` / `*.en.md`).

---

## Appendix — what people get wrong here

Traps that newcomers (human or agent) keep falling into.

1. **"Transcription isn't working" ≠ a backend bug.** There is a dead zone between the offline
   VAD threshold (`STT_SILENCE_RMS`, ≈-36.5dBFS) and the meter floor (-60dBFS).
   **Check input volume and gain first.**
2. **The online backend does not receive audio.** `response_modalities=["TEXT"]` is a deliberate
   cost decision — do not enable `AUDIO`.
3. **Online/offline symmetry** — fixing only one side breaks the other on switch.
4. **Module references** — `ws_server` only re-exports; patch and reference the defining module.
5. **The server outlives browser tabs.** Closing a tab does not stop it.
6. **Documents come in Korean/English pairs.**
7. **Measure, don't guess** — confirm with logs, tests or a real run before writing conclusions.

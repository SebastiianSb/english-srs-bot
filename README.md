# 🇬🇧 C1 English SRS Multi-Platform Coach

Autonomous, science-backed C1/C2 English Coach running 24/7 on **Render**, combining **FSRS (Free Spaced Repetition Scheduler)**, multi-cloud LLM tutoring & voice/text evaluation (**Google Gemini** key/model pool with **Groq** Llama + Whisper STT & **DeepSeek** automatic failover), deterministic linguistic APIs (**Azure AI Speech Pronunciation Assessment**, **LanguageTool**, **Free Dictionary API**, **Datamuse**), neural **HVPT multi-accent TTS** (`edge-tts` + `gTTS` fallback), 4-panel **Matplotlib** progress charts, and a thread-safe **private GitHub Gist** single source of truth shared across **Telegram**, **Mobile Widgets**, and a native **Linux/Omarchy Desktop Plugin**.

---

## 🌐 Multi-Platform Ecosystem Architecture

```mermaid
flowchart LR
    GIST[("Private GitHub Gist\nsrs_data.json\n(Single Source of Truth)")]
    BOT["Render Backend (Python)\nbot.py • srs_manager.py • ai_tutor.py\nenglish_apis.py • charts.py • grammar_catalog.py"]
    CLOUD["Multi-Cloud AI & Speech\nGemini Pool • Groq + Whisper • DeepSeek\nAzure Speech • LanguageTool • Dictionary • Edge-TTS"]

    TG["Telegram Bot\nSingle-User Auth Gate\nHTML Cards + Voice Notes + Quizzes"]
    MOB["Mobile Widgets (iOS / Android)\nGET /widget (X-Widget-Token)\nPriority Rescue & Due Cards"]
    PC["Omarchy Desktop Plugin\nGET / POST /api/desktop/*\nQuiet Local Practice + Audio + Chart"]

    GIST <-->|"Thread-Safe FSRS Sync"| BOT
    BOT <-->|"Structured Schemas & Audio"| CLOUD
    BOT <-->|"Scheduled & On-Demand"| TG
    BOT -->|"Read-Only Flashcard Feed"| MOB
    BOT <-->|"Authenticated HTTP API"| PC
```

- **Zero duplicate state:** Sessions completed on Telegram or desktop update the exact same FSRS intervals, streaks, `error_bank`, `skill_tracker` EMAs, and GitHub Gist snapshot.
- **Security by default:** Telegram updates are filtered strictly by `TELEGRAM_CHAT_ID`; `/status`, `/widget`, and all `/api/desktop/*` routes require constant-time (`hmac.compare_digest`) `WIDGET_TOKEN` authentication (failing closed if unset), while `GET /` remains a minimal health check for uptime monitors.

---

## 🌟 Core Learning Engineering & Features

1. **FSRS Spaced Repetition + Leech & Difficulty Prioritization:**
   - Computes stability, difficulty, elapsed-day retention (`_compute_fsrs_step`), Day-0/same-day caps, and post-lapse recovery.
   - Tracks stubborn **leeches** (`fail_count >= 3` or `lapses >= 3`) and user-flagged **hard priority** terms (`/hard`) for rescue drills and 2× widget frequency.
   - **Smart Backlog Pause:** Automatically defers morning introductions to `/review` whenever overdue terms reach the backlog threshold (`MAX_OVERDUE_BEFORE_PAUSE = 15`).

2. **Multi-Cloud AI Resilience & Circuit Breaker (`ai_tutor.py`):**
   - Rotates across multiple Google Gemini keys and tiers (`heavy` vs `fast` models) using thread-local `requests.Session` pools and circuit-breaker cooldowns (`429`, `5xx`, `MAX_TOKENS`), failing over automatically to **Groq** (with **Whisper STT** for voice notes) and **DeepSeek**.
   - Paired with deterministic **LanguageTool** ES→EN interference checks and a 59-structure **B2/C1/C2 Grammar Catalog** (`grammar_catalog.py`) with bilingual explanations and 6 varied usage models per structure.

3. **Objective Speech & Lexical Validation (`english_apis.py`):**
   - **Azure AI Speech REST API:** Phoneme-level IPA pronunciation, accuracy, fluency, prosody, and completeness scoring on Telegram OGG/Opus & WAV voice notes (scripted in `/shadow` & `/link`, unscripted in practice sessions `<= 29s`).
   - **Free Dictionary API + Datamuse:** Pre-validates `/add` spelling/idiom variants, fetches native IPA + real human pronunciation audio when available, and enriches `/lookup`.
   - **High-Variability Phonetic Training (HVPT):** Rotates neural US, UK, and AU voices (`edge-tts`) across readings, upgrades, and pronunciation demos.

4. **Progressive Multi-Step Sessions & Anti-Calque Drills:**
   - **`/new` & `/street` (7 steps):** Introduces 3 context-matched terms (standard C1 mix with rotating connectors/starters on Mon/Wed/Fri/Sun vs street/slang/banter with `🟢🟢🟢` / `🟡🟡🟡` / `🔴🔴🔴` social register lights on Tue/Thu/Sat) with optional Step 6➔7 combined synthesis checkpoint.
   - **`/review` & `/check` (4 steps):** Retrieval-First spaced recall keeping term cards behind `[👁️ Peek Card]` until needed.
   - **`/read` & `/listen`:** Deep contextual articles + HVPT neural audio + 3 MCQs (audio & quiz before text in `/listen`, plus optional 2× Narrow Reading deep-dives).
   - **`/shadow`, `/link`, `/fluent`, `/debate`, `/bugs`, `/write`:** Contrastive `ES→EN` shadowing & tongue twisters, natural connected-speech reductions, 4-3-2 voice sprints, 2-turn micro-debates, delayed self-correction from real `history_log` mistakes, and Sunday writing evaluations.
   - **`/quiz`, `/mix`, `/weak`, `/flash`:** 10-question contextual recall (1-day quiz cap so recognition MCQs never over-inflate FSRS intervals), adaptive mix (context, prepositions, `ES→EN` traps, C1 upgrades), leech rescue drills, and 5-card 60s flash sprints.

5. **Visual Analytics & Colombian Holiday Calendar:**
   - **`/chart` (`charts.py`):** Thread-safe Matplotlib 4-panel dark-mode dashboard (FSRS stages, 14-day activity heatmap/bars, CAF expression EMAs, and weekly due load).
   - **Colombian Holidays (`holidays`):** Automatically switches weekdays falling on official Colombian holidays into weekend consolidation schedules (`America/Bogota`, UTC-5).

---

## ⏰ Automated Schedule (`America/Bogota` · UTC-5)

### Daily (`Mon–Sun`)
- **`07:00 AM`** — `/quiz` Contextual Recall Quiz (10 MCQs, pre-warmed at `06:45 AM`)

### Weekdays (`Mon–Fri`, skips Colombian public holidays)
| Time | Command | Session |
| :--- | :--- | :--- |
| **`08:00 AM`** | `/review` | Early Spaced Review (4 steps · Retrieval-First) |
| **`09:00 AM`** | `/new` · `/street` | *(Mon/Wed/Fri)* Daily C1 · *(Tue/Thu)* Street English *(pre-warmed `08:45 AM`)* |
| **`10:20 AM`** | `/read` | Morning Context Reading + HVPT Audio + Quiz *(pre-warmed `10:05 AM`)* |
| **`11:15 AM`** | `/shadow` | 4-Step Shadowing & Tongue Twisters (Azure Phoneme Score) |
| **`02:00 PM`** | `/listen` | Listening-First Audio + Quiz *(pre-warmed `01:45 PM`)* |
| **`03:10 PM`** | `/review` | Afternoon FSRS Review (4 steps · Retrieval-First) |
| **`06:00 PM`** | `/review` | Evening Spaced Review (4 steps · Retrieval-First) |
| **`07:40 PM`** | `/hard` | *(Fridays)* Weekly Hard Terms Multi-Select Check-in |
| **`08:40 PM`** | `/bugs` | *(Wednesdays)* Hunt Your Own Bug (real ES➔EN error traps) |

### Weekends & Colombian Holidays (`Consolidation Mode`)
| Time | Command | Session |
| :--- | :--- | :--- |
| **`08:30 AM`** | `/rewrite` | Morning Sentence Upgrade (3 steps) |
| **`10:15 AM`** | `/shadow` | *(Saturdays)* Weekend Shadowing Drill |
| **`11:00 AM`** | `/flash` | Lightning Flashcards (5 FSRS cards) |
| **`02:00 PM`** | `/mix` | Adaptive Mix Quiz (10 MCQs, pre-warmed `01:45 PM`) |
| **`04:00 PM`** | `/new` · `/street` | *(Sun & Mon/Wed/Fri holidays)* Daily C1 · *(Sat & Tue/Thu holidays)* Street *(pre-warmed `03:45 PM`)* |
| **`05:00 PM`** | `/link` | Connected Speech Lab |
| **`07:00 PM`** | `/write` | *(Sundays)* Weekly Writing Challenge (4 general options) |
| **`09:30 PM`** | `/production` | Nightly Active Recall (3 steps) |

*(Additional on-demand sessions such as `/check`, `/fluent`, `/debate`, `/weak`, `/preps`, and `/lookup` are available anytime via Telegram or Desktop.)*

---

## 📋 Telegram & Desktop Command Suite

- **Core Learning & Quizzes:** `/new`, `/street`, `/review`, `/check`, `/flash`, `/quiz`, `/mix`, `/preps`, `/weak`, `/hard`, `/rewrite`, `/production`
- **Comprehension & Output Drills:** `/read`, `/listen`, `/shadow`, `/link`, `/fluent`, `/debate`, `/bugs`, `/write`
- **Memory Bank & Insights:** `/add`, `/topic`, `/grammar`, `/words`, `/lookup`, `/stats`, `/chart`, `/schedule`, `/start` (`/help`)

---

## 🔌 Authenticated HTTP API

All endpoints below require `X-Widget-Token: <WIDGET_TOKEN>` header (or `?token=`):

- `GET /status` — Bank summary, Gist sync state, runtime health, and active AI/Speech configuration (`200` only when authorized).
- `GET /widget` — Priority flashcard feed (`mode=smart|new|all`, `rotate=<min>`, `random=1`, `refresh=1`).
- `GET /api/desktop/state` — Brief (`?brief=1`) or full desktop state snapshot (active challenge + Step 6➔7 state, reading, quiz, chat feed, stats, schedule).
- `POST /api/desktop/start` — Silently trigger any session command (`command`).
- `POST /api/desktop/reply` — Evaluate text or base64 audio (`text`, `audio_b64`, `duration`) silently.
- `POST /api/desktop/action` — Execute interactive actions (`hint`, `peek_card`, `finish`, `final_continue`, `final_finish`, `show_article`, `quiz`, `vquiz`, `flash_start`, `flash_rate`, `lookup`, `add_word`, `add_topic`, `grammar`, `status`, `schedule`, `clear_chat`).
- `GET /api/desktop/audio` — Neural MP3 TTS (`kind=challenge|reading|pronounce|smart|term`, optional `?term=`).
- `GET /api/desktop/chart` — Render the 4-panel dark-mode PNG progress chart.
- `GET /` — Minimal public health check (`200 OK - English C1 SRS Bot Running`).

---

## 🏗️ Repository Structure

- `bot.py` — Telegram bot handlers, `TypeHandler` owner auth gate, HTML sanitizer/tag balancer, `APScheduler` jobs, pre-warm cache, HVPT TTS, and HTTP server.
- `srs_manager.py` — Thread-safe (`RLock`) FSRS engine, atomic local + Gist persistence, `error_bank`, `skill_tracker` EMAs, quizzes, check-ins, and widget/desktop feeds.
- `ai_tutor.py` — Multi-cloud AI orchestrator (Gemini pool / Groq / DeepSeek), circuit breaker, Whisper STT bridge, JSON schemas, LanguageTool integration, and prompt generators.
- `grammar_catalog.py` — 59 B2/C1/C2 grammar structures with formulas, concise explanations, sync starters, and 6+ example sentences each.
- `english_apis.py` — Azure AI Speech REST Pronunciation Assessment, `dictionaryapi.dev` lookups + native human audio, Datamuse spell/idiom validation.
- `charts.py` — Thread-safe OO Matplotlib 4-panel dark-mode progress dashboard renderer.
- `render.yaml` & `.env.example` — Deployment blueprint and documented environment variables.
- `mobile/` — Standalone **React Native + Expo SDK 58** iOS & Android app (*English SRS*), completely isolated from the Python/Render runtime and connected via `/status`, `/widget`, and `/api/desktop/*` with `SecureStore` credentials, Cobalt & Mint Coach Light/Dark UI, WAV voice recording for Azure Speech, local reminders (sound + vibration), and EAS Update / APK builds (see [`mobile/README.md`](mobile/README.md)).

---

## 🚀 Setup & Deployment

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env  # Fill in required tokens and set a strong WIDGET_TOKEN
python bot.py
```

Key environment variables (see [`.env.example`](.env.example)):
- **Required:** `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`, `GEMINI_API_KEY` (or `GEMINI_API_KEYS`), `GITHUB_GIST_ID`, `GITHUB_TOKEN`, `WIDGET_TOKEN`
- **Optional Speech / Failover / NLP:** `AZURE_SPEECH_KEY`, `AZURE_SPEECH_REGION`, `GROQ_API_KEY` (or `GROQ_API_KEYS`), `DEEPSEEK_API_KEY`, `LANGUAGETOOL_URL`

# 🇬🇧 C1 English SRS Multi-Platform Coach

Autonomous, personalized C1/C2 English Coach running 24/7 on **Render**, combining **FSRS (Free Spaced Repetition Scheduler)**, **Google Gemini** tutoring & evaluation (supporting **text** and **voice notes**), neural voice synthesis (`edge-tts`), and a **single source of truth in a private GitHub Gist** shared seamlessly across **Telegram**, **iPhone & Android Widgets**, and a native **Linux/Omarchy Desktop Plugin**.

---

## 🌐 Multi-Platform Ecosystem Architecture

Instead of maintaining separate copies of your vocabulary or schedules, one cloud backend coordinates all three surfaces against the same FSRS memory state in GitHub Gist:

```mermaid
flowchart LR
    GIST[("Private GitHub Gist\nsrs_data.json\n(Single Source of Truth)")]
    BOT["Render Cloud Backend\nbot.py + srs_manager.py + ai_tutor.py\nFSRS Engine • Gemini • Edge-TTS • Cron"]

    TG["Telegram Bot\nScheduled Crons & Commands\nHTML Cards + Voice Notes"]
    MOB["iPhone & Android Widgets\nGET /widget (X-Widget-Token)\nSmart Priority Flashcards"]
    PC["Linux / Omarchy Desktop Plugin\nsebas.english-srs\nBar Book + Wallpaper Card + Panel"]

    GIST <-->|"Live FSRS Sync"| BOT
    BOT <-->|"Scheduled & On-Demand"| TG
    BOT -->|"JSON Flashcard Feed"| MOB
    BOT <-->|"Silent /api/desktop/* & /widget"| PC
```

- **Zero duplicate state:** Completing a review on Telegram or silently from your PC updates the exact same FSRS intervals, streaks, error bank, and queues in GitHub Gist.
- **Silent PC practice:** Practicing through `/api/desktop/*` runs locally on your desktop without triggering extra notifications or cluttering your Telegram chat history.

---

## 🌟 Key Highlights & Features

1. **Intelligent Spaced Repetition (FSRS + Leech Rescue):**
   - Schedules optimal review intervals based on difficulty, stability, and active recall quality.
   - Detects stubborn "leech" terms and prioritizes them cleanly alongside due reviews.
   - **Smart Backlog Pause:** When pending reviews accumulate, morning introductions adjust so you consolidate instead of overloading.

2. **Clean Minimalist Design & Active Recall:**
   - Uncluttered cards with **IPA phonetic transcription** + intuitive syllable-stress guides.
   - **Independent Spoilers:** Spanish meanings and hints stay hidden behind tap-to-reveal spoilers on Telegram and interactive click-to-reveal boxes on desktop.

3. **Multi-Step Guided Sessions & Drills:**
   - **Daily Vocabulary (`/new` & `09:20 AM`):** Introduces **3 terms** drawn stochastically from your `/add` queue and/or AI (including rotating B2–C1 Sentence Starters, Linking Words & Discourse Markers, country/global flags, and exact review dates), followed by 7-step contextual practice.
   - **Spaced Reviews (`/review`, `07:00 AM`, `12:05 PM`, `03:10 PM`, `09:15 PM`):** Blind Cued Recall, Midday Recall, and Nightly FSRS consolidation.
   - **Contextual Reading + Neural Audio + Quiz (`/read` & `/listen`):** 500+ word articles weaving active vocabulary, `/grammar` bank structures, and random `/topic` subjects + neural audio + 3 comprehension MCQs. In `/listen`, audio and quiz come **before** revealing text.
   - **Speaking, Pronunciation & Connected Speech (`/fluent`, `/shadow`, `/link`):** 45–60s Fluency Sprints, contrastive `ES→EN` shadowing drills, and natural-speed connected speech labs (`C→V` linking, weak forms, flapping, elision, assimilation).
   - **Weekend Consolidation & Writing (`/rewrite`, `/preps`, `/production`, `/write`):** Anti-calque sentence upgrades, collocation/preposition precision, open interleaving recall, and Sunday rigorous writing evaluations.

4. **Colombian Public Holidays Detection:**
   - Detects official Colombian national holidays (including *Ley Emiliani* long weekends) and automatically shifts from weekday introductions to weekend consolidation mode.

5. **Cloud Persistence (GitHub Gist):**
   - Terms, FSRS states, streaks, `error_bank`, `grammar_bank`, `custom_topics`, and `desktop_feed` persist continuously to a private GitHub Gist, surviving Render restarts and redeployments.

---

## 📱 Mobile Widgets (iPhone & Android)

Your phone widgets pull directly from `GET /widget` authenticated via `WIDGET_TOKEN` (`X-Widget-Token` header or `?token=` query parameter):

- **Selection Modes (`mode`):**
  - `smart` *(default)* — Prioritizes **Leech rescue** and **Due today** cards before falling back to recent terms.
  - `new` — Cycles through recent and due terms.
  - `all` — Cycles across the full vocabulary bank.
- **Rotation & Controls:** Supports `rotate=<minutes>`, `random=1`, and `refresh=1`.
- **Payload Fields:** Returns `term`, `type`, `pronunciation`, `meaning`, `meaning_short`, `collocations`, `collocations_short`, `synonyms`, `context`, `status`, `is_leech`, `priority_reason`, `pool_size`, `due_today`, `mastered_count`, and `streak_current`.
- **iOS & Android Compatibility:** Designed for lightweight HTTP widgets (such as **Scriptable** on iPhone or HTTP/KWGT widgets on Android) with zero state mutation on read.

---

## 🖥️ PC Desktop Environment (Arch / Hyprland / Omarchy Shell)

Installed locally at `~/.config/omarchy/plugins/sebas.english-srs/` (kept outside this repo so tokens and local UI state stay strictly on your machine):

1. **Monochrome Top Bar Widget (`BarWidget.qml`):**
   - Placed in `bar.layout.right` alongside system indicators using a clean monochrome Nerd Font book icon (`\uf02d`).
   - Live hover tooltip displaying connection state, due count, current streak, and current widget word.
   - Polls `/api/desktop/state?brief=1` in the background and dispatches native desktop notifications (`notify-send`) for scheduled crons.

2. **Wallpaper Floating Flashcard (`DesktopWidget.qml`):**
   - Native Wayland layer-shell card (`WlrLayer.Bottom`, `WlrKeyboardFocus.None`), anchored to the **top-right corner (`top-right`)** beneath the bar and behind application windows.
   - Displays priority pill, term + IPA, click-to-reveal Spanish meaning, collocations/context, and quick buttons: **`Next`**, **`Audio`**, **`Book`**, and **`Hide`**.

3. **Full Interactive Book Panel (`Panel.qml`) — 5 Integrated Modules:**
   - **`Practice`:** Collapsible **`/` Menu** containing all **18 bot commands**, structured feedback & challenge cards, inline spoilers, text composer, and **mic voice notes** (`pw-record` / `parecord` → `ffmpeg` 32k OGG Opus → `/api/desktop/reply`).
   - **`Widget`:** Synchronized interactive flashcard + live auto-saving controls for Desktop Floating Card (`ON/OFF`), corner (`top-left`, `top-right`, `bottom-left`, `bottom-right`), selection mode (`smart`, `new`, `all`), and rotation interval (`15m`, `30m`, `60m`).
   - **`Reading`:** Long-form articles, `Show Full Article` spoiler toggle for `/listen`, interactive 3-option MCQ quiz, and neural audio playback via `mpv`.
   - **`Bank`:** Interactive vocabulary glossary (search + IPA + click-to-reveal meaning), queue `/add` words, add `/topic` subjects, study `/grammar` structures, and inspect `/start` schedules & FSRS telemetry.
   - **`Settings`:** Backend URL, token configuration, notification toggle + test ping, and poll interval (`15s–120s`).

4. **Auto-Save & Offline Cache (`srs_client.py`):**
   - Widget controls save immediately to `~/.config/omarchy/plugins/sebas.english-srs/config.json` (permissions `0600`).
   - Every `/widget` response is automatically cached to `~/.local/state/sebas-english-srs/widget_cache.json` for instant startup display and automatic offline fallback.
   - Exposes Omarchy IPC commands under `plugin:sebas.english-srs`: `toggle`, `open`, `refresh`, `toggleWidget`, `nextWidget`.

---

## ⏰ Automated Daily Schedule (`America/Bogota` - UTC-5)

### Monday to Friday (Weekdays)

| Time | Session Type | Description |
| :--- | :--- | :--- |
| **`07:00 AM`** | ⚡ **Early Morning Warm-Up** | 10-question contextual recall quiz (`/quiz`). |
| **`08:00 AM`** | 🔁 **Early Spaced Review** | 4-step FSRS spaced review session (`/review`). |
| **`09:20 AM`** | 🎯 **Daily Vocabulary** | 3 new terms (with 09:05 AM 15-min pre-generation, country/global flags, rotating B2–C1 connectors/starters & exact review dates). |
| **`10:40 AM`** | 📖 **Morning Context Reading** | 500+ word deep-dive reading (wide world variety + guaranteed `/topic` rotation) + neural audio + quiz. |
| **`11:15 AM`** | 🎙️ **Fluency & Shadowing** | *(Mon/Wed/Fri)* 45–60s continuous Fluency Sprint; *(Thu)* `ES→EN` Shadowing & pronunciation drill. |
| **`12:05 PM`** | ⚡ **Midday Recall** | Quick active recall check on the morning terms. |
| **`01:10 PM`** | 🎧 **Listening-First Reading** | *(Mon–Fri)* Neural audio + MCQ comprehension quiz first, with `[📄 Show Full Article]` reveal. |
| **`02:00 PM`** | 📖 **Afternoon Context Reading** | Second 500+ word contextual article of the day + neural audio + quiz. |
| **`03:10 PM`** | 🔄 **Afternoon Practice** | 5-minute FSRS spaced review (Blind Cued Recall for mature terms). |
| **`03:40 PM`** | 🔗 **Connected Speech Lab** | Natural-speed `/link` drill (`C→V` linking, weak forms, flapping, elision & assimilation). |
| **`06:00 PM`** | ⚡ **Adaptive Mix Quiz** | 10 varied A–D questions (`/mix`: Context, Preps, ES→EN Traps & C1 Upgrade). |
| **`07:40 PM`** | 🧠 **Weekly Hard Terms Check-in** | *(Fridays)* Multi-select buttons (zero typing) to flag hard terms for priority reinforcement (`/hard`). |
| **`09:15 PM`** | 🌙 **Nightly Spaced Review** | FSRS review evaluating due words & `ES→EN` error patterns. |

### Saturdays, Sundays & Colombian Holidays (Consolidation)

| Time | Session Type | Description |
| :--- | :--- | :--- |
| **`08:30 AM`** | 🛠️ **Weekend Rewrite Practice** | Anti-calque `ES→EN` reverse translation & rewrite drills. |
| **`09:00 AM`** | 📖 **Morning Weekend Reading** | Weekend 500+ word contextual reading + neural audio + quiz. |
| **`10:15 AM`** | 🗣️ **Weekend Shadowing Drill** | *(Saturdays)* Phonetic contrast & connected speech shadowing drill. |
| **`11:00 AM`** | 🎯 **Late Morning Active Recall** | Active memory retrieval session. |
| **`12:50 PM`** | 🎧 **Listening-First Reading** | Neural audio + MCQ quiz first, transcript revealed on tap. |
| **`02:00 PM`** | 🧩 **Prepositions & Collocations** | Precision drills on fixed prepositions and phrasal particles. |
| **`03:00 PM`** | 📖 **Afternoon Weekend Reading** | Second 500+ word weekend reading article + neural audio + quiz. |
| **`04:00 PM`** | 🔄 **Afternoon Consolidation** | Focused FSRS consolidation practice. |
| **`05:00 PM`** | 🔗 **Weekend Connected Speech Lab** | Natural-speed `/link` decoding + connected rhythm imitation. |
| **`07:00 PM`** | ✍️ **Weekly Writing Challenge** | *(Sundays only)* Rigorous writing evaluation (Strengths, Errors, C1 Rewrite). |
| **`09:30 PM`** | 🔥 **Nightly Active Recall (Interleaving)** | Free production challenge combining older terms from previous weeks. |

---

## 📋 Complete Command Suite (Telegram & Desktop `/` Menu)

Available both in Telegram and inside the collapsible **`/` Menu** of the Omarchy panel:

- `/new` — Start a 7-step session with 3 new terms & required grammar practice.
- `/review` — Start an FSRS spaced review (with Blind Cued Recall & Leech Rescue).
- `/check` — Run midday active recall drill.
- `/read` — Generate a 500+ word contextual reading + neural audio + 3 MCQ comprehension questions.
- `/listen` — Start a Listening-First challenge (audio + MCQ quiz before revealing text).
- `/fluent` — Start a 45–60s continuous Fluency Sprint voice drill.
- `/shadow` — Practice `ES→EN` contrastive pronunciation & connected speech shadowing.
- `/link` — Connected Speech Lab (`C→V` linking, weak forms, flapping, elision, assimilation).
- `/grammar` — Study any C1 grammar structure and save it to your reading `grammar_bank`.
- `/topic` — Add custom subjects to your random reading topic bank.
- `/write` — Start the weekly rigorous writing challenge.
- `/add` — Queue your own words or phrasal verbs for progressive introduction.
- `/words` — Browse learned words with IPA & click-to-reveal Spanish meanings.
- `/stats` — View streak, FSRS memory bank, leeches, and recurring `ES→EN` error patterns.
- `/rewrite` — Weekend sentence upgrade into natural C1 register.
- `/preps` — Collocations and prepositional precision drill.
- `/production` — Open spontaneous synthesis combining older terms.
- `/start` — Display Bogota time, holiday/weekend mode status, and weekly schedule overview.

---

## 🔌 Backend HTTP Endpoints (Widgets & Desktop)

All private API routes require `X-Widget-Token` (or `?token=`) matching `WIDGET_TOKEN`:

- `GET /widget` — Priority vocabulary flashcard feed for iOS, Android, and PC widgets.
- `GET /api/desktop/state` — Brief poll (`?brief=1`) or full desktop state snapshot (active challenge, reading, quiz, feedback, grammar, FSRS bank, schedule).
- `POST /api/desktop/start` — Silently trigger any session command (`/new`, `/review`, `/read`, `/listen`, `/fluent`, etc.).
- `POST /api/desktop/reply` — Submit a text answer or base64 OGG Opus voice note cleanly without sending to Telegram.
- `POST /api/desktop/action` — Trigger `hint`, `finish`, `show_article`, `quiz`, `add_word`, `add_topic`, `grammar`, or `status`.
- `GET /api/desktop/audio` — Synthesize MP3 audio via Edge-TTS for `kind=challenge|reading|pronounce|term` (supporting `?term=<word>` for widget/glossary pronunciation).

---

## 🏗️ Repository Files

- `bot.py` — Main entry point, Telegram bot handlers, `APScheduler` cron jobs, neural TTS (`edge-tts` + `gTTS` fallback), HTML/section formatter, HTTP server (`/widget`, `/api/desktop/*`), and multi-step session manager.
- `ai_tutor.py` — Google Gemini integration (with fallback models, DeepSeek text failover, and Groq Whisper STT fallback), structured JSON generation, `ES→EN` error & pronunciation coaching, Fluency Sprint, and Shadowing drills.
- `srs_manager.py` — FSRS engine with automatic leech detection, `error_bank`, `grammar_bank`, topic bank, streak tracker, desktop feed state, and GitHub Gist synchronization.
- `requirements.txt` — Python dependencies (`python-telegram-bot`, `APScheduler`, `pytz`, `python-dotenv`, `requests`, `holidays`, `gTTS`, `edge-tts`).
- `render.yaml` — Blueprint configuration for 24/7 deployment on Render as a Web Service.

---

## 🚀 Running Locally

```bash
cd /home/sebas/projects/english-srs-bot
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Configure your .env file (see .env.example)
python bot.py
```

---

## ☁️ 24/7 Cloud Deployment on Render

1. Push your repository to GitHub.
2. In [Render Dashboard](https://dashboard.render.com), create a **New + → Web Service** connected to your repo.
3. Configuration:
   - **Runtime:** `Python 3`
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `python bot.py`
4. Set Environment Variables:
   - `TELEGRAM_BOT_TOKEN`
   - `TELEGRAM_CHAT_ID`
   - `GEMINI_API_KEY`
   - `GEMINI_MODEL` (e.g. `gemini-2.5-flash`)
   - `GITHUB_GIST_ID`
   - `GITHUB_TOKEN`
   - `WIDGET_TOKEN` *(authenticates iOS, Android, and Linux/Omarchy widgets & `/api/desktop/*`)*
   - *(Optional)* `DEEPSEEK_API_KEY`, `GROQ_API_KEY`
5. Keep the free instance warm 24/7 by pinging your root health check (`GET /`) every **10 minutes** with a monitor such as [cron-job.org](https://cron-job.org).

# English SRS — Mobile App (iOS & Android)

Standalone **React Native + Expo (TypeScript)** mobile client for the **English C1 SRS Coach** ecosystem. Lives completely independently from `english-srs-bot` and connects directly to its authenticated HTTP API (`/status`, `/widget`, `/api/desktop/*`).

## Design & Architecture

- **Cobalt & Mint Coach** design system — solid, tactile, Duolingo-inspired cards with subtle 3D bottom lip borders and zero visual overlap.
- **Full Light & Dark mode** (`System` by default, manual toggle in `Progress → Settings`).
- **Native system typography** (`SF Pro` on iOS, `Roboto` on Android, system monospace for IPA & FSRS metrics).
- **5 Non-Overlapping Bottom Tabs:**
  1. **Today** — Streak / Due / Bank KPIs, active or next session Hero card, `/widget` Rescue Card (pronunciation + spoiler reveal), and Colombia-time daily checklist.
  2. **Modules** — All 20 practice modes grouped cleanly by solid color-coded category tiles (`Core Vocabulary`, `Quizzes & Speed`, `Speaking & Ear`, `Writing & Drills`).
  3. **Read** — Dedicated Deep Reading & Listening-First workspace with HVPT audio deck (`0.85x / 1x / 1.15x`), hidden transcript reveal, and 3 comprehension MCQs.
  4. **Bank** — Searchable vocabulary bank with filters (`All`, `Learning`, `Reviewing`, `Mastered`, `Leeches`), `/add` custom queue, `/grammar` lesson generator, and `/topic` list.
  5. **Progress** — Light/Dark adaptive SVG charts (Mastery ring, 10-day upcoming review load, FSRS stability buckets), optional modal viewer for the server's 4-panel Matplotlib PNG chart, Colombia schedule, and Settings.
- **Full-Screen Guided Flows:** Step-by-step challenge modal with real-time 16kHz mono PCM **WAV voice recording** (live waveform + 29s cap for Azure Speech phoneme assessment), 3D flip **Flashcards** with 4 FSRS ratings (`Again · Hard · Good · Easy`), and MCQ **Quizzes** with instant feedback banners.
- **Demo Mode & Secure Sync:** Opens immediately in interactive Demo Mode; paste your Render URL and `WIDGET_TOKEN` in `Progress → Settings` (stored in Keychain / Encrypted SharedPreferences via `expo-secure-store`) to sync live with Telegram and Omarchy.

## Running on iPhone & Android from Linux

```bash
cd /home/sebas/projects/english-srs-mobile
npm start
```

- Scan the QR code with **Expo Go** on your iPhone 15 or Android phone.
- For standalone builds (APK for Android or TestFlight/Ad-Hoc IPA for iOS), use **EAS Build**:

```bash
npm install -g eas-cli
eas login
eas build --platform android --profile preview
eas build --platform ios --profile preview
```

## Notes

- Zero files in `english-srs-bot` are modified by this app.
- Optional local reminders can be toggled in `Progress → Settings` and align automatically to `America/Bogota` (UTC-5).
- Voice recordings capture valid 16kHz mono int16 PCM `.wav` using `expo-audio` `AudioStream` so Azure AI Speech Pronunciation Assessment works natively on both iOS and Android.

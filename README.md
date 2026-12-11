# 🤖 J.A.R.V.I.S 2.0 — AI Desktop Voice Assistant

Animated HUD • wake word + push-to-talk • streaming AI that **speaks and shows every answer** • 10 languages •
reminders • memory • face login • smart home • plugins • one-click `.exe` build.

## Quick start (VS Code)
```
python -m venv venv && venv\Scripts\activate        # optional
pip install -r requirements.txt
python Jarvis_main.py
```
Then say **"Jarvis settings"** (or press the **Settings** button) and paste a free **Gemini** key
(aistudio.google.com) — that unlocks answers to *any* question, spoken and written.
PyAudio trouble on Windows: `pip install pipwin && pipwin install pyaudio`. No mic? Type in the box.

Optional extras: `pip install -r requirements-extras.txt` (Whisper, face recognition, PDF reading, PyInstaller).

## What's new in 2.0
| Area | Feature |
|---|---|
| **AI** | Gemini → Groq → OpenAI → Ollama (local) fallback chain • streaming, sentence-by-sentence speech • conversation memory • long-term memory ("remember that…") |
| **Languages** | Edge neural voices in English, Hindi, Marathi, Gujarati, Tamil, Bengali, Spanish, French, German, Japanese • optional Whisper auto language detection • commands in any language ("वॉल्यूम बढ़ाओ") • replies in your language • "translate … to Hindi" |
| **Smarter commands** | Chaining: "open Chrome and search python" • AI planner turns free-form speech into actions |
| **Productivity** | Reminders, alarms, timers, Pomodoro (saved across restarts) • morning briefing • find/open/summarise files • stock prices • unread-email reading & summary • Google Calendar via secret iCal link |
| **Interface** | Settings window (keys, voice, language, theme, devices, contacts) • system-tray icon • global hotkey (Ctrl+Space = talk) • themes: classic, ironman, matrix, violet |
| **Security** | Face login at startup • PIN lock ("lock Jarvis" / "unlock 1234") |
| **Engineering** | Rotating log file (`data/logs`) + "what went wrong?" • plugin folder • unit tests • `build_exe.bat` + `installer.iss` • start with Windows |

## Try saying
*Hey Jarvis…* open Chrome and search Python on Google • remind me to drink water in 20 minutes • set an alarm for 7 AM •
start pomodoro • remember that I like filter coffee • what do you know about me • summarise my report pdf •
read my emails • what's on my calendar • stock price of Reliance • translate good morning to Marathi •
brief me • switch language to Hindi • turn on the light • register my face • lock Jarvis • battery status •
flip a coin (plugin) • … plus every original command (screenshot, photo, volume, WhatsApp, Paint, voice typing, shutdown…).

## Layout
```
Jarvis_main.py        entry            gui/app.py        HUD (unchanged look)   gui/settings.py  settings window
core/assistant.py     engine           gui/tray.py       tray icon              plugins/         your own skills
core/commands.py      core skills      core/skills_extra.py  advanced skills    tests/           python -m unittest discover tests
core/ai.py            AI chain         core/speech.py    STT + TTS              core/config.py   .env handling
```

## Notes
- Edge voices need internet; offline Jarvis falls back to the system voice automatically.
- Window/Paint/hotkey automation is Windows-tuned; most other skills are cross-platform.
- Whisper downloads a model on first use (tiny ≈ 75 MB, base ≈ 150 MB).
- Not included: offline wake-word engines (Porcupine needs a licence key) and Spotify control (needs OAuth app).

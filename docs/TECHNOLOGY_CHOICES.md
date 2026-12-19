# Technology choices (2026-12-19)

What Voice OS uses for each part, what kind of thing it is, and what else was considered. The rule: everything that
hears, speaks and acts runs on this laptop; only the thinking for open-ended requests uses a hosted model, through a
standard API with several providers behind it, so no single free tier is a dependency.

Kinds: **OSS** open-source software; **open model** open-weight model files on disk; **API** a hosted model reached with
an account key (pay as you go, some with a free tier); nothing here is a subscription.

| Part | Used now | Kind | Why | Alternatives |
|---|---|---|---|---|
| Wake word and commands | Vosk with the small English model (`vosk-model-small-en-us-0.15`, 40 MB) and a phrase grammar: "Hey Layla", the commands, the stop words | OSS + open model, offline | already on disk and tuned; little CPU on the i3-N305; the grammar keeps false wakes low | openWakeWord (needs a "Layla" model trained and downloaded); Porcupine (commercial key) |
| Free speech and dictation | Vosk `vosk-model-en-us-0.22-lgraph` (128 MB) | OSS + open model, offline | already on disk | faster-whisper or whisper.cpp `small.en` (more accurate, slower on this CPU, a 0.5 GB download); Groq's hosted Whisper (API) |
| Her voice | Piper with `en_US-amy-medium` ("Layla"); espeak when Piper is missing | OSS + open model, offline | natural and fast on a CPU | Kokoro-82M (open model, better prosody, heavier) |
| Thinking: plans and answers | one OpenAI-compatible chat API with failover: OpenRouter (DeepSeek V4.1 Flash), Groq, Gemini, DevDigest, OpenRouter free, OpenRouter pro; a local Ollama model last | API (open-weight models behind most of them) | one interface for every provider; when one is down or out of quota the next answers; the fixed commands need no model at all | any OpenAI-compatible local server (llama.cpp server, Ollama) with an open-weight model (Qwen3, Llama) when the computer has the memory for it |
| Seeing the screen | the accessibility tree (AT-SPI) first, then screenshots with Tesseract OCR | OSS, offline | exact text and controls with nothing sent away | open-weight vision models through OpenRouter (asked first, as every cloud send is) |
| Acting on the desktop | xdotool, wmctrl, xprop on X11; the Voice OS Bridge add-on in Firefox | OSS | works with Xfce on X11 today | AT-SPI actions where an app supports them |
| Vision-language-action models | not used | | they drive robot arms; on a desktop, accessibility and the keyboard are exact and cheaper | revisit if a desktop VLA becomes practical on a CPU |

On this laptop Tesseract and ImageMagick's `import` are not installed yet, so text on screen is read only where
the accessibility tree has it; `sudo apt install tesseract-ocr imagemagick` adds the screenshot path.

Keys: `~/.config/voice-os/.env` (mode 600) holds `OPENROUTER_API_KEY`, `GROQ_API_KEY`, `GEMINI_API_KEY` and
`DEVDIGEST_API_KEY`. One key is enough for open-ended requests; with none, the fixed commands still work.

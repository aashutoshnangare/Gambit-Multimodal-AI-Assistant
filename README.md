# Gambit AI Assistant 3.0 (Pure Python)

Gambit is a highly intelligent, multi-modal, stealth-HUD AI assistant. Built entirely in Python, it operates as a lightweight, native Windows desktop application.

## 🚀 Features

- **Stealth HUD UI:** A custom, dark, frameless interface using `CustomTkinter`.
- **Offline Wake Word:** Detects "Hey Gambit" and other wake words continuously using `speech_recognition` and `sounddevice`.
- **Multi-Mode Intelligence:** Connects to **Gemini 2.5 Flash** to provide 5 contextual intelligence modes:
  - `DEVELOPER`: Code generation, debugging, and terminal commands.
  - `STUDENT`: Deep-dive learning, textbook formatting, and study aids.
  - `RESEARCHER`: High-fidelity web search via **Tavily API** for factual intelligence gathering.
  - `NEWS`: Real-time scraping and summarization of the latest events.
  - `GENERAL`: Day-to-day chat and task management.
- **Voice Output:** Ultra-realistic text-to-speech using **ElevenLabs**, with a fully offline fallback to `pyttsx3`.
- **Standalone `.exe`**: Easily bundled into a single portable executable.

## 📦 Requirements

Gambit requires API keys to function fully. Create a `.env` file in the same directory as the executable with the following:

```env
GEMINI_API_KEY=your_gemini_api_key
TAVILY_API_KEY=your_tavily_api_key
ELEVENLABS_API_KEY=your_elevenlabs_api_key
```

## 🛠️ Building the `.exe`

To package the application yourself:

1. Install dependencies:
   ```bash
   pip install -r requirements.txt
   pip install pyinstaller
   ```
2. Build the standalone executable:
   ```bash
   pyinstaller --noconfirm --onefile --windowed --name "Gambit" main.py
   ```
3. Run `dist/Gambit.exe`.

## 🧠 Architecture

- **`main.py`**: The orchestrator. Wires the UI, AI logic, and Audio hardware together using threading.
- **`ui_engine.py`**: The visual frontend. A responsive `CustomTkinter` dashboard handling the chat feed and controls.
- **`ai_brain.py`**: The core intelligence. Manages mode detection, prompt engineering, Gemini API calls, and Tavily web searches.
- **`audio_engine.py`**: The voice interface. Handles push-to-talk microphone capture, continuous wake word listening, and TTS playback.

---
*Built with Python 3.14.*

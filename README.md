# Citizen Voice Sentiment Tracker (CVST) 🎙️

The Citizen Voice Sentiment Tracker (CVST) is an intelligent, dual-persona platform designed to bridge the gap between rural Ugandan citizens and their local district governments. Citizens can record raw voice notes in their native local languages regarding critical services (like healthcare and water infrastructure). The system automatically transcribes the audio, translates it to English, extracts structured sentiment and urgency data via LLMs, and populates a real-time policy intelligence dashboard for district officers.

## Prerequisites

Before running the application, ensure you have the following installed on your system:

- **Python 3.11+**
- **FFmpeg**: Required by the `pydub` library for deep audio processing. (Install via `sudo apt install ffmpeg` on Linux or `brew install ffmpeg` on macOS).
- **Sunbird AI API Key**: You must have active credentials for Sunbird's STT, Translation, and Sunflower endpoints.

## Setup

Follow these steps to deploy the dashboard locally:

```bash
# 1. Clone the repository (if applicable) and enter the directory
cd cvst

# 2. Create and activate a pristine Python virtual environment
python3 -m venv venv
source venv/bin/activate  # On Windows, use: venv\Scripts\activate

# 3. Install all strictly version-pinned dependencies
pip install -r requirements.txt

# 4. Set up your environment variables
cp .env.example .env
# Open .env and place your Sunbird AI API key inside.

# 5. Run the Streamlit application
streamlit run app.py
```

## How It Works

The platform operates on a resilient 4-step pipeline:

1. **Audio Preprocessing**: Captures Streamlit web audio, normalizes the amplitude, trims pure silences, and establishes a secure file hash.
2. **Transcription & Translation**: Pings Sunbird's STT architecture to pull local text, falling gracefully back if the translator fails.
3. **Pydantic AI Analysis**: An LLM assigns numeric sentiment (-1.0 to 1.0) and isolates exact urgency vectors (Medium vs High). If the LLM hallucinates, it is automatically re-prompted to fix its output.
4. **Data Actuation**: The output is formatted, hashed for privacy, and permanently committed to a locally hosted SQLite table for real-time visualization.

## Project Structure

```text
cvst/
├── app.py                     # Main Streamlit UI (Citizen & Gov Dashboard)
├── .env                       # API Keys (Do not commit to git)
├── requirements.txt           # Version-pinned dependencies
├── database/
│   └── db.py                  # SQLAlchemy OOP logic and Models
├── pipeline/
│   ├── audio_processor.py     # Pydub cleaning & UUID generation
│   ├── transcriber.py         # Network retry loops for STT and GenAI
│   ├── analyser.py            # Pydantic LLM restriction loops
│   └── pipeline_runner.py     # Central conductor holding everything together
├── dashboard/
│   └── charts.py              # pandas data manipulation & Plotly Generation
├── audio_temp/                # Auto-deleting audio quarantine folder
└── assets/                    # (optional folder for styling images/logos)
```

## Privacy & Security

CVST is built for sensitive civil environments. **We never store audio files.**
When a citizen records a complaint, the raw webm/wav is temporarily loaded into `audio_temp/` under a randomized UUID. We generate a SHA-256 cryptographic hash of the file, commit the _hash_ to the database to ensure we can flag duplicate uploads, and immediately delete the audio file upon successful text transcription (the 72-hour window mentioned in initial designs has been upgraded to immediate destruction upon successful DB write for maximum security).

## Languages Supported

Thanks to Sunbird AI models, the application directly natively ingests and translates:

- Luganda (`lug`)
- Runyankole (`nyn`)
- Acholi / Luo (`ach`)
- Ateso (`teo`)
- Lugbara (`lgg`)
- Lusoga (`xog`)
- English (`en`)

## Future Roadmap

The v2.0 deployment roadmap currently targets:

- **WhatsApp Integration**: Hooking the `pipeline_runner` into Twilio so citizens can submit audio notes via basic WhatsApp forwards.
- **Policy Brief Generator**: Adding an "Export Briefing" button that uses the LLM to write a 2-page PDF formatted summary of the week's highest urgencies.
- **Offline PWA Mode**: Transitioning the UI to heavily cache resources via Service Workers so the Citizen record tab loads perfectly even on dropping 2G cellular connections.

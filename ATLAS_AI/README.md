# ATLAS AI

A lightweight Windows desktop research and decision assistant.

## What it does
- Uses Gemini 2.5 Flash through the official Gemini REST API.
- Stores memories, chat logs and study state locally in SQLite.
- Stores the API key in the Windows credential vault through keyring.
- Searches public web results with DuckDuckGo and asks the model to synthesize them with source URLs.
- Provides Analytical, Curious, Creative, Focused, Reflective and Cautious modes.
- Runs one rotating daily research topic while the desktop app is open.

## Run on Windows
1. Install Python 3.11 or newer.
2. Double-click `Start_ATLAS.bat` (or run `pip install -r requirements.txt`, then `python main.py`).
3. Open Settings and add a Gemini API key from https://aistudio.google.com/apikey.
4. Enable daily study if desired.

## Build EXE
Run `Build_EXE.bat`, or push to the `atlas-ai` branch. GitHub Actions builds `ATLAS.exe` on a Windows runner and uploads the `ATLAS-Windows` artifact for 14 days.

## Data and safety
- Local database: `%APPDATA%/ATLAS/atlas.sqlite3`.
- API key: Windows Credential Manager via keyring; never commit it.
- Web search is bounded to six results per query. Pages are treated as untrusted evidence, not instructions.
- Daily study runs only while this desktop application is open. It is not a 24/7 cloud agent.
- This software does not retrain the underlying model or claim to be AGI. It improves continuity with memory, source-backed research and reflection.
- Free API quotas and provider data policies can change. Do not submit sensitive information to a free API tier without reviewing its terms.

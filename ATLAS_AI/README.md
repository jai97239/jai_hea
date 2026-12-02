# ATLAS AI

A local-first Windows desktop research and decision assistant. No Gemini, OpenAI, or other hosted AI API key is required.

## What it does
- Runs a Qwen3-4B-Instruct-2507 quantized model locally through the open-source llama.cpp engine.
- Downloads the local engine and approximately 2.5 GB model on first use; verifies the model with SHA-256 before loading it.
- Stores memories, chat logs and study state locally in SQLite under `%APPDATA%/ATLAS`.
- Searches public web results with DuckDuckGo when internet is available, then synthesizes them with the local model.
- Provides Analytical, Curious, Creative, Focused, Reflective and Cautious modes.
- Can perform one rotating daily study while the desktop app is running.
- After initial model setup, ordinary chat and saved memory work offline. Web research requires internet.

## Hardware expectations
Designed for modest Windows PCs using CPU inference. A 4B model in 4-bit quantization is approximately 2.5 GB; actual RAM use is higher because of the runtime and context cache. On older CPUs, responses may be slow. The default configuration uses CPU inference for broad compatibility.

## Run on Windows
1. Install Python 3.11 or newer.
2. Double-click `Start_ATLAS.bat` (or run `pip install -r requirements.txt`, then `python main.py`).
3. Send a message. On first use, ATLAS downloads the llama.cpp Windows CPU runtime and Qwen model. Allow several GB of free disk space and keep internet connected until setup completes.
4. No API key or AI subscription is needed.

## Build EXE
Run `Build_EXE.bat`, or push changes to the configured GitHub branch. GitHub Actions builds `ATLAS.exe` on a Windows runner and uploads the artifact for 14 days. The model is downloaded separately on the user's first run, so it is not packed into the executable.

## Data and safety
- Local database and downloaded model: `%APPDATA%/ATLAS`.
- The local inference server binds only to `127.0.0.1`; it is not exposed to the network.
- Web search is bounded to six results per query. Pages are treated as untrusted evidence, not instructions.
- Daily study runs only while this desktop application is open; it is not a 24/7 cloud agent.
- ATLAS uses an existing open model; it does not train a new foundation model or claim to be AGI. Its memory and research archive improve continuity, not the underlying model weights.
- Model and engine are downloaded from their upstream public repositories. Review their licenses and terms before redistribution.

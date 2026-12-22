# PromptToTask

**PromptToTask** is a cross-platform desktop application (Windows, macOS, Linux — built with Python & PySide6) that reduces AI token consumption by decomposing broad prompts into minimal, sequential, fluff-free **Markdown** tasks and routing each task to the best-suited model from your own custom model list.

## Features

- **Cross-Platform Native Desktop UI**: Runs on **Windows**, **macOS**, and **Linux** with native fonts, shortcuts (`Ctrl+Enter` / `⌘+Enter`), and smooth animated thinking indicators.
- **Multi-Provider Planner Engine**: Supports **OpenAI & OpenAI-compatible APIs** (OpenRouter, Groq, Ollama, LM Studio, DeepSeek, etc.), **Google Gemini** (`generativelanguage.googleapis.com`), and **Anthropic Claude** (`api.anthropic.com`).
- **Live Model Discovery & Search**: Fetch available models from your API endpoint and filter/select your planner model instantly.
- **Automatic Capability Tiering**: Add any target AI models you use (independent of your API provider) — tiers (`Fast & Efficient`, `Balanced`, `Frontier / Reasoning`, `Coding Specialist`, `Local / Free`) and capability profiles are assigned automatically, with optional 1-click **Auto-Classify with AI**.
- **Fluff-Free Markdown Task Boxes**: Each generated task prompt is formatted in strict, copy-ready Markdown inside a chat-style code box with **1-click Copy** and **Raw / Preview** toggle.
- **Smart Single-Task Detection**: Simple requests stay as 1 cohesive task instead of being artificially split.
- **Local History & Markdown Export**: Reload previous plans or export full execution plans as `.md` files.

## Screenshots

The interface is shown with sample data. The task plan is illustrative and was rendered without calling an AI provider.

### Task planning

![Task planning with a sample Markdown task](docs/screenshots/02-task-plan.png)

### Target models

![Target model list and capability tiers](docs/screenshots/03-models.png)

### API settings

![API provider configuration with an empty key field](docs/screenshots/04-api-settings.png)

## Quick Start

### Prerequisites
- Python 3.9+

### Install Dependencies
```bash
pip install -r requirements.txt
```

### Run

- **Windows**: Double-click `run.bat` or run:
  ```bash
  python main.py
  ```
- **macOS / Linux**:
  ```bash
  chmod +x run.sh
  ./run.sh
  ```
  Or run `python3 main.py` directly.

### Optional Package Install
```bash
pip install .
prompttotask
```

## Privacy Note

Your API key, custom models, and history are stored locally in `config.json` (excluded from Git via `.gitignore`).

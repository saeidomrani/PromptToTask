import json
import os
import re
import uuid
from datetime import datetime
from typing import Any, Dict, List

CONFIG_FILENAME = "config.json"

PROVIDER_PRESETS: Dict[str, Dict[str, str]] = {
    "Auto-Detect": {
        "id": "auto",
        "base_url": "",
        "placeholder": "https://api.openai.com/v1 or https://generativelanguage.googleapis.com/v1beta",
    },
    "OpenAI / Compatible": {
        "id": "openai",
        "base_url": "https://api.openai.com/v1",
        "placeholder": "https://api.openai.com/v1",
    },
    "Google Gemini": {
        "id": "google",
        "base_url": "https://generativelanguage.googleapis.com/v1beta",
        "placeholder": "https://generativelanguage.googleapis.com/v1beta",
    },
    "Anthropic Claude": {
        "id": "anthropic",
        "base_url": "https://api.anthropic.com/v1",
        "placeholder": "https://api.anthropic.com/v1",
    },
    "OpenRouter": {
        "id": "openai",
        "base_url": "https://openrouter.ai/api/v1",
        "placeholder": "https://openrouter.ai/api/v1",
    },
    "Ollama (Local)": {
        "id": "openai",
        "base_url": "http://localhost:11434/v1",
        "placeholder": "http://localhost:11434/v1",
    },
}

DEFAULT_CUSTOM_MODELS: List[Dict[str, Any]] = [
    {
        "id": "sample-1",
        "name": "Gemini 2.5 Flash",
        "notes": "",
        "auto_tier": "Fast & Efficient",
        "auto_capabilities": "Fast summarization, translation, formatting, data extraction, and routine Q&A at very low token cost.",
        "classified_by": "auto",
        "enabled": True,
    },
    {
        "id": "sample-2",
        "name": "GPT-4o-mini",
        "notes": "",
        "auto_tier": "Fast & Efficient",
        "auto_capabilities": "Lightweight text processing, classification, quick drafts, and simple helper scripts.",
        "classified_by": "auto",
        "enabled": True,
    },
    {
        "id": "sample-3",
        "name": "Claude 3.7 Sonnet",
        "notes": "",
        "auto_tier": "Balanced",
        "auto_capabilities": "Strong everyday coding, structured writing, refactoring, UI generation, and technical documentation.",
        "classified_by": "auto",
        "enabled": True,
    },
    {
        "id": "sample-4",
        "name": "Gemini 2.5 Pro",
        "notes": "",
        "auto_tier": "Frontier / Reasoning",
        "auto_capabilities": "Complex system architecture, deep multi-step reasoning, large-context analysis, and hard debugging.",
        "classified_by": "auto",
        "enabled": True,
    },
    {
        "id": "sample-5",
        "name": "Qwen 2.5 Coder 32B (Local)",
        "notes": "Runs locally via Ollama",
        "auto_tier": "Local / Free",
        "auto_capabilities": "Privacy-friendly local code generation, unit tests, and boilerplate refactoring with zero API cost.",
        "classified_by": "auto",
        "enabled": True,
    },
]


def infer_model_profile(name: str, notes: str = "") -> Dict[str, str]:
    """Automatically classify a model's capability tier and strengths from its name and notes."""
    text = f"{name} {notes}".lower()

    # Local / free indicators
    if any(k in text for k in ["local", "ollama", "lm studio", "gguf", "mlx", "vllm"]):
        if any(k in text for k in ["coder", "code", "codestral", "deepseek-coder"]):
            return {
                "auto_tier": "Local / Free",
                "auto_capabilities": "Local code generation, refactoring, and unit testing with zero API token cost.",
            }
        return {
            "auto_tier": "Local / Free",
            "auto_capabilities": "Local private inference for drafting, summarization, and routine tasks with zero API cost.",
        }

    # Frontier / Deep reasoning models
    frontier_patterns = [
        r"\bo1\b", r"\bo3\b", r"\bo4\b", r"deepseek[-_\s]?r1", r"\bopus\b",
        r"\bultra\b", r"thinking", r"reasoner", r"2\.5[-_\s]?pro", r"3[-_\s]?pro",
        r"gpt[-_\s]?5(?!.*mini|.*nano)", r"grok[-_\s]?3", r"405b", r"671b",
    ]
    if any(re.search(p, text) for p in frontier_patterns):
        return {
            "auto_tier": "Frontier / Reasoning",
            "auto_capabilities": "Deep reasoning, system architecture, complex debugging, math, and high-stakes synthesis.",
        }

    # Fast & cost-efficient models
    fast_patterns = [
        r"\bmini\b", r"\bflash\b", r"\bhaiku\b", r"\bnano\b", r"\blite\b",
        r"\bsmall\b", r"\bfast\b", r"\binstant\b", r"\b3b\b", r"\b7b\b", r"\b8b\b", r"\b9b\b",
    ]
    if any(re.search(p, text) for p in fast_patterns):
        return {
            "auto_tier": "Fast & Efficient",
            "auto_capabilities": "High-speed, low-cost tasks: formatting, translation, summarization, extraction, and simple edits.",
        }

    # Coding specialists
    if any(k in text for k in ["coder", "codestral", "starcoder", "devstral", "codex"]):
        return {
            "auto_tier": "Coding Specialist",
            "auto_capabilities": "Code generation, refactoring, debugging, test writing, and technical implementation.",
        }

    # Balanced / general-purpose flagship models
    balanced_patterns = [
        r"sonnet", r"gpt[-_\s]?4o", r"gpt[-_\s]?4\.1", r"deepseek[-_\s]?v3",
        r"mistral[-_\s]?large", r"llama.*70b", r"qwen.*72b", r"qwen.*32b", r"\bpro\b",
    ]
    if any(re.search(p, text) for p in balanced_patterns):
        return {
            "auto_tier": "Balanced",
            "auto_capabilities": "Strong general-purpose coding, writing, analysis, and multi-step execution with balanced cost.",
        }

    return {
        "auto_tier": "Balanced",
        "auto_capabilities": "General-purpose reasoning, writing, and task execution (click 'Auto-Classify with AI' for deeper profiling).",
    }


def get_config_path() -> str:
    """Use portable config.json in the project folder when writable; fallback to OS user config dir."""
    base_dir = os.path.dirname(os.path.abspath(__file__))
    local_path = os.path.join(base_dir, CONFIG_FILENAME)
    if os.access(base_dir, os.W_OK):
        return local_path

    if os.name == "nt":
        root = os.environ.get("APPDATA") or os.path.expanduser("~")
        cfg_dir = os.path.join(root, "PromptToTask")
    elif os.uname().sysname.lower() == "darwin":
        cfg_dir = os.path.expanduser("~/Library/Application Support/PromptToTask")
    else:
        xdg = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
        cfg_dir = os.path.join(xdg, "prompttotask")

    os.makedirs(cfg_dir, exist_ok=True)
    return os.path.join(cfg_dir, CONFIG_FILENAME)


def default_config() -> Dict[str, Any]:
    return {
        "provider": "Auto-Detect",
        "base_url": "https://api.openai.com/v1",
        "api_token": "",
        "selected_planner_model": "",
        "cached_api_models": [],
        "output_language": "Auto (Match Prompt)",
        "custom_models": [dict(m) for m in DEFAULT_CUSTOM_MODELS],
        "history": [],
    }


def _migrate_config(cfg: Dict[str, Any]) -> Dict[str, Any]:
    # Migrate old Persian language setting to English label
    lang_map = {
        "خودکار (هم‌زبان پرامپت)": "Auto (Match Prompt)",
        "فارسی": "Persian",
        "English": "English",
    }
    if cfg.get("output_language") in lang_map:
        cfg["output_language"] = lang_map[cfg["output_language"]]

    if cfg.get("provider") not in PROVIDER_PRESETS:
        cfg["provider"] = "Auto-Detect"

    # Migrate old custom_models schema (tier/strengths -> auto_tier/auto_capabilities/notes)
    migrated_models: List[Dict[str, Any]] = []
    for m in cfg.get("custom_models", []):
        if not isinstance(m, dict) or not m.get("name"):
            continue
        name = str(m.get("name", "")).strip()
        notes = str(m.get("notes", "")).strip()
        if "auto_tier" not in m:
            inferred = infer_model_profile(name, notes or str(m.get("strengths", "")))
            migrated_models.append(
                {
                    "id": str(m.get("id") or uuid.uuid4().hex[:8]),
                    "name": name,
                    "notes": notes,
                    "auto_tier": inferred["auto_tier"],
                    "auto_capabilities": inferred["auto_capabilities"],
                    "classified_by": "auto",
                    "enabled": bool(m.get("enabled", True)),
                }
            )
        else:
            migrated_models.append(
                {
                    "id": str(m.get("id") or uuid.uuid4().hex[:8]),
                    "name": name,
                    "notes": notes,
                    "auto_tier": str(m.get("auto_tier", "Balanced")),
                    "auto_capabilities": str(m.get("auto_capabilities", "")),
                    "classified_by": str(m.get("classified_by", "auto")),
                    "enabled": bool(m.get("enabled", True)),
                }
            )
    cfg["custom_models"] = migrated_models
    return cfg


def load_config() -> Dict[str, Any]:
    path = get_config_path()
    cfg = default_config()
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                loaded = json.load(f)
            if isinstance(loaded, dict):
                cfg.update(loaded)
                cfg = _migrate_config(cfg)
        except Exception:
            pass
    return cfg


def save_config(cfg: Dict[str, Any]) -> None:
    path = get_config_path()
    with open(path, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)


def make_custom_model(name: str, notes: str = "", enabled: bool = True) -> Dict[str, Any]:
    inferred = infer_model_profile(name, notes)
    return {
        "id": str(uuid.uuid4())[:8],
        "name": name.strip(),
        "notes": notes.strip(),
        "auto_tier": inferred["auto_tier"],
        "auto_capabilities": inferred["auto_capabilities"],
        "classified_by": "auto",
        "enabled": enabled,
    }


def append_history(cfg: Dict[str, Any], prompt: str, planner_model: str, result: Dict[str, Any]) -> None:
    entry = {
        "id": str(uuid.uuid4())[:8],
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "prompt": prompt,
        "planner_model": planner_model,
        "result": result,
    }
    history = cfg.get("history", [])
    if not isinstance(history, list):
        history = []
    history.insert(0, entry)
    cfg["history"] = history[:25]
    save_config(cfg)

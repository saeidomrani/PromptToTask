import json
import re
from typing import Any, Dict, List, Tuple
import requests


class APIError(Exception):
    pass


def normalize_base_url(base_url: str) -> str:
    url = (base_url or "").strip().rstrip("/")
    if not url:
        raise APIError("Base URL is required.")
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    return url


def detect_provider(base_url: str, provider_hint: str = "auto") -> str:
    hint = (provider_hint or "auto").strip().lower()
    if hint in ("google", "anthropic", "openai"):
        # If user explicitly picked Google but entered Google's OpenAI-compatible URL, use openai mode
        if hint == "google" and "/openai" in base_url.lower():
            return "openai"
        return hint

    low = base_url.lower()
    if "generativelanguage.googleapis.com" in low:
        if "/openai" in low:
            return "openai"
        return "google"
    if "api.anthropic.com" in low:
        return "anthropic"
    return "openai"


def _extract_error_message(resp: requests.Response) -> str:
    try:
        payload = resp.json()
        if isinstance(payload, dict):
            err = payload.get("error")
            if isinstance(err, dict) and err.get("message"):
                return str(err["message"])
            if isinstance(err, str):
                return err
            if payload.get("message"):
                return str(payload["message"])
    except Exception:
        pass
    text = (resp.text or "").strip()
    return text[:300] if text else "Invalid server response."


def _extract_json_object(raw_text: str) -> Dict[str, Any]:
    text = raw_text.strip()
    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            return parsed
    except Exception:
        pass

    fence_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, flags=re.DOTALL | re.IGNORECASE)
    if fence_match:
        try:
            parsed = json.loads(fence_match.group(1))
            if isinstance(parsed, dict):
                return parsed
        except Exception:
            pass

    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1 and end > start:
        try:
            parsed = json.loads(text[start : end + 1])
            if isinstance(parsed, dict):
                return parsed
        except Exception:
            pass

    raise APIError("The planner model did not return valid JSON. Please retry or choose a different planner model.")


# ------------------------------------------------------------------
# Fetch Models (OpenAI-compatible, Google Gemini, Anthropic)
# ------------------------------------------------------------------
def fetch_models(base_url: str, api_token: str, provider_hint: str = "auto", timeout: int = 20) -> List[str]:
    base = normalize_base_url(base_url)
    provider = detect_provider(base, provider_hint)

    if provider == "google":
        return _fetch_models_google(base, api_token, timeout)
    if provider == "anthropic":
        return _fetch_models_anthropic(base, api_token, timeout)
    return _fetch_models_openai(base, api_token, timeout)


def _fetch_models_google(base: str, api_token: str, timeout: int) -> List[str]:
    token = (api_token or "").strip()
    if not token:
        raise APIError("Google Gemini API key is required.")

    url_root = base
    if not re.search(r"/v1(beta|alpha)?$", url_root):
        url_root = f"{url_root}/v1beta"
    endpoint = f"{url_root}/models"

    headers = {"x-goog-api-key": token, "Accept": "application/json"}
    try:
        resp = requests.get(endpoint, headers=headers, params={"pageSize": 200}, timeout=timeout)
        if resp.status_code >= 400:
            raise APIError(f"Google API error ({resp.status_code}): {_extract_error_message(resp)}")
        data = resp.json()
        models: List[str] = []
        for item in data.get("models", []):
            if not isinstance(item, dict):
                continue
            methods = item.get("supportedGenerationMethods") or []
            if methods and "generateContent" not in methods:
                continue
            name = str(item.get("name", "")).strip()
            if name.startswith("models/"):
                name = name[len("models/") :]
            if name:
                models.append(name)
        models = sorted(set(models), key=lambda s: s.lower())
        if not models:
            raise APIError("No compatible Gemini models were returned.")
        return models
    except APIError:
        raise
    except requests.exceptions.Timeout:
        raise APIError("Request to Google Gemini API timed out.")
    except requests.exceptions.ConnectionError:
        raise APIError("Could not connect to Google Gemini API. Check your network or Base URL.")
    except Exception as exc:
        raise APIError(str(exc))


def _fetch_models_anthropic(base: str, api_token: str, timeout: int) -> List[str]:
    token = (api_token or "").strip()
    if not token:
        raise APIError("Anthropic API key is required.")

    url_root = base if base.endswith("/v1") else f"{base}/v1"
    endpoint = f"{url_root}/models"
    headers = {
        "x-api-key": token,
        "anthropic-version": "2023-06-01",
        "Accept": "application/json",
    }
    try:
        resp = requests.get(endpoint, headers=headers, timeout=timeout)
        if resp.status_code >= 400:
            raise APIError(f"Anthropic API error ({resp.status_code}): {_extract_error_message(resp)}")
        data = resp.json()
        models = [
            str(item["id"])
            for item in data.get("data", [])
            if isinstance(item, dict) and item.get("id")
        ]
        models = sorted(set(models), key=lambda s: s.lower())
        if not models:
            raise APIError("No Anthropic models were returned.")
        return models
    except APIError:
        raise
    except requests.exceptions.Timeout:
        raise APIError("Request to Anthropic API timed out.")
    except requests.exceptions.ConnectionError:
        raise APIError("Could not connect to Anthropic API.")
    except Exception as exc:
        raise APIError(str(exc))


def _fetch_models_openai(base: str, api_token: str, timeout: int) -> List[str]:
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    clean_token = (api_token or "").strip()
    if clean_token:
        headers["Authorization"] = f"Bearer {clean_token}"

    candidates = [f"{base}/models"]
    if not base.endswith("/v1"):
        candidates.append(f"{base}/v1/models")

    last_error = None
    for endpoint in candidates:
        try:
            resp = requests.get(endpoint, headers=headers, timeout=timeout)
            if resp.status_code == 404 and len(candidates) > 1 and endpoint == candidates[0]:
                last_error = f"HTTP 404 at {endpoint}"
                continue
            if resp.status_code >= 400:
                raise APIError(f"API error ({resp.status_code}): {_extract_error_message(resp)}")

            data = resp.json()
            models: List[str] = []
            if isinstance(data, dict) and isinstance(data.get("data"), list):
                for item in data["data"]:
                    if isinstance(item, dict) and item.get("id"):
                        models.append(str(item["id"]))
                    elif isinstance(item, str):
                        models.append(item)
            elif isinstance(data, list):
                for item in data:
                    if isinstance(item, dict) and item.get("id"):
                        models.append(str(item["id"]))
                    elif isinstance(item, str):
                        models.append(item)
            elif isinstance(data, dict) and isinstance(data.get("models"), list):
                for item in data["models"]:
                    if isinstance(item, dict):
                        mid = item.get("id") or item.get("name")
                        if mid:
                            models.append(str(mid))
                    elif isinstance(item, str):
                        models.append(item)

            models = sorted(set(models), key=lambda s: s.lower())
            if not models:
                raise APIError("Server responded, but no models were found in the payload.")
            return models
        except APIError:
            raise
        except requests.exceptions.Timeout:
            last_error = "Connection timed out while fetching models."
        except requests.exceptions.ConnectionError:
            last_error = "Could not connect to the API server. Check Base URL and internet connection."
        except Exception as exc:
            last_error = str(exc)

    raise APIError(last_error or "Failed to fetch models.")


# ------------------------------------------------------------------
# Unified Chat Completion Call (OpenAI, Google Gemini, Anthropic)
# ------------------------------------------------------------------
def _call_llm_json(
    base_url: str,
    api_token: str,
    model: str,
    system_prompt: str,
    user_prompt: str,
    provider_hint: str = "auto",
    timeout: int = 90,
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    base = normalize_base_url(base_url)
    provider = detect_provider(base, provider_hint)

    if provider == "google":
        return _call_google_json(base, api_token, model, system_prompt, user_prompt, timeout)
    if provider == "anthropic":
        return _call_anthropic_json(base, api_token, model, system_prompt, user_prompt, timeout)
    return _call_openai_json(base, api_token, model, system_prompt, user_prompt, timeout)


def _call_google_json(
    base: str,
    api_token: str,
    model: str,
    system_prompt: str,
    user_prompt: str,
    timeout: int,
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    token = (api_token or "").strip()
    if not token:
        raise APIError("Google Gemini API key is required.")

    url_root = base
    if not re.search(r"/v1(beta|alpha)?$", url_root):
        url_root = f"{url_root}/v1beta"
    clean_model = model.strip()
    if clean_model.startswith("models/"):
        clean_model = clean_model[len("models/") :]

    endpoint = f"{url_root}/models/{clean_model}:generateContent"
    headers = {"Content-Type": "application/json", "x-goog-api-key": token}

    for use_json_mime in (True, False):
        gen_cfg: Dict[str, Any] = {"temperature": 0.2}
        if use_json_mime:
            gen_cfg["responseMimeType"] = "application/json"

        payload = {
            "systemInstruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": gen_cfg,
        }
        try:
            resp = requests.post(endpoint, headers=headers, json=payload, timeout=timeout)
            if resp.status_code == 400 and use_json_mime:
                continue
            if resp.status_code >= 400:
                raise APIError(f"Google API error ({resp.status_code}): {_extract_error_message(resp)}")

            body = resp.json()
            candidates = body.get("candidates") or []
            if not candidates:
                raise APIError("Google Gemini returned no candidates.")
            parts = candidates[0].get("content", {}).get("parts") or []
            text = "".join(str(p.get("text", "")) for p in parts if isinstance(p, dict)).strip()
            if not text:
                raise APIError("Google Gemini returned an empty response.")

            parsed = _extract_json_object(text)
            um = body.get("usageMetadata") or {}
            usage = {
                "prompt_tokens": um.get("promptTokenCount", 0),
                "completion_tokens": um.get("candidatesTokenCount", 0),
                "total_tokens": um.get("totalTokenCount", 0),
            }
            return parsed, usage
        except APIError:
            raise
        except requests.exceptions.Timeout:
            raise APIError("Request to Google Gemini API timed out.")
        except requests.exceptions.ConnectionError:
            raise APIError("Could not connect to Google Gemini API.")
        except Exception as exc:
            raise APIError(str(exc))

    raise APIError("Failed to get a valid JSON response from Google Gemini.")


def _call_anthropic_json(
    base: str,
    api_token: str,
    model: str,
    system_prompt: str,
    user_prompt: str,
    timeout: int,
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    token = (api_token or "").strip()
    if not token:
        raise APIError("Anthropic API key is required.")

    url_root = base if base.endswith("/v1") else f"{base}/v1"
    endpoint = f"{url_root}/messages"
    headers = {
        "Content-Type": "application/json",
        "x-api-key": token,
        "anthropic-version": "2023-06-01",
    }
    payload = {
        "model": model.strip(),
        "max_tokens": 4096,
        "temperature": 0.2,
        "system": system_prompt,
        "messages": [{"role": "user", "content": user_prompt}],
    }
    try:
        resp = requests.post(endpoint, headers=headers, json=payload, timeout=timeout)
        if resp.status_code >= 400:
            raise APIError(f"Anthropic API error ({resp.status_code}): {_extract_error_message(resp)}")
        body = resp.json()
        blocks = body.get("content") or []
        text = "".join(str(b.get("text", "")) for b in blocks if isinstance(b, dict) and b.get("type") == "text").strip()
        if not text:
            raise APIError("Anthropic returned an empty response.")
        parsed = _extract_json_object(text)
        u = body.get("usage") or {}
        in_tok = u.get("input_tokens", 0)
        out_tok = u.get("output_tokens", 0)
        usage = {
            "prompt_tokens": in_tok,
            "completion_tokens": out_tok,
            "total_tokens": in_tok + out_tok,
        }
        return parsed, usage
    except APIError:
        raise
    except requests.exceptions.Timeout:
        raise APIError("Request to Anthropic API timed out.")
    except requests.exceptions.ConnectionError:
        raise APIError("Could not connect to Anthropic API.")
    except Exception as exc:
        raise APIError(str(exc))


def _call_openai_json(
    base: str,
    api_token: str,
    model: str,
    system_prompt: str,
    user_prompt: str,
    timeout: int,
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    clean_token = (api_token or "").strip()
    if clean_token:
        headers["Authorization"] = f"Bearer {clean_token}"

    endpoint = f"{base}/chat/completions"
    endpoints = [endpoint] if base.endswith("/v1") else [endpoint, f"{base}/v1/chat/completions"]

    base_payload: Dict[str, Any] = {
        "model": model.strip(),
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": 0.2,
    }

    last_error = None
    for url in endpoints:
        for use_json_mode in (True, False):
            payload = dict(base_payload)
            if use_json_mode:
                payload["response_format"] = {"type": "json_object"}
            try:
                resp = requests.post(url, headers=headers, json=payload, timeout=timeout)
                if resp.status_code == 404 and url != endpoints[-1]:
                    last_error = f"HTTP 404 at {url}"
                    break
                if resp.status_code == 400 and use_json_mode:
                    continue
                if resp.status_code >= 400:
                    raise APIError(f"API error ({resp.status_code}): {_extract_error_message(resp)}")

                body = resp.json()
                choices = body.get("choices") or []
                if not choices:
                    raise APIError("Server returned no choices.")
                content = choices[0].get("message", {}).get("content", "")
                if not content:
                    raise APIError("Model returned an empty response.")

                parsed = _extract_json_object(content)
                usage = body.get("usage") if isinstance(body.get("usage"), dict) else {}
                return parsed, usage
            except APIError:
                raise
            except requests.exceptions.Timeout:
                last_error = "Request timed out."
                break
            except requests.exceptions.ConnectionError:
                last_error = "Could not connect to the API server."
                break
            except Exception as exc:
                last_error = str(exc)
                break

    raise APIError(last_error or "Request failed.")


# ------------------------------------------------------------------
# Auto-Classify Custom Models via AI
# ------------------------------------------------------------------
def classify_models_with_ai(
    base_url: str,
    api_token: str,
    planner_model: str,
    models: List[Dict[str, Any]],
    provider_hint: str = "auto",
) -> List[Dict[str, str]]:
    if not models:
        raise APIError("No models to classify.")
    if not planner_model.strip():
        raise APIError("Please select a planner model in API Settings first.")

    system_prompt = """You are an AI model capability profiler.
Given a list of AI model names (and optional user notes), automatically classify each model into one of these exact capability tiers based on its real-world capabilities, reasoning power, and cost profile:
- "Fast & Efficient"
- "Balanced"
- "Frontier / Reasoning"
- "Coding Specialist"
- "Local / Free"

Return ONLY valid JSON with this exact schema:
{
  "models": [
    {
      "name": "exact model name from input",
      "auto_tier": "one of the 5 tiers above",
      "auto_capabilities": "Concise 1-sentence summary of its real strengths and ideal task types."
    }
  ]
}"""

    lines = []
    for m in models:
        note_part = f" (User note: {m.get('notes')})" if m.get("notes") else ""
        lines.append(f"- {m.get('name', '').strip()}{note_part}")
    user_prompt = "Classify these AI models:\n" + "\n".join(lines)

    parsed, _ = _call_llm_json(
        base_url=base_url,
        api_token=api_token,
        model=planner_model,
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        provider_hint=provider_hint,
        timeout=60,
    )
    items = parsed.get("models")
    if not isinstance(items, list):
        raise APIError("Model classification response did not contain a valid 'models' list.")
    return items


# ------------------------------------------------------------------
# Prompt Decomposition & Model Routing
# ------------------------------------------------------------------
def _build_decomposer_system_prompt(custom_models: List[Dict[str, Any]], output_language: str) -> str:
    models_lines = []
    for idx, m in enumerate(custom_models, start=1):
        name = m.get("name", "").strip()
        tier = m.get("auto_tier", "Balanced").strip()
        caps = m.get("auto_capabilities", "").strip()
        notes = m.get("notes", "").strip()
        extra = f" | Notes: {notes}" if notes else ""
        models_lines.append(f"{idx}. {name} | Auto-Tier: {tier} | Capabilities: {caps}{extra}")
    models_block = "\n".join(models_lines)

    if output_language == "English":
        lang_rule = (
            "MANDATORY OUTPUT LANGUAGE — ENGLISH ONLY: Even if the user's input prompt is written in Persian (Farsi) "
            "or any other language, you MUST translate and write EVERY JSON text field (`summary`, `estimated_savings_note`, "
            "`title`, `reason`, `expected_output`, and every task's Markdown `prompt`) strictly in English. "
            "Do NOT write Persian/Farsi or any other language in the output."
        )
    elif output_language == "Persian":
        lang_rule = (
            "MANDATORY OUTPUT LANGUAGE — PERSIAN (FARSI) ONLY: Even if the user's input prompt is written in English "
            "or any other language, you MUST write EVERY JSON text field (`summary`, `estimated_savings_note`, "
            "`title`, `reason`, `expected_output`, and every task's Markdown `prompt`) strictly in Persian (Farsi)."
        )
    else:
        lang_rule = (
            "OUTPUT LANGUAGE: Write EVERY JSON text field (`summary`, `estimated_savings_note`, `title`, `reason`, "
            "`expected_output`, and every task's Markdown `prompt`) in the exact same language as the user's input prompt."
        )

    return f"""You are PromptToTask — an expert AI Task Decomposition & Model Routing Engine.

Your mission is to save the user tokens and cost by breaking a broad request into the MINIMUM necessary sequential, self-contained tasks and routing each task to the most cost-effective capable model from the user's list.

STRICT RULES:
1. {lang_rule}
2. Single-Task Rule: If the user's request is simple, cohesive, or does not benefit from splitting, DO NOT artificially split it. Return exactly 1 task and set `"is_single_task": true`.
3. Model Selection: For every task, you MUST choose `recommended_model` strictly from the user's model list below (exact name). Use your knowledge of each model's real capabilities + its auto-tier to assign lightweight/routine work to fast/cheap/local models and reserve frontier models strictly for complex reasoning, architecture, or hard debugging.
4. Strict Markdown Task Prompts (NO FLUFF): Each task's `prompt` field MUST be formatted as clean, ready-to-paste **Markdown** with ZERO conversational filler, greetings, or meta-commentary (no "Sure!", no "Here is your prompt", no "Please help me..."). Use concise Markdown structure such as:
   - `## Objective`
   - `## Input` (if dependent on a previous step, include a clear placeholder like `[Paste output from Step 1 here]`)
   - `## Requirements` (bullet points)
   - `## Output Format`
5. Return ONLY a valid JSON object matching this exact schema (no text outside the JSON):

{{
  "summary": "1-2 sentence overview of the routing strategy",
  "is_single_task": false,
  "estimated_savings_note": "Brief note on how this split reduces token usage / cost",
  "tasks": [
    {{
      "step": 1,
      "title": "Short task title",
      "recommended_model": "Exact model name from user's list",
      "model_tier": "Capability tier of the chosen model",
      "reason": "Concise reason why this model fits this task",
      "depends_on": [],
      "expected_output": "Concrete deliverable from this step",
      "prompt": "## Objective\\n...\\n\\n## Requirements\\n- ...\\n\\n## Output Format\\n..."
    }}
  ]
}}

USER'S AVAILABLE MODELS (choose strictly from this list):
{models_block}
"""


def _wrap_user_prompt_with_language(user_prompt: str, output_language: str) -> str:
    clean = user_prompt.strip()
    if output_language == "English":
        return (
            "[STRICT INSTRUCTION: Write the ENTIRE JSON response — including summary, task titles, reasons, "
            "expected outputs, and every Markdown task prompt — in ENGLISH ONLY. Translate the user's request "
            "into English.]\n\n"
            f"USER REQUEST:\n{clean}"
        )
    if output_language == "Persian":
        return (
            "[STRICT INSTRUCTION: Write the ENTIRE JSON response — including summary, task titles, reasons, "
            "expected outputs, and every Markdown task prompt — in PERSIAN (FARSI) ONLY.]\n\n"
            f"USER REQUEST:\n{clean}"
        )
    return clean


def decompose_prompt(
    base_url: str,
    api_token: str,
    planner_model: str,
    user_prompt: str,
    custom_models: List[Dict[str, Any]],
    output_language: str = "Auto (Match Prompt)",
    provider_hint: str = "auto",
    timeout: int = 90,
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    if not planner_model.strip():
        raise APIError("No planner model is selected. Please select one in API Settings.")
    if not user_prompt.strip():
        raise APIError("Prompt is empty.")

    active_models = [m for m in custom_models if m.get("enabled", True) and m.get("name", "").strip()]
    if not active_models:
        raise APIError("At least one enabled model is required in 'My Models'.")

    system_prompt = _build_decomposer_system_prompt(active_models, output_language)
    wrapped_user_prompt = _wrap_user_prompt_with_language(user_prompt, output_language)
    parsed, usage = _call_llm_json(
        base_url=base_url,
        api_token=api_token,
        model=planner_model,
        system_prompt=system_prompt,
        user_prompt=wrapped_user_prompt,
        provider_hint=provider_hint,
        timeout=timeout,
    )

    tasks = parsed.get("tasks")
    if not isinstance(tasks, list) or not tasks:
        raise APIError("The planner model returned no tasks.")

    tier_lookup = {m.get("name", "").strip().lower(): m.get("auto_tier", "") for m in active_models}
    normalized_tasks = []
    for idx, t in enumerate(tasks, start=1):
        if not isinstance(t, dict):
            continue
        deps = t.get("depends_on", [])
        if not isinstance(deps, list):
            deps = []
        rec_model = str(t.get("recommended_model", "Unknown")).strip()
        model_tier = str(t.get("model_tier", "")).strip() or tier_lookup.get(rec_model.lower(), "")
        normalized_tasks.append(
            {
                "step": t.get("step", idx),
                "title": str(t.get("title", f"Task {idx}")).strip(),
                "recommended_model": rec_model,
                "model_tier": model_tier,
                "reason": str(t.get("reason", "")).strip(),
                "depends_on": deps,
                "expected_output": str(t.get("expected_output", "")).strip(),
                "prompt": str(t.get("prompt", "")).strip(),
            }
        )

    result = {
        "summary": str(parsed.get("summary", "")).strip(),
        "is_single_task": bool(parsed.get("is_single_task", len(normalized_tasks) == 1)),
        "estimated_savings_note": str(parsed.get("estimated_savings_note", "")).strip(),
        "tasks": normalized_tasks,
    }
    return result, usage

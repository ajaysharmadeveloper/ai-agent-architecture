"""Lesson 29 (copied from lesson 27), a local model through Ollama: no API key, nothing leaves your machine.

Needs Ollama running (https://ollama.com) and one model:
    ollama pull qwen3:8b

Standard library only, so there is nothing else to install.
Every call is counted, so evaluate.py can report how many model calls and tokens each design used.
"""
import json
import threading
import urllib.request

OLLAMA = "http://localhost:11434"
CHAT_MODEL = "qwen3:8b"

_lock = threading.Lock()
USAGE = {"calls": 0, "prompt_tokens": 0}


def reset_usage() -> None:
    with _lock:
        USAGE["calls"] = 0
        USAGE["prompt_tokens"] = 0


def _post(path: str, body: dict) -> dict:
    request = urllib.request.Request(
        OLLAMA + path, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(request, timeout=600) as response:
        return json.loads(response.read())


SAMPLING = {"temperature": 0, "seed": 7}  # lesson 29 runs at Ollama's default temperature (0.8), as lesson 28 did


def chat_messages(messages: list[dict], tools: list[dict] | None = None, json_schema: dict | None = None) -> dict:
    """One model turn over a conversation, with optional tools, or a JSON schema the reply must follow.
    Returns the assistant message."""
    body = {
        "model": CHAT_MODEL,
        "messages": messages,
        "stream": False,
        "think": False,
        "options": {**SAMPLING, "num_ctx": 16384},
    }
    if tools:
        body["tools"] = tools
    if json_schema:
        body["format"] = json_schema
    response = _post("/api/chat", body)
    with _lock:
        USAGE["calls"] += 1
        USAGE["prompt_tokens"] += response["prompt_eval_count"]
    return response["message"]

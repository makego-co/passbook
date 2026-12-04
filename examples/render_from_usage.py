"""Turn the usage object an API returns into a measured passbook block.

Every vendor's API reports exact token counts on each response. Sum them across
the requests in your session, map them onto the four fields, and render. Stdlib
only; no SDK needed to run this file.

    python3 examples/render_from_usage.py
"""
import json
import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).parent.parent / "skills" / "passbook" / "scripts" / "passbook.py"


def from_anthropic(u):
    # Anthropic reports cached tokens apart from input_tokens.
    return {"input": u["input_tokens"], "cache_write": u.get("cache_creation_input_tokens", 0),
            "cache_read": u.get("cache_read_input_tokens", 0), "output": u["output_tokens"]}


def from_openai(u):
    # OpenAI counts cached tokens inside input_tokens; reasoning is inside output_tokens.
    cached = (u.get("input_tokens_details") or {}).get("cached_tokens", 0)
    return {"input": u["input_tokens"] - cached, "cache_write": 0, "cache_read": cached,
            "output": u["output_tokens"]}


def from_google(u):
    # Gemini counts cached content inside promptTokenCount; thoughts are billed as output.
    cached = u.get("cachedContentTokenCount", 0)
    return {"input": u["promptTokenCount"] - cached + u.get("toolUsePromptTokenCount", 0), "cache_write": 0,
            "cache_read": cached, "output": u.get("candidatesTokenCount", 0) + u.get("thoughtsTokenCount", 0)}


def session(requests, mapper, vendor, window=None, turn=None):
    fields = [mapper(u) for u in requests]
    total = dict((k, sum(f[k] for f in fields)) for k in ("input", "cache_write", "cache_read", "output"))
    last = fields[-1]
    return {
        "turn": turn, "vendor": vendor,
        "basis": {"totals": "measured"},
        "context": {"used": sum(last.values()), "window": window},
        "turn_usage": {"in": last["input"] + last["cache_write"], "out": last["output"]},
        "session": dict(total, requests=len(fields)),
    }


if __name__ == "__main__":
    # Two OpenAI Responses API usage objects, as returned in response.usage.
    usage = [
        {"input_tokens": 12000, "input_tokens_details": {"cached_tokens": 0}, "output_tokens": 300},
        {"input_tokens": 16500, "input_tokens_details": {"cached_tokens": 11500}, "output_tokens": 350},
    ]
    data = session(usage, from_openai, "openai", window=1050000, turn=1)
    out = subprocess.run([sys.executable, str(SCRIPT), "render", "--json", "-"], input=json.dumps(data),
                         capture_output=True, text=True, check=True)
    print(out.stdout)

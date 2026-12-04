#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 MakeGo Co.
"""passbook.py - render the fixed passbook usage block.

Stdlib only, Python 3.10+. Two subcommands:

  render   draw the block from numbers you pass in (JSON and/or flags)
  log      read a session log from disk, then draw the block
           (Claude Code, OpenAI Codex CLI and Google Gemini CLI logs are understood)

The layout is a contract. See references/format-spec.md before changing it.
"""
from __future__ import annotations

import argparse
import glob
import hashlib
import json
import os
import re
import sys
from collections import OrderedDict
from decimal import ROUND_HALF_UP, Decimal

__version__ = "1.0.0"
FORMAT_VERSION = 2
TITLE = "PASSBOOK"
BAR_CELLS = 20
BLOCK_LINES = 16
ALERT_TOKENS = 1000000

# Weights are relative prices: base input = 1. Shares in the chart are shares of
# the weighted total, so they read as shares of cost rather than of raw tokens.
# Ratios as published by each vendor for its flagship tier, checked 2026-12-04.
# references/format-spec.md lists the source prices; --weights overrides them.
PROFILES = OrderedDict([
    ("anthropic", {"input": 1.0, "cache_read": 0.1, "cache_write": 2.0, "output": 5.0}),
    ("openai", {"input": 1.0, "cache_read": 0.1, "cache_write": 1.25, "output": 6.0}),
    ("google", {"input": 1.0, "cache_read": 0.1, "cache_write": 0.0, "output": 6.0}),
    ("flat", {"input": 1.0, "cache_read": 1.0, "cache_write": 1.0, "output": 1.0}),
])
DEFAULT_PROFILE = "anthropic"
SOURCE_PROFILE = {"claude": "anthropic", "codex": "openai", "gemini": "google"}
VENDOR_ALIASES = {"claude": "anthropic", "gpt": "openai", "chatgpt": "openai", "codex": "openai",
                  "gemini": "google", "raw": "flat", "tokens": "flat"}
WEIGHT_KEYS = ("input", "cache_read", "cache_write", "output")

GROUPS = [
    ("instructions", "instructions"),
    ("conversation", "conversation"),
    ("files_commands", "files+commands"),
    ("web_research", "web research"),
    ("connectors", "connectors"),
    ("subagents", "subagents"),
    ("other", "other"),
]
GROUP_KEYS = [k for k, _ in GROUPS]
GROUP_LABEL = dict(GROUPS)
ALIASES = {
    "claude_s_instructions": "instructions", "system": "instructions", "system_prompt": "instructions",
    "instructions_and_tools": "instructions", "the_conversation": "conversation", "chat": "conversation",
    "messages": "conversation", "files_commands": "files_commands", "files_and_commands": "files_commands",
    "files": "files_commands", "commands": "files_commands", "shell": "files_commands",
    "web_research": "web_research", "web": "web_research", "search": "web_research",
    "web_search": "web_research", "connectors": "connectors", "mcp": "connectors", "tools": "connectors",
    "subagents": "subagents", "agents": "subagents", "other": "other", "everything_else": "other",
}
TOTALS_BASES = ("measured", "transcript", "estimated", "n/a")
CHARSETS = {"ascii": ("#", "."), "unicode": ("▓", "░")}
NEXT = {
    "low": "nothing to change.",
    "watch": "plan a handoff; close this work item within a few turns.",
    "high": "close this session now and continue in a fresh one from your notes.",
    "n/a": "context size is unknown, so there is no verdict; take a reading when the surface exposes one.",
}
CAVEAT_TOTALS = {
    "measured": "Totals are metered by the surface.",
    "transcript": "Totals are read from the session log on disk, which some harnesses write incompletely.",
    "estimated": "Totals are estimates; this surface exposes no meter.",
    "n/a": "No totals are available on this surface.",
}
CAVEAT_SPLIT = {
    "measured": "The split between groups is as the surface reported it.",
    "transcript": "The split between groups is an estimate, because usage is metered per request and not per tool.",
    "estimated": "The split between groups is an estimate, because usage is metered per request and not per tool.",
    "n/a": "No split between groups is available.",
}

# Tool names by harness. A name no list knows counts as a connector in Codex and
# Gemini logs (their non-built-in tools are MCP servers) and as other in Claude logs.
CLAUDE_TOOLS = {
    "files_commands": {"Read", "Write", "Edit", "MultiEdit", "NotebookEdit", "NotebookRead", "Bash",
                       "BashOutput", "KillShell", "KillBash", "Glob", "Grep", "LS"},
    "web_research": {"WebSearch", "WebFetch"},
    "subagents": {"Agent", "Task"},
}
CODEX_TOOLS = {
    "files_commands": {"exec_command", "shell", "local_shell", "container.exec", "apply_patch", "read_file",
                       "write_file", "list_dir", "grep_files", "write_stdin", "view_image", "unified_exec"},
    "web_research": {"web_search", "web_fetch"},
    "subagents": {"spawn_agent", "send_input", "wait", "close_agent", "resume_agent"},
    "other": {"update_plan", "request_user_input"},
}
GEMINI_TOOLS = {
    "files_commands": {"read_file", "write_file", "replace", "edit", "run_shell_command", "list_directory",
                       "glob", "search_file_content", "grep", "read_many_files"},
    "web_research": {"google_web_search", "web_fetch"},
    "subagents": {"delegate_to_agent", "codebase_investigator"},
    "other": {"save_memory", "write_todos", "activate_skill"},
}
CODEX_INSTRUCTION_MARKERS = ("<environment_context>", "<user_instructions>", "<permissions", "# AGENTS.md",
                             "<INSTRUCTIONS>", "<developer_instructions>")
CLAUDE_USAGE_FIELDS = (("input", "input_tokens"), ("cache_write", "cache_creation_input_tokens"),
                       ("cache_read", "cache_read_input_tokens"), ("output", "output_tokens"))


# ---------- formatting ----------

def _fmt(x, places):
    q = Decimal(1).scaleb(-places)
    return str(Decimal(repr(float(x))).quantize(q, rounding=ROUND_HALF_UP))


def human(n):
    """Token count as text: 34, 9.4k, 410k, 1.47M. None prints n/a."""
    if n is None:
        return "n/a"
    n = float(n)
    if n < 1000:
        return _fmt(n, 0)
    if n < 9950:
        return _fmt(n / 1000.0, 1) + "k"
    if n < 999500:
        return _fmt(n / 1000.0, 0) + "k"
    return _fmt(n / 1000000.0, 2) + "M"


def approx(n):
    return "n/a" if n is None else "~" + human(n)


def bar(pct, charset="ascii"):
    """Twenty cells, one per 5 percent, rounded half up, clamped to 0..20."""
    full, empty = CHARSETS[charset]
    cells = 0 if pct is None else max(0, min(BAR_CELLS, int(float(pct) / 5.0 + 0.5)))
    return "[" + full * cells + empty * (BAR_CELLS - cells) + "]"


# ---------- weights ----------

def resolve_weights(spec=None, data=None, source=None):
    """Return (name, weights). spec: profile name, 'k=v,...' text, a dict, or None for auto."""
    if spec in (None, "", "auto"):
        d = data or {}
        spec = d.get("weights") or d.get("vendor") or SOURCE_PROFILE.get(source or "") or DEFAULT_PROFILE
    if isinstance(spec, dict):
        w = dict(PROFILES["flat"])
        w.update(dict((k, float(v)) for k, v in spec.items() if k in WEIGHT_KEYS))
        return "custom", w
    text = str(spec).strip().lower()
    text = VENDOR_ALIASES.get(text, text)
    if text in PROFILES:
        return text, dict(PROFILES[text])
    if "=" in text:
        w = dict(PROFILES["flat"])
        for part in filter(None, (p.strip() for p in text.split(","))):
            key, _, value = part.partition("=")
            key = key.strip().replace("-", "_")
            if key not in WEIGHT_KEYS:
                raise ValueError("unknown weight %r; use %s" % (key, ", ".join(WEIGHT_KEYS)))
            w[key] = float(value)
        return "custom", w
    raise ValueError("unknown weight profile %r; use %s, or input=..,cache_read=..,cache_write=..,output=.."
                     % (spec, ", ".join(PROFILES)))


def weighted_total(session, weights=None):
    w = weights or PROFILES[DEFAULT_PROFILE]
    return sum(w[k] * float(session.get(k) or 0) for k in WEIGHT_KEYS)


def _num(v):
    if v is None or v == "" or v == "n/a":
        return None
    return float(v)


def _group_key(name):
    key = re.sub(r"[^a-z0-9]+", "_", str(name).lower()).strip("_")
    if key in GROUP_KEYS:
        return key
    return ALIASES.get(key, "connectors")  # a named connector or tool counts as a connector


def largest_remainder(pcts):
    """Round shares to one decimal so the printed values add to exactly 100.0."""
    total = sum(pcts.values())
    if total <= 0:
        return dict((k, None) for k in pcts)
    tenths = dict((k, v / total * 1000.0) for k, v in pcts.items())
    floor = dict((k, int(v)) for k, v in tenths.items())
    short = 1000 - sum(floor.values())
    order = sorted(pcts, key=lambda k: (-(tenths[k] - floor[k]), GROUP_KEYS.index(k)))
    for k in order[:short]:
        floor[k] += 1
    return dict((k, floor[k] / 10.0) for k in pcts)


# ---------- model ----------

def normalize(data, alert=ALERT_TOKENS, weights=None):
    """Turn loose input into the fixed model that render_block prints."""
    d = data or {}
    ctx, tu, ses = d.get("context") or {}, d.get("turn_usage") or {}, d.get("session") or {}
    basis = dict(d.get("basis") or {})
    wname, w = resolve_weights(weights, d, d.get("source"))
    used, window = _num(ctx.get("used")), _num(ctx.get("window"))
    denom = window or float(alert)
    pct = None if used is None else used / denom * 100.0
    verdict = "n/a" if pct is None else ("low" if pct < 50 else ("watch" if pct <= 70 else "high"))
    fields = dict((k, _num(ses.get(k))) for k in WEIGHT_KEYS)
    if any(v is not None for v in fields.values()):
        weighted = weighted_total(fields, w)
    else:
        weighted = _num(ses.get("weighted"))
    groups = dict((k, None) for k in GROUP_KEYS)
    for name, value in (d.get("groups") or {}).items():
        v = _num(value)
        if v is None:
            continue
        key = _group_key(name)
        groups[key] = (groups[key] or 0.0) + v
    has_split = any(v is not None for v in groups.values())
    if has_split:
        groups = dict((k, (v or 0.0)) for k, v in groups.items())
    totals_basis = basis.get("totals") or ("estimated" if weighted is not None else "n/a")
    if totals_basis not in TOTALS_BASES:
        raise ValueError("basis.totals must be one of %s" % ", ".join(TOTALS_BASES))
    split_basis = basis.get("split") or ("estimated" if has_split else "n/a")
    if not has_split:
        split_basis = "n/a"
    return {
        "turn": d.get("turn"), "used": used, "denom": denom, "pct": pct, "verdict": verdict,
        "turn_in": _num(tu.get("in")), "turn_out": _num(tu.get("out")), "tools": _num(tu.get("tools")),
        "requests": _num(ses.get("requests")), "weighted": weighted, "fields": fields,
        "weights": {"name": wname, "values": w}, "groups": groups, "alert": float(alert),
        "basis": {"totals": totals_basis, "split": split_basis, "window": "known" if window else "alert"},
    }


# ---------- rendering ----------

def render_block(m, charset="ascii"):
    """The sixteen fixed lines."""
    f, b = m["fields"], m["basis"]
    pct = " n/a" if m["pct"] is None else (_fmt(m["pct"], 0) + "%").rjust(4)
    turn = "n/a" if m["turn"] is None else str(m["turn"])
    req = "n/a" if m["requests"] is None else _fmt(m["requests"], 0)
    tools = "n/a" if m["tools"] is None else _fmt(m["tools"], 0)
    lines = [
        "%s  turn %s  [%s]" % (TITLE, turn, b["totals"]),
        "context    %s  %s  %s / %s" % (bar(m["pct"], charset), pct, approx(m["used"]), human(m["denom"])),
        "risk       %s  (low <50 | watch 50-70 | high >70)" % m["verdict"],
        "this turn  in %s  out %s  tools %s" % (approx(m["turn_in"]), approx(m["turn_out"]), tools),
        "session    %s req  weighted %s  w=%s" % (req, approx(m["weighted"]), m["weights"]["name"]),
        "tokens     in %s  cache-w %s  cache-r %s  out %s" % (
            human(f["input"]), human(f["cache_write"]), human(f["cache_read"]), human(f["output"])),
        "",
        "where it went (% of weighted)",
    ]
    for key, label in GROUPS:
        v = m["groups"][key]
        shown = "  n/a " if v is None else (_fmt(v, 1) + "%").rjust(6)
        lines.append("%s%s  %s" % (label.ljust(16), bar(v, charset), shown))
    lines.append("basis      totals=%s split=%s window=%s" % (b["totals"], b["split"], b["window"]))
    assert len(lines) == BLOCK_LINES
    return [ln.rstrip() for ln in lines]


def top_groups(m, n=3):
    ranked = [(k, v) for k, v in m["groups"].items() if v is not None and v > 0]
    ranked.sort(key=lambda kv: (-kv[1], GROUP_KEYS.index(kv[0])))
    return ranked[:n]


def render_text(m):
    """The fixed text slots under the block. Only the <...> parts are free text."""
    lines = []
    ranked = top_groups(m)
    for key, value in ranked:
        lines.append("- **%s, %s%%:** <one sentence: what in this session drove it>" % (
            GROUP_LABEL[key], _fmt(value, 1)))
    if not ranked:
        lines.append("- **Split:** not available on this surface.")
    lines.append("- **Next:** " + NEXT[m["verdict"]])
    caveat = CAVEAT_TOTALS[m["basis"]["totals"]] + " " + CAVEAT_SPLIT[m["basis"]["split"]]
    if m["basis"]["window"] == "alert":
        caveat += " The window size is not exposed, so the bar is drawn against the %s alert line." % human(m["alert"])
    lines.append("- **Caveat:** " + caveat)
    return lines


def render_tag(m):
    """One-line form for logs and session records."""
    if m["used"] is None:
        return "[ctx n/a %s]" % m["basis"]["totals"]
    return "[ctx~%s/%s %s%% %s]" % (human(m["used"]), human(m["denom"]), _fmt(m["pct"], 0), m["basis"]["totals"])


def render(data, fmt="full", charset="ascii", alert=ALERT_TOKENS, weights=None):
    m = normalize(data, alert=alert, weights=weights)
    if fmt == "json":
        return json.dumps(m, indent=2, sort_keys=True)
    if fmt == "tag":
        return render_tag(m)
    block = "\n".join(render_block(m, charset))
    if fmt == "block":
        return block
    return "```text\n" + block + "\n```\n" + "\n".join(render_text(m))


# ---------- shared log helpers ----------

def _read_jsonl(path):
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except ValueError:
                continue
            if isinstance(obj, dict):
                yield obj


def _est(text):
    return (len(text) + 3) // 4


def _content_text(content):
    """Flatten message content of any of the three log shapes into text for sizing."""
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for blk in content:
            if isinstance(blk, str):
                parts.append(blk)
            elif isinstance(blk, dict) and blk.get("type") in ("text", "input_text", "output_text", "summary_text"):
                parts.append(str(blk.get("text", "")))
            elif isinstance(blk, dict) and set(blk) == {"text"}:
                parts.append(str(blk["text"]))
            elif isinstance(blk, dict) and blk.get("type") in ("image", "document", "input_image", "input_file"):
                parts.append("x" * 6000)  # flat allowance, about 1,500 tokens
            else:
                parts.append(json.dumps(blk, sort_keys=True))
        return "\n".join(parts)
    return json.dumps(content, sort_keys=True)


def classify_tool(name, harness="claude"):
    table = {"claude": CLAUDE_TOOLS, "codex": CODEX_TOOLS, "gemini": GEMINI_TOOLS}[harness]
    for group, names in table.items():
        if name in names:
            return group
    if name.startswith("mcp__") or name.startswith("mcp_") or "__" in name:
        return "connectors"
    return "other" if harness == "claude" else "connectors"


def _split(events, main, side_w, w, entry_weight, standing_tokens=None):
    """Estimate the split between groups.

    Each piece of content is charged once when it enters the context (at the output
    weight if the model wrote it, at entry_weight if it came in) and once more at the
    cache-read weight for every later request that re-reads it. Context on the first
    request beyond what the log shows is charged to instructions. Shares are scaled to
    the measured weighted total and rounded to add to 100.0.
    """
    n = len(main)
    if n == 0:
        return None
    score = dict((k, 0.0) for k in GROUP_KEYS)
    first_in = 0
    for group, tokens, slot, produced in events:
        if slot is None or slot >= n:
            continue
        if not produced and slot == 0:
            first_in += tokens
        create = w["output"] if produced else entry_weight
        score[group] += tokens * (create + w["cache_read"] * (n - 1 - slot))
    if standing_tokens is None:
        first = main[0]
        standing_tokens = max(0, first["input"] + first["cache_write"] + first["cache_read"] - first_in)
    score["instructions"] += standing_tokens * (entry_weight + w["cache_read"] * (n - 1))
    main_w = sum(weighted_total(r, w) for r in main)
    total_score = sum(score.values())
    if total_score <= 0 or (main_w + side_w) <= 0:
        return None
    amounts = dict((k, score[k] / total_score * main_w) for k in GROUP_KEYS)
    amounts["subagents"] += side_w
    return largest_remainder(amounts)


def _turn_usage(main, first_idx):
    this_turn = [r for r in main if r["idx"] >= first_idx]
    return {"in": sum(r["input"] + r["cache_write"] for r in this_turn),
            "out": sum(r["output"] for r in this_turn),
            "tools": sum(r["tools"] for r in this_turn)}


# ---------- Claude Code ----------

def find_claude(cwd=None):
    """(path, matched_cwd) for the newest Claude Code session log, or (None, False)."""
    root = os.path.expanduser(os.environ.get("CLAUDE_CONFIG_DIR") or "~/.claude")
    projects = os.path.join(root, "projects")
    enc = re.sub(r"[^A-Za-z0-9]", "-", os.path.abspath(cwd or os.getcwd()))
    here = glob.glob(os.path.join(projects, enc, "*.jsonl"))
    if here:
        return max(here, key=os.path.getmtime), True
    found = glob.glob(os.path.join(projects, "*", "*.jsonl"))
    return (max(found, key=os.path.getmtime), False) if found else (None, False)


def parse_claude(path, weights=None):
    """Read one Claude Code session log (plus its subagent files) into render() input."""
    w = weights or PROFILES["anthropic"]
    reqs = OrderedDict()
    events = []          # (group, est_tokens, request_slot, produced_by_model)
    tool_group, seen = {}, set()
    state = {"main": 0, "turn": 0, "turn_first": 0}

    def take_usage(obj, msg, side):
        usage = msg.get("usage")
        if not isinstance(usage, dict):
            return None
        key = msg.get("id") or obj.get("requestId") or obj.get("uuid") or "line-%d" % len(reqs)
        rec = reqs.get(key)
        if rec is None:
            rec = {"side": side, "tools": 0, "idx": None, "input": 0, "cache_write": 0, "cache_read": 0, "output": 0}
            if not side:
                rec["idx"] = state["main"]
                state["main"] += 1
            reqs[key] = rec
        for k, field in CLAUDE_USAGE_FIELDS:  # one request is logged on several lines; keep the largest values
            rec[k] = max(rec[k], int(usage.get(field) or 0))
        return key, rec

    for obj in _read_jsonl(path):
        msg = obj.get("message")
        if not isinstance(msg, dict):
            continue
        side = obj.get("isSidechain") is True
        kind = obj.get("type")
        if kind == "assistant":
            got = take_usage(obj, msg, side)
            if got is None or side:
                continue
            key, rec = got
            for blk in msg.get("content") or []:
                if not isinstance(blk, dict):
                    continue
                btype = blk.get("type")
                if btype in ("text", "thinking", "redacted_thinking"):
                    text = str(blk.get("text") or blk.get("thinking") or "")
                    sig = (key, btype, len(text), text[:120])
                    if sig in seen:
                        continue
                    seen.add(sig)
                    events.append(("conversation", _est(text), rec["idx"], True))
                elif btype == "tool_use":
                    sig = (key, "tool_use", blk.get("id"))
                    if sig in seen:
                        continue
                    seen.add(sig)
                    group = classify_tool(str(blk.get("name") or ""), "claude")
                    tool_group[blk.get("id")] = group
                    rec["tools"] += 1
                    events.append((group, _est(json.dumps(blk.get("input"), sort_keys=True)), rec["idx"], True))
        elif kind == "user" and not side:
            content = msg.get("content")
            blocks = [{"type": "text", "text": content}] if isinstance(content, str) else (content or [])
            real = False
            for blk in blocks:
                if not isinstance(blk, dict):
                    continue
                if blk.get("type") == "tool_result":
                    group = tool_group.get(blk.get("tool_use_id"), "other")
                    events.append((group, _est(_content_text(blk.get("content"))), state["main"], False))
                else:
                    events.append(("conversation", _est(_content_text([blk])), state["main"], False))
                    real = True
            if real and not obj.get("isMeta"):
                state["turn"] += 1
                state["turn_first"] = state["main"]

    for sub in sorted(glob.glob(os.path.join(os.path.splitext(path)[0], "subagents", "*.jsonl"))):
        for obj in _read_jsonl(sub):
            msg = obj.get("message")
            if isinstance(msg, dict) and obj.get("type") == "assistant":
                take_usage(obj, msg, True)

    main = [r for r in reqs.values() if not r["side"]]
    side = [r for r in reqs.values() if r["side"]]
    session = dict((k, sum(r[k] for r in reqs.values())) for k in WEIGHT_KEYS)
    session["requests"] = len(reqs)
    data = {"source": "claude", "basis": {"totals": "transcript"}, "session": session,
            "turn": state["turn"] or None}
    if not main:
        return data
    last = main[-1]
    data["context"] = {"used": last["input"] + last["cache_write"] + last["cache_read"] + last["output"]}
    data["turn_usage"] = _turn_usage(main, state["turn_first"])
    groups = _split(events, main, sum(weighted_total(r, w) for r in side), w, entry_weight=w["cache_write"])
    if groups:
        data["groups"] = groups
        data["basis"]["split"] = "estimated"
    return data


# ---------- OpenAI Codex CLI ----------

def _codex_home():
    return os.path.expanduser(os.environ.get("CODEX_HOME") or "~/.codex")


def _codex_cwd(path):
    for obj in _read_jsonl(path):
        if obj.get("type") == "session_meta":
            return (obj.get("payload") or {}).get("cwd")
        return None
    return None


def find_codex(cwd=None):
    """(path, matched_cwd) for the newest Codex rollout, preferring one started in cwd."""
    found = glob.glob(os.path.join(_codex_home(), "sessions", "**", "rollout-*.jsonl"), recursive=True)
    if not found:
        return None, False
    found.sort(key=os.path.getmtime, reverse=True)
    want = os.path.abspath(cwd or os.getcwd())
    for path in found[:50]:
        got = _codex_cwd(path)
        if got and os.path.abspath(got) == want:
            return path, True
    return found[0], False


def _codex_usage(u):
    """Map Codex TokenUsage onto the four fields. input_tokens includes cached input."""
    u = u or {}
    cached = int(u.get("cached_input_tokens") or 0)
    return {"input": max(0, int(u.get("input_tokens") or 0) - cached),
            "cache_read": cached,
            "cache_write": int(u.get("cache_write_input_tokens") or 0),
            "output": int(u.get("output_tokens") or 0)}


def parse_codex(path, weights=None):
    """Read one Codex CLI rollout (~/.codex/sessions/.../rollout-*.jsonl) into render() input."""
    w = weights or PROFILES["openai"]
    lines = list(_read_jsonl(path))
    use_records = any(o.get("type") == "token_usage_record" for o in lines)
    has_user_events = any(o.get("type") == "event_msg" and (o.get("payload") or {}).get("type") == "user_message"
                          for o in lines)
    main, events, call_group, seen_ids = [], [], {}, set()
    state = {"turn": 0, "turn_first": 0, "tools": 0, "prev_total": None, "total": None,
             "ctx": None, "window": None}

    def close_request(usage):
        rec = dict(_codex_usage(usage), idx=len(main), tools=state["tools"])
        state["tools"] = 0
        main.append(rec)

    def tool(name, args_text, call_id, group=None):
        group = group or classify_tool(name, "codex")
        if call_id:
            call_group[call_id] = group
        state["tools"] += 1
        events.append((group, _est(args_text), len(main), True))

    for obj in lines:
        kind, p = obj.get("type"), obj.get("payload") or {}
        if kind == "response_item":
            ptype = p.get("type")
            if ptype == "message":
                text = _content_text(p.get("content"))
                role = p.get("role")
                if role == "assistant":
                    events.append(("conversation", _est(text), len(main), True))
                elif role in ("developer", "system") or text.lstrip().startswith(CODEX_INSTRUCTION_MARKERS):
                    events.append(("instructions", _est(text), len(main), False))
                else:
                    events.append(("conversation", _est(text), len(main), False))
                    if not has_user_events:
                        state["turn"] += 1
                        state["turn_first"] = len(main)
            elif ptype == "reasoning":
                events.append(("conversation", _est(_content_text(p.get("summary"))), len(main), True))
            elif ptype in ("function_call", "custom_tool_call"):
                args = p.get("arguments") if p.get("arguments") is not None else p.get("input")
                tool(str(p.get("name") or ""), args if isinstance(args, str) else json.dumps(args), p.get("call_id"))
            elif ptype == "local_shell_call":
                tool("local_shell", json.dumps(p.get("action"), sort_keys=True), p.get("call_id"), "files_commands")
            elif ptype == "web_search_call":
                tool("web_search", json.dumps(p.get("action"), sort_keys=True), p.get("call_id") or p.get("id"),
                     "web_research")
            elif ptype in ("function_call_output", "custom_tool_call_output", "local_shell_call_output"):
                out = p.get("output")
                text = out if isinstance(out, str) else _content_text(out)
                events.append((call_group.get(p.get("call_id"), "other"), _est(text), len(main), False))
        elif kind == "event_msg":
            ptype = p.get("type")
            if ptype == "user_message":
                state["turn"] += 1
                state["turn_first"] = len(main)
            elif ptype == "token_count":
                info = p.get("info")
                if not isinstance(info, dict):
                    continue
                if info.get("model_context_window"):
                    state["window"] = int(info["model_context_window"])
                total, last = info.get("total_token_usage"), info.get("last_token_usage")
                if isinstance(last, dict) and last.get("total_tokens"):
                    state["ctx"] = int(last["total_tokens"])
                if isinstance(total, dict):
                    state["total"] = total
                if use_records or not isinstance(last, dict) or total == state["prev_total"]:
                    continue  # duplicate emission, or per-request records carry the usage
                state["prev_total"] = total
                close_request(last)
        elif kind == "token_usage_record":
            rid = p.get("response_id")
            if rid in seen_ids:
                continue
            seen_ids.add(rid)
            close_request(p.get("usage"))

    if state["total"]:
        session = _codex_usage(state["total"])
    else:
        session = dict((k, sum(r[k] for r in main)) for k in WEIGHT_KEYS)
    session["requests"] = len(main)
    data = {"source": "codex", "basis": {"totals": "transcript"}, "session": session,
            "turn": state["turn"] or None}
    if not main:
        return data
    last = main[-1]
    used = state["ctx"] or (last["input"] + last["cache_write"] + last["cache_read"] + last["output"])
    data["context"] = {"used": used, "window": state["window"]}
    data["turn_usage"] = _turn_usage(main, state["turn_first"])
    groups = _split(events, main, 0.0, w, entry_weight=w["input"])
    if groups:
        data["groups"] = groups
        data["basis"]["split"] = "estimated"
    return data


# ---------- Google Gemini CLI ----------

def _gemini_root():
    return os.path.expanduser("~/.gemini")


def find_gemini(cwd=None):
    """(path, matched_cwd) for the newest Gemini CLI session under ~/.gemini/tmp/<project_hash>/chats/."""
    tmp = os.path.join(_gemini_root(), "tmp")
    want = hashlib.sha256(os.path.abspath(cwd or os.getcwd()).encode("utf-8")).hexdigest()
    pattern = ("session-*.json", "session-*.jsonl")
    here = [p for pat in pattern for p in glob.glob(os.path.join(tmp, want, "chats", pat))]
    if here:
        return max(here, key=os.path.getmtime), True
    found = [p for pat in pattern for p in glob.glob(os.path.join(tmp, "*", "chats", pat))]
    return (max(found, key=os.path.getmtime), False) if found else (None, False)


def _gemini_messages(path):
    """Messages from a legacy .json session or a .jsonl one (metadata line, then messages)."""
    if path.endswith(".json"):
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            doc = json.load(fh)
        return [m for m in (doc.get("messages") or []) if isinstance(m, dict)]
    order, latest = [], {}
    for obj in _read_jsonl(path):
        if "$set" in obj or "type" not in obj:
            continue  # metadata line or metadata update
        key = obj.get("id") or "line-%d" % len(order)
        if key not in latest:
            order.append(key)
        latest[key] = obj  # a message rewritten later replaces the earlier copy
    return [latest[k] for k in order]


def parse_gemini(path, weights=None):
    """Read one Gemini CLI session (~/.gemini/tmp/<hash>/chats/session-*.json[l]) into render() input."""
    w = weights or PROFILES["google"]
    main, events = [], []
    state = {"turn": 0, "turn_first": 0, "ctx": None}
    for msg in _gemini_messages(path):
        mtype = msg.get("type")
        if mtype == "user":
            events.append(("conversation", _est(_content_text(msg.get("content"))), len(main), False))
            state["turn"] += 1
            state["turn_first"] = len(main)
            continue
        if mtype != "gemini":
            continue
        tokens = msg.get("tokens") if isinstance(msg.get("tokens"), dict) else None
        idx = len(main)
        events.append(("conversation", _est(_content_text(msg.get("content"))), idx, True))
        for th in msg.get("thoughts") or []:
            if isinstance(th, dict):
                events.append(("conversation", _est(str(th.get("subject", "")) + str(th.get("description", ""))),
                               idx, True))
        calls = [c for c in (msg.get("toolCalls") or []) if isinstance(c, dict)]
        for call in calls:
            group = classify_tool(str(call.get("name") or ""), "gemini")
            events.append((group, _est(json.dumps(call.get("args"), sort_keys=True)), idx, True))
            result = call.get("result")
            if result is not None:  # the result is read by the next request
                text = result if isinstance(result, str) else json.dumps(result, sort_keys=True)
                events.append((group, _est(text), idx + 1, False))
        if tokens is None:
            continue
        cached = int(tokens.get("cached") or 0)
        rec = {"idx": idx, "tools": len(calls),
               "input": max(0, int(tokens.get("input") or 0) - cached) + int(tokens.get("tool") or 0),
               "cache_read": cached, "cache_write": 0,
               "output": int(tokens.get("output") or 0) + int(tokens.get("thoughts") or 0)}
        main.append(rec)
        state["ctx"] = int(tokens.get("total") or 0) or None
    session = dict((k, sum(r[k] for r in main)) for k in WEIGHT_KEYS)
    session["requests"] = len(main)
    data = {"source": "gemini", "basis": {"totals": "transcript"}, "session": session,
            "turn": state["turn"] or None}
    if not main:
        return data
    last = main[-1]
    data["context"] = {"used": state["ctx"] or (last["input"] + last["cache_read"] + last["output"])}
    data["turn_usage"] = _turn_usage(main, state["turn_first"])
    groups = _split(events, main, 0.0, w, entry_weight=w["input"])
    if groups:
        data["groups"] = groups
        data["basis"]["split"] = "estimated"
    return data


# ---------- source selection ----------

FINDERS = OrderedDict([("claude", find_claude), ("codex", find_codex), ("gemini", find_gemini)])
PARSERS = {"claude": parse_claude, "codex": parse_codex, "gemini": parse_gemini}


def sniff(path):
    """Guess which harness wrote a log file from its first records."""
    if path.endswith(".json"):
        return "gemini"
    for i, obj in enumerate(_read_jsonl(path)):
        kind = obj.get("type")
        if kind in ("session_meta", "response_item", "event_msg", "turn_context", "token_usage_record"):
            return "codex"
        if kind in ("assistant", "user", "summary") and ("message" in obj or "sessionId" in obj):
            return "claude"
        if kind in ("gemini", "info") or "projectHash" in obj or "startTime" in obj:
            return "gemini"
        if i > 20:
            break
    return "claude"


def find_log(source="auto", explicit=None, cwd=None):
    """(source, path) of the log to read. auto takes the newest log started in this
    directory across harnesses, since the harness running now is the one writing."""
    if explicit:
        if source == "auto" and os.path.isfile(explicit):
            source = sniff(explicit)
        return source, explicit
    names = list(FINDERS) if source == "auto" else [source]
    hits = []
    for name in names:
        path, matched = FINDERS[name](cwd)
        if path:
            hits.append((matched, os.path.getmtime(path), name, path))
    if not hits:
        return None, None
    hits.sort(reverse=True)
    return hits[0][2], hits[0][3]


def parse_log(path, source=None, weights=None):
    source = source or sniff(path)
    return PARSERS[source](path, weights)


# ---------- CLI ----------

def _parse_groups(text):
    out = {}
    for part in filter(None, (p.strip() for p in (text or "").split(","))):
        name, _, value = part.partition("=")
        out[name.strip()] = float(value)
    return out


def _load_json(path):
    if not path:
        return {}
    raw = sys.stdin.read() if path == "-" else open(path, "r", encoding="utf-8").read()
    return json.loads(raw)


def _apply_flags(data, a):
    def put(section, key, value):
        if value is not None:
            data.setdefault(section, {})[key] = value
    if a.turn is not None:
        data["turn"] = a.turn
    put("context", "used", a.ctx)
    put("context", "window", a.window)
    put("turn_usage", "in", a.turn_in)
    put("turn_usage", "out", a.turn_out)
    put("turn_usage", "tools", a.tools)
    for key in ("requests", "input", "cache_write", "cache_read", "output"):
        put("session", key, getattr(a, key))
    put("basis", "totals", a.totals_basis)
    put("basis", "split", a.split_basis)
    if a.groups:
        data["groups"] = _parse_groups(a.groups)
    return data


def build_parser():
    p = argparse.ArgumentParser(prog="passbook.py", description="Render the fixed passbook usage block.")
    p.add_argument("--version", action="version", version="%(prog)s " + __version__)
    sub = p.add_subparsers(dest="cmd")
    for name in ("render", "log", "transcript"):
        s = sub.add_parser(name, help={"render": "draw the block from numbers you have",
                                       "log": "read a session log from disk",
                                       "transcript": "alias of log"}[name])
        s.add_argument("--format", choices=("full", "block", "tag", "json"), default="full")
        s.add_argument("--charset", choices=sorted(CHARSETS), default="ascii")
        s.add_argument("--weights", default="auto",
                       help="anthropic, openai, google, flat, or input=..,cache_read=..,cache_write=..,output=..")
        s.add_argument("--alert", type=float, default=ALERT_TOKENS, help="alert line used when the window is unknown")
        s.add_argument("--window", type=float, help="context window in tokens, when the surface exposes it")
        s.add_argument("--turn", type=int)
        s.add_argument("--ctx", type=float, help="tokens in context now")
        s.add_argument("--turn-in", dest="turn_in", type=float)
        s.add_argument("--turn-out", dest="turn_out", type=float)
        s.add_argument("--tools", type=float)
        s.add_argument("--requests", type=float)
        s.add_argument("--input", type=float)
        s.add_argument("--cache-write", dest="cache_write", type=float)
        s.add_argument("--cache-read", dest="cache_read", type=float)
        s.add_argument("--output", type=float)
        s.add_argument("--groups", help="name=pct pairs, comma separated")
        s.add_argument("--totals-basis", dest="totals_basis", choices=TOTALS_BASES)
        s.add_argument("--split-basis", dest="split_basis", choices=TOTALS_BASES)
        if name == "render":
            s.add_argument("--json", help="path to a JSON input file, or - for stdin")
        else:
            s.add_argument("--source", choices=("auto",) + tuple(FINDERS), default="auto",
                           help="which harness wrote the log; auto picks the newest log for this directory")
            s.add_argument("--file", "--transcript", dest="file", help="path to a session log; default: found on disk")
    return p


def main(argv=None):
    parser = build_parser()
    a = parser.parse_args(argv)
    if a.cmd is None:
        parser.print_help()
        return 2
    try:
        if a.cmd in ("log", "transcript"):
            source, path = find_log(a.source, a.file)
            if not path or not os.path.exists(path):
                sys.stderr.write("passbook: no session log found; use render with your own numbers instead\n")
                return 1
            sys.stderr.write("passbook: %s log %s\n" % (source, path))
            _, w = resolve_weights(a.weights, None, source)
            data = parse_log(path, source, w)  # the split is weighted the same way as the totals
        else:
            data = _load_json(a.json)
        out = render(_apply_flags(data, a), fmt=a.format, charset=a.charset, alert=a.alert, weights=a.weights)
    except ValueError as exc:
        sys.stderr.write("passbook: %s\n" % exc)
        return 2
    sys.stdout.write(out + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())

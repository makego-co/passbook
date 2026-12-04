"""Write the synthetic Codex and Gemini CLI session logs used by the tests.

These files follow the record shapes the two harnesses document and write
(Codex: ~/.codex/sessions/YYYY/MM/DD/rollout-*.jsonl; Gemini CLI:
~/.gemini/tmp/<project_hash>/chats/session-*.json and .jsonl). They are built
by hand so the expected numbers can be checked by eye. They are not captures
of live sessions. Run from the repository root:

    python3 tests/fixtures/make_synthetic.py
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
TS = "2026-12-04T10:%02d:00.000Z"


def text(label, n):
    """Filler text of exactly n characters, so token estimates are predictable."""
    base = (label + " ") * (n // (len(label) + 1) + 1)
    return base[:n]


def codex():
    out, t = [], [0]

    def rec(kind, payload):
        t[0] += 1
        out.append({"timestamp": TS % t[0], "type": kind, "payload": payload})

    def usage(inp, cached, outp, reasoning=0):
        return {"input_tokens": inp, "cached_input_tokens": cached, "cache_write_input_tokens": 0,
                "output_tokens": outp, "reasoning_output_tokens": reasoning, "total_tokens": inp + outp}

    def count(total, last, window=400000):
        rec("event_msg", {"type": "token_count",
                          "info": {"total_token_usage": usage(*total), "last_token_usage": usage(*last),
                                   "model_context_window": window},
                          "rate_limits": {"primary": {"used_percent": 4.0, "window_minutes": 300}}})

    def msg(role, body):
        kind = "output_text" if role == "assistant" else "input_text"
        rec("response_item", {"type": "message", "role": role, "content": [{"type": kind, "text": body}]})

    def call(name, args, cid, custom=False):
        if custom:
            rec("response_item", {"type": "custom_tool_call", "name": name, "input": args, "call_id": cid})
        else:
            rec("response_item", {"type": "function_call", "name": name, "arguments": json.dumps(args), "call_id": cid})

    def result(cid, body, custom=False):
        rec("response_item", {"type": "custom_tool_call_output" if custom else "function_call_output",
                              "call_id": cid, "output": body})

    rec("session_meta", {"id": "0193a1b2-0000-7000-8000-000000000001", "cwd": "/work/demo",
                         "originator": "codex_cli_rs", "cli_version": "0.160.0", "model_provider": "openai"})
    rec("turn_context", {"model": "gpt-5.5", "approval_policy": "on-request", "cwd": "/work/demo"})
    msg("developer", "<permissions instructions>" + text("sandbox policy", 2000))
    msg("user", "<user_instructions>\n# AGENTS.md\n" + text("project rules", 3000))
    msg("user", "<environment_context>" + text("cwd shell", 400))
    rec("event_msg", {"type": "user_message", "message": "Fix the failing test in parser.py"})
    msg("user", "Fix the failing test in parser.py")
    rec("event_msg", {"type": "token_count", "info": None, "rate_limits": None})
    rec("response_item", {"type": "reasoning", "summary": [{"type": "summary_text", "text": "Run the tests first."}],
                          "encrypted_content": "gAAAA"})
    call("exec_command", {"cmd": "pytest -q", "workdir": "/work/demo"}, "c1")
    count((12000, 0, 300, 120), (12000, 0, 300, 120))
    result("c1", text("FAILED tests/test_parser.py", 4000))
    call("exec_command", {"cmd": "sed -n 1,200p parser.py"}, "c2")
    count((28500, 11500, 650), (16500, 11500, 350))
    count((28500, 11500, 650), (16500, 11500, 350))  # duplicate emission: must not count twice
    result("c2", text("def parse", 6000))
    call("apply_patch", "*** Begin Patch\n" + text("patch", 1600) + "\n*** End Patch", "c3", custom=True)
    count((47000, 28000, 1500), (18500, 16500, 850))
    result("c3", "Success. Updated 1 file.", custom=True)
    rec("response_item", {"type": "web_search_call", "id": "ws1", "status": "completed",
                          "action": {"type": "search", "query": "pytest monkeypatch env var"}})
    call("docs__search", {"query": "parser config"}, "c4")
    count((66800, 46000, 1800), (19800, 18000, 300))
    result("c4", text("docs result", 3000))
    msg("assistant", "Fixed: the parser now reads the env var after monkeypatch. " + text("detail", 400))
    count((87500, 64000, 2100), (20700, 18000, 300))
    rec("event_msg", {"type": "user_message", "message": "Now run the full suite"})
    msg("user", "Now run the full suite")
    call("exec_command", {"cmd": "pytest"}, "c5")
    count((109000, 82500, 2250), (21500, 18500, 150))
    result("c5", text("passed", 2000))
    call("spawn_agent", {"task": "review the diff"}, "c6")
    count((131500, 101500, 2450), (22500, 19000, 200))
    result("c6", "Review: looks good.")
    msg("assistant", "All 212 tests pass.")
    count((154700, 121000, 2700), (23200, 19500, 250))
    with open(os.path.join(HERE, "codex-rollout.jsonl"), "w", encoding="utf-8") as fh:
        for o in out:
            fh.write(json.dumps(o) + "\n")


def gemini():
    t = [0]

    def ts():
        t[0] += 1
        return TS % t[0]

    def tokens(inp, outp, cached, thoughts, tool=0):
        return {"input": inp, "output": outp, "cached": cached, "thoughts": thoughts, "tool": tool,
                "total": inp + outp + thoughts + tool}

    def tcall(cid, name, args, result):
        return {"id": cid, "name": name, "args": args, "status": "success", "timestamp": ts(),
                "result": [{"functionResponse": {"id": cid, "name": name, "response": {"output": result}}}]}

    msgs = [
        {"id": "u1", "timestamp": ts(), "type": "user",
         "content": "Summarize the README and check the latest release notes"},
        {"id": "g1", "timestamp": ts(), "type": "gemini", "content": "", "model": "gemini-3.1-pro",
         "thoughts": [{"subject": "Planning", "description": "Read the README first.", "timestamp": ts()}],
         "toolCalls": [tcall("t1", "read_file", {"absolute_path": "/work/demo/README.md"}, text("readme", 5000))],
         "tokens": tokens(9000, 40, 0, 120)},
        {"id": "g2", "timestamp": ts(), "type": "gemini", "content": "", "model": "gemini-3.1-pro",
         "toolCalls": [tcall("t2", "google_web_search", {"query": "demo latest release"}, text("search", 3000))],
         "tokens": tokens(10400, 30, 8000, 80)},
        {"id": "g3", "timestamp": ts(), "type": "gemini", "content": "", "model": "gemini-3.1-pro",
         "toolCalls": [tcall("t3", "github__get_release", {"repo": "demo/demo"}, text("release", 2500))],
         "tokens": tokens(11300, 35, 10000, 60)},
        {"id": "g4", "timestamp": ts(), "type": "gemini", "model": "gemini-3.1-pro",
         "content": "Here is the summary. " + text("summary", 1500), "tokens": tokens(12000, 420, 11000, 150)},
        {"id": "u2", "timestamp": ts(), "type": "user", "content": "Thanks. Save that as notes.md"},
        {"id": "g5", "timestamp": ts(), "type": "gemini", "content": "", "model": "gemini-3.1-pro",
         "toolCalls": [tcall("t4", "write_file", {"file_path": "/work/demo/notes.md", "content": text("notes", 1500)},
                             "Successfully wrote notes.md")],
         "tokens": tokens(12700, 400, 12000, 50)},
        {"id": "i1", "timestamp": ts(), "type": "info", "content": "Checkpoint saved."},
        {"id": "g6", "timestamp": ts(), "type": "gemini", "content": "Saved.", "model": "gemini-3.1-pro",
         "tokens": tokens(13150, 5, 12500, 0)},
    ]
    meta = {"sessionId": "6577c6cc-dfe2-42f1-a861-ff475f3dc692",
            "projectHash": "7bf1664fd227f3ccca27efcaffc3225990adc35edcf3ffcb8c5b2624c3749ced",
            "startTime": TS % 0, "lastUpdated": TS % t[0]}
    with open(os.path.join(HERE, "gemini-session.json"), "w", encoding="utf-8") as fh:
        json.dump(dict(meta, messages=msgs), fh, indent=2)
    with open(os.path.join(HERE, "gemini-session.jsonl"), "w", encoding="utf-8") as fh:
        fh.write(json.dumps(meta) + "\n")
        for m in msgs:
            if m["id"] == "g6":  # streamed first, rewritten when complete: the later copy wins
                fh.write(json.dumps(dict(m, content="Sav", tokens=tokens(13150, 2, 12500, 0))) + "\n")
                fh.write(json.dumps({"$set": {"lastUpdated": TS % t[0]}}) + "\n")
            fh.write(json.dumps(m) + "\n")


if __name__ == "__main__":
    codex()
    gemini()

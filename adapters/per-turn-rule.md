# Per-turn rule

One line in the file your agent reads at the start of every session turns passbook into a time series. Pick the file your harness reads:

| Harness | File |
|---|---|
| OpenAI Codex, GitHub Copilot, Cursor, Mistral Vibe and most others | `AGENTS.md` at the repository root |
| Claude Code | `CLAUDE.md` (or `~/.claude/CLAUDE.md` for every project) |
| Google Gemini CLI | `GEMINI.md` (or `~/.gemini/GEMINI.md` for every project) |
| Chat apps | Project instructions or custom instructions |

The line:

```text
At the end of every turn, run the passbook skill and print its block. Put its one-line tag in your session log entry for the turn.
```

For one line per turn instead of the whole block:

```bash
python3 <skill folder>/scripts/passbook.py log --format tag    # [ctx~372k/1.00M 37% transcript]
```

At session close, run it once more after the last piece of work. That block is the session's closing figure.

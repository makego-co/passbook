# Format specification (format version 2)

This file is the contract for the block and the text under it. `scripts/passbook.py` implements it and the tests in the repository hold it in place. A change to any line, label or rule here is a breaking change.

Format 2 descends from explain-usage format 1. It changes two lines: line 1 opens with `PASSBOOK`, and line 5 ends with the weight profile (`w=<profile>`). The transcript caveat is worded for any harness. Everything else is unchanged, so a reader of format 1 can read format 2.

## The block

Sixteen lines, at most 60 columns, 7-bit ASCII in the default charset.

| # | Line | Rule |
|---|---|---|
| 1 | `PASSBOOK  turn <n>  [<basis>]` | `<n>` counts the user's messages so far. `<basis>` is the totals basis. |
| 2 | `context    <bar>  <pct>%  ~<used> / <limit>` | `<used>` is tokens in context now. `<limit>` is the window when known, else the alert line (1,000,000). `<pct>` is right-aligned in four columns. |
| 3 | `risk       <verdict>  (low <50 \| watch 50-70 \| high >70)` | `low` under 50, `watch` from 50 to 70 inclusive, `high` above 70, `n/a` with no context figure. |
| 4 | `this turn  in ~<n>  out ~<n>  tools <n>` | `in` is new input this turn (plain input plus cache write, cache reads excluded). `out` is output. `tools` is tool calls. |
| 5 | `session    <n> req  weighted ~<n>  w=<profile>` | Requests and weighted tokens for the whole session, subagents included, and the weight profile used. |
| 6 | `tokens     in <n>  cache-w <n>  cache-r <n>  out <n>` | The four raw session totals. |
| 7 | (empty) | |
| 8 | `where it went (% of weighted)` | Fixed text. |
| 9-15 | `<label padded to 16><bar>  <share>%` | Seven rows in fixed order: instructions, conversation, files+commands, web research, connectors, subagents, other. Share is right-aligned in six columns with one decimal. |
| 16 | `basis      totals=<basis> split=<basis> window=<known\|alert>` | Where each part of the block came from. |

Labels in lines 2 to 6 and 16 are padded to eleven columns.

### Bars

`[` + twenty cells + `]`. Filled cells are `#`, empty cells are `.`. Cells filled = `floor(pct / 5 + 0.5)`, clamped to 0..20. A value of `n/a` draws twenty empty cells.

The `unicode` charset swaps `#` for U+2593 and `.` for U+2591 and changes nothing else. Use it only where every reader's surface is known to render those glyphs at fixed width.

### Numbers

| Range | Printed as | Example |
|---|---|---|
| under 1,000 | whole number | `34` |
| 1,000 to 9,949 | one decimal, `k` | `9.4k` |
| 9,950 to 999,499 | whole, `k` | `283k` |
| 999,500 and up | two decimals, `M` | `1.47M` |

Rounding is half up everywhere. Estimated or rounded quantities carry `~`. Unknown values print `n/a`.

### The four token fields

| Field | Anthropic usage | OpenAI usage | Google usage |
|---|---|---|---|
| `in` (plain input) | `input_tokens` | `input_tokens - cached_input_tokens` | input (prompt) minus cached, plus tool-use prompt tokens |
| `cache-w` | `cache_creation_input_tokens` | `cache_write_input_tokens`, 0 when absent | 0 |
| `cache-r` | `cache_read_input_tokens` | `cached_input_tokens` | cached content tokens |
| `out` | `output_tokens` (thinking included) | `output_tokens` (reasoning included) | output plus thoughts tokens |

### Weighting

`weighted = input + r x cache_read + c x cache_write + o x output`

The weights track relative price, so the weighted figure is a cost-shaped number and the shares are shares of cost, not of raw tokens. Each profile is the ratio of the vendor's published prices for its flagship tier, base input = 1:

| Profile | r | c | o | Source prices per 1M tokens, checked 2026-12-04 |
|---|---|---|---|---|
| `anthropic` | 0.1 | 2 | 5 | Cache read 0.1x and 1-hour cache write 2x base input; output 5x on Claude Opus 5.5 ($4 in, $20 out). Opus 5.5 and Sonnet 5.5 bill cache reads at 0.05x and 5-minute writes at 1.25x: pass `--weights input=1,cache_read=0.05,cache_write=1.25,output=5` to match those exactly. |
| `openai` | 0.1 | 1.25 | 6 | GPT-5.5: $5 in, $0.50 cached, $30 out. Cache writes at 1.25x appear on newer models that bill them. |
| `google` | 0.1 | 0 | 6 | Gemini 3.1 Pro: $2 in, $0.20 cached, $12 out (prompts up to 200k). |
| `flat` | 1 | 1 | 1 | Raw tokens, no prices. |

Prices change. The profile name is printed on line 5 so a reader always knows which weights produced the shares. Custom weights print as `w=custom`.

Reference check: 34 input, 283,171 cache write, 4,884,308 cache read and 83,421 output weigh 1,471,912 with `anthropic`, 1,342,955 with `openai`, and 5,250,934 with `flat`.

### Basis

| Tag | Meaning |
|---|---|
| `measured` | The surface metered it and reported it. |
| `transcript` | Read from a session log on disk. |
| `estimated` | Counted or inferred by the model. |
| `n/a` | Not available. |

`window=known` means the surface stated its context window. `window=alert` means it did not, and the bar and the verdict are measured against the alert line.

## The text lines

Printed under the block, outside the code fence, in this order.

1. Up to three group lines, the largest shares first, zero shares skipped, ties broken by row order:
   `- **<label>, <share>%:** <one sentence, 25 words at most, naming what in this session caused it>`
   With no split: `- **Split:** not available on this surface.`
2. `- **Next:** <fixed by verdict>`
3. `- **Caveat:** <fixed by basis>`

`Next` wording:

| Verdict | Text |
|---|---|
| low | nothing to change. |
| watch | plan a handoff; close this work item within a few turns. |
| high | close this session now and continue in a fresh one from your notes. |
| n/a | context size is unknown, so there is no verdict; take a reading when the surface exposes one. |

`Caveat` is the totals sentence, then the split sentence, then the window sentence when `window=alert`:

| Part | Basis | Sentence |
|---|---|---|
| totals | measured | Totals are metered by the surface. |
| totals | transcript | Totals are read from the session log on disk, which some harnesses write incompletely. |
| totals | estimated | Totals are estimates; this surface exposes no meter. |
| totals | n/a | No totals are available on this surface. |
| split | measured | The split between groups is as the surface reported it. |
| split | transcript, estimated | The split between groups is an estimate, because usage is metered per request and not per tool. |
| split | n/a | No split between groups is available. |
| window | alert | The window size is not exposed, so the bar is drawn against the 1.00M alert line. |

## The tag

`--format tag` prints one line for logs: `[ctx~<used>/<limit> <pct>% <basis>]`, or `[ctx n/a <basis>]` with no context figure.

## Input for `render`

All fields are optional. Flags override the file.

```json
{
  "turn": 2,
  "vendor": "anthropic",
  "basis": {"totals": "measured", "split": "measured"},
  "context": {"used": 372000, "window": null},
  "turn_usage": {"in": 41000, "out": 9200, "tools": 12},
  "session": {"requests": 16, "input": 34, "cache_write": 283171, "cache_read": 4884308, "output": 83421},
  "groups": {"instructions": 34.7, "conversation": 2.3, "files_commands": 30.1,
             "web_research": 20.2, "connectors": 11.6, "subagents": 0, "other": 1.2}
}
```

`vendor` (or `weights`, a profile name or an object of the four weights) picks the profile when `--weights` is left at `auto`. Without either, the profile is `anthropic`.

Group names are matched loosely: `Claude's instructions`, `System prompt`, `The conversation`, `Files and commands`, `Web research` and `Everything else` map to their rows, and any name the renderer does not know is added to `connectors`, since surfaces report each connector under its own name.

## How `log` works

`log --source auto` looks for the newest session log in each harness's folder, prefers logs started in the current directory, and reads the newest of those, since the harness running now is the one writing. `--source claude|codex|gemini` and `--file PATH` pick one directly. `transcript` is an alias of `log`.

| Harness | Where it writes | How requests are counted |
|---|---|---|
| Claude Code | `~/.claude/projects/<encoded cwd>/<session>.jsonl` (or under `$CLAUDE_CONFIG_DIR`), subagents in `<session>/subagents/*.jsonl` | Each request once: a request is written on several lines that share a message id, and the largest value of each usage field is kept. Subagent requests are added from inline sidechain lines and subagent files. |
| OpenAI Codex CLI | `~/.codex/sessions/YYYY/MM/DD/rollout-*.jsonl` (or under `$CODEX_HOME`); the first line's `session_meta` holds the cwd | One request per `token_count` event whose running total moved (null and repeated emissions are skipped), or one per `token_usage_record` where a build writes those. Session totals are the last running total, never a sum. The context window comes from `model_context_window`. |
| Google Gemini CLI | `~/.gemini/tmp/<sha256 of project root>/chats/session-*.json` or `.jsonl` | One request per model message that carries `tokens`. In `.jsonl`, `$set` lines are metadata and a message written twice keeps its later copy. |

Context now is the last main-thread request: plain input + cache write + cache read + output (Codex: the last request's `total_tokens`; Gemini: the last message's `total`). This turn is every request since the user's last message.

The split is an estimate. Each piece of content is sized at four characters per token and charged once when it enters the context and once more, at the cache-read weight, for every later request that re-reads it. Content the model wrote enters at the output weight. Content that came in enters at the cache-write weight in Claude Code (which caches it) and at the plain input weight in Codex and Gemini CLI. Whatever was in context on the first request beyond what the log shows is charged to instructions: the harness's own system prompt and tool list. Subagent usage is charged to subagents at its measured weight. Shares are then scaled to the measured weighted total and rounded so they add to 100.0.

Tools are sorted into rows by name. A name the reader does not know counts as a connector in Codex and Gemini logs, where tools beyond the built-ins come from MCP servers, and as other in Claude Code logs, where MCP tools are named `mcp__<server>__<tool>`.

The split does not model compaction: content removed from context mid-session is still charged as if it stayed.

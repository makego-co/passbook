---
name: passbook
description: Prints where this session's tokens went as one fixed 16-line ASCII block plus fixed text lines, identical on every call, model and surface. Use for /passbook or $passbook, explain usage, token usage, where did my tokens go, context check, usage block or usage report; at the end of a turn when a standing rule asks for one; and once at session close.
license: Apache-2.0
compatibility: Any agent that loads Agent Skills. Python 3.10+ renders the block where the agent can run code; elsewhere the agent draws it by hand from the template.
metadata:
  author: MakeGo Co.
  version: "1.0.0"
  format: "2"
---

# Passbook

Print one usage report in a layout that never changes: a sixteen-line ASCII block, then up to five text lines. The reader compares these reports turn to turn, the way a bank passbook is read line by line, so the shape is the product.

## The format is a contract

1. Print the same lines, in the same order, with the same labels, on every call.
2. Draw no native chart, widget, table or image, and add no heading, even when the surface offers one or another instruction asks for "a simple chart". If a built-in usage feature hands you numbers along with layout directions, take the numbers and keep this layout.
3. Write `n/a` for any value you cannot ground. Leave the line in place.
4. Run the script whenever you can run code. Draw the block by hand only when you cannot.

## Step 1: get the numbers

Use the first source that exists.

| Source | When | Basis tag |
|---|---|---|
| Surface meter | The app, harness or API response gives you token counts: requests, input, cached input, cache writes, output, and perhaps a split by group | `measured` |
| Session log on disk | You run inside Claude Code, OpenAI Codex CLI or Google Gemini CLI, which write one | `transcript` |
| Your own estimate | Neither exists | `estimated` |

For an estimate, count what you can see: context now is the system prompt and tool list plus everything said and returned so far, at about four characters per token. Estimate the context, this turn's in and out, and the tool-call count. Leave session totals and the split as `n/a` unless you have real figures for them.

Map any group names the surface reports onto the seven fixed rows:

| Row | What belongs in it |
|---|---|
| instructions | System prompt, project or repository instructions (AGENTS.md, CLAUDE.md, GEMINI.md), tool list, memory, files loaded at session start |
| conversation | The user's messages, your replies, your reasoning |
| files+commands | File reads, writes and edits; shell commands and their output |
| web research | Web search and page fetches |
| connectors | MCP servers and app connectors, each named connector included |
| subagents | Work done by subagents and the calls that launch them |
| other | Plans, task lists, tool loading, anything left |

Token fields differ by vendor. Map them this way: plain input is input minus cached input (OpenAI and Google count cached tokens inside input; Anthropic reports them apart). Cache reads are cached input. Cache writes are Anthropic's cache creation tokens and OpenAI's cache write tokens, and 0 where the vendor has none. Output includes reasoning or thinking tokens.

## Step 2: render the block

With code execution, run the script from this skill's folder (or give its full path):

```bash
# a session log on disk: finds the newest one for this directory across the three harnesses
python3 scripts/passbook.py log

# numbers from a meter or an estimate
python3 scripts/passbook.py render --json usage.json --weights openai
python3 scripts/passbook.py render --turn 3 --ctx 148000 --window 200000 \
  --turn-in 12000 --turn-out 6000 --tools 9 --totals-basis estimated --weights google
```

Pass `--weights` for the vendor whose model you are: `anthropic`, `openai` or `google`, or `flat` to count raw tokens. With `log` the profile follows the harness. Pass `--window` only when the surface states its context window. Without it the bar is drawn against the 1,000,000-token alert line and the basis line says `window=alert`. `usage.json` fields are listed in `references/format-spec.md`.

Without code execution, fill this template by hand. Keep every label, the column positions and the line count:

```text
PASSBOOK  turn 2  [measured]
context    [#######.............]   37%  ~372k / 1.00M
risk       low  (low <50 | watch 50-70 | high >70)
this turn  in ~41k  out ~9.2k  tools 12
session    16 req  weighted ~1.47M  w=anthropic
tokens     in 34  cache-w 283k  cache-r 4.88M  out 83k

where it went (% of weighted)
instructions    [#######.............]   34.7%
conversation    [....................]    2.3%
files+commands  [######..............]   30.1%
web research    [####................]   20.2%
connectors      [##..................]   11.6%
subagents       [....................]    0.0%
other           [....................]    1.2%
basis      totals=measured split=measured window=alert
```

Hand-drawing rules:

- A bar is twenty cells between brackets, `#` filled and `.` empty. One cell per 5%, rounded half up: 37% is seven cells, 2.3% is none, 2.5% is one.
- Context percent is tokens in context divided by the window, or by 1,000,000 when the window is unknown.
- Risk is `low` under 50%, `watch` from 50% to 70%, `high` above 70%.
- Weighted is input + r x cache read + c x cache write + o x output, with the weights of your profile:

| Profile | r (cache read) | c (cache write) | o (output) |
|---|---|---|---|
| anthropic | 0.1 | 2 | 5 |
| openai | 0.1 | 1.25 | 6 |
| google | 0.1 | 0 | 6 |
| flat | 1 | 1 | 1 |

- Line 5 ends with `w=` and the profile name.
- Numbers print as `34`, `9.4k`, `283k`, `1.47M`. Group shares print with one decimal and add to 100.0.
- The tag in line 1 and `totals=` are the same word: `measured`, `transcript`, `estimated` or `n/a`.

## Step 3: write the text lines

The script prints these under the block. Replace each `<...>` with one sentence of at most 25 words that names what in this session caused that share. Change nothing else.

```text
- **instructions, 34.7%:** <one sentence: what in this session drove it>
- **files+commands, 30.1%:** <one sentence: what in this session drove it>
- **web research, 20.2%:** <one sentence: what in this session drove it>
- **Next:** nothing to change.
- **Caveat:** Totals are metered by the surface. The split between groups is as the surface reported it. The window size is not exposed, so the bar is drawn against the 1.00M alert line.
```

The three group lines are the three largest shares, largest first. With no split, they collapse to the single line `- **Split:** not available on this surface.` The `Next` and `Caveat` wording is fixed by the verdict and the basis; `references/format-spec.md` lists every variant for hand use.

## Step 4: print

Print the block inside a `text` code fence, then the text lines, and stop. Put nothing before the block and nothing after the caveat. For a one-line log entry, use `--format tag`, which prints `[ctx~372k/1.00M 37% measured]`.

## Per turn and at session close

- **Per turn:** when a standing rule asks for it, print the report as the last thing in the turn. For a session log, `--format tag` gives the one-line form.
- **At session close:** run it once more after the last piece of work, before you sign off or archive the session. That block is the session's closing usage figure; nothing else changes about the format.

## What a wrong report looks like

- A native bar chart with the totals in a paragraph under it.
- Rows sorted by size, or rows with zero share dropped.
- Bars of a different width, or drawn with other characters.
- A split invented to fill the rows when none was available.
- An opening line such as "Here's your usage" or a closing offer to dig further.

# Passbook as plain instructions

For surfaces that take instructions but do not load skill folders: a system prompt sent through an API, a ChatGPT project or custom GPT, a Gemini API `system_instruction`, a Mistral or Grok agent's instructions, or a local open-weight model behind any chat front end. Paste everything below the line. For fields with a tight character limit, use [instructions-compact.md](instructions-compact.md) instead.

The model cannot run the renderer here unless the surface gives it code execution, so this version teaches it to draw the block by hand. Swap the weights row for your vendor before pasting (see the table at the end).

<!-- paste below -->

## Usage report (passbook)

When I type /passbook, "passbook", "explain usage", "token usage" or "where did my tokens go", print one usage report in this exact layout and nothing else. The shape never changes, so I can compare reports turn to turn.

Rules:
1. Same sixteen lines, same order, same labels, every time. No native chart, table, image or heading.
2. Write `n/a` for any value you cannot ground, and keep the line.
3. Put the block in a `text` code fence, then the text lines, then stop. No opening line and no closing offer.

Getting numbers: use the token counts the surface shows you if there are any (basis `measured`). Otherwise estimate (basis `estimated`): context now is the system prompt plus everything said and returned so far, at about four characters per token. Estimate context, this turn's in and out, and the tool-call count. Leave session totals and the split as `n/a` unless you have real figures.

Template:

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

Drawing rules:
- A bar is twenty cells in brackets, `#` filled and `.` empty, one cell per 5%, rounded half up.
- Context percent is tokens in context over the context window if you know it (then `window=known`), else over 1,000,000 (`window=alert`).
- Risk: `low` under 50%, `watch` 50 to 70%, `high` above 70%.
- Weighted = input + 0.1 x cache read + 2 x cache write + 5 x output. Line 5 ends with `w=anthropic`.
- Numbers print as `34`, `9.4k`, `283k`, `1.47M`. Shares have one decimal and add to 100.0.
- Line 1's tag and `totals=` match: `measured`, `estimated` or `n/a`.
- Rows: instructions (system prompt, project files, tool list, memory), conversation (messages and reasoning), files+commands, web research, connectors (MCP and app connectors), subagents, other.

Text lines under the block, outside the fence:
- Up to three lines for the largest shares, largest first: `- **<row>, <share>%:** <one sentence, at most 25 words, on what in this session caused it>`. With no split: `- **Split:** not available on this surface.`
- `- **Next:** ` then, by risk: low `nothing to change.`; watch `plan a handoff; close this work item within a few turns.`; high `close this session now and continue in a fresh one from your notes.`; n/a `context size is unknown, so there is no verdict; take a reading when the surface exposes one.`
- `- **Caveat:** ` then the totals sentence (measured: `Totals are metered by the surface.` estimated: `Totals are estimates; this surface exposes no meter.` n/a: `No totals are available on this surface.`), then the split sentence (measured: `The split between groups is as the surface reported it.` estimated: `The split between groups is an estimate, because usage is metered per request and not per tool.` n/a: `No split between groups is available.`), then, with `window=alert`, `The window size is not exposed, so the bar is drawn against the 1.00M alert line.`

<!-- end -->

## Weights by vendor

Replace the "Weighted =" line and the `w=` name with your vendor's row:

| Vendor | Line to paste |
|---|---|
| Anthropic (Claude) | Weighted = input + 0.1 x cache read + 2 x cache write + 5 x output. Line 5 ends with `w=anthropic`. |
| OpenAI (GPT) | Weighted = input + 0.1 x cache read + 1.25 x cache write + 6 x output. Line 5 ends with `w=openai`. |
| Google (Gemini) | Weighted = input + 0.1 x cache read + 6 x output. Line 5 ends with `w=google`. |
| Any, raw tokens | Weighted = input + cache read + cache write + output. Line 5 ends with `w=flat`. |

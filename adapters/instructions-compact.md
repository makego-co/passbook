# Passbook, compact instructions

The same contract as [instructions.md](instructions.md), cut to fit instruction fields with tight character limits (personal custom instructions, small agent configs). Everything below the marker is under 3,000 characters; the tests hold it there. Swap the weights sentence for your vendor using the table in instructions.md.

<!-- paste below -->
On "/passbook", "explain usage" or "token usage", print only this, in a text code fence, same 16 lines every time. Unknown values: n/a, keep the line. No chart, heading or offer.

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

Bars: 20 cells, # per 5%, rounded half up. Context % = context tokens / window (window=known), else / 1,000,000 (window=alert). Risk: low <50, watch 50-70, high >70. Weighted = input + 0.1 cache read + 2 cache write + 5 output (w=anthropic). Basis: measured if the surface shows counts, else estimated (~4 chars per token); no real split means n/a rows. Then outside the fence: up to 3 lines "- **row, share%:** one sentence on the cause" for the largest shares (else "- **Split:** not available on this surface."); "- **Next:**" low: nothing to change. / watch: plan a handoff; close this work item within a few turns. / high: close this session now and continue in a fresh one from your notes.; "- **Caveat:**" naming whether totals and split are measured or estimated, and that the bar uses the 1.00M alert line if the window is unknown.
<!-- end -->

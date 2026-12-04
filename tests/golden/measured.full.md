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
- **instructions, 34.7%:** <one sentence: what in this session drove it>
- **files+commands, 30.1%:** <one sentence: what in this session drove it>
- **web research, 20.2%:** <one sentence: what in this session drove it>
- **Next:** nothing to change.
- **Caveat:** Totals are metered by the surface. The split between groups is as the surface reported it. The window size is not exposed, so the bar is drawn against the 1.00M alert line.

# passbook

An agent skill that shows where a session's tokens went, in the same sixteen lines every time you ask. It runs on Claude, GPT, Gemini, Grok, Mistral and open-weight models, in any harness that loads [Agent Skills](https://agentskills.io), and as plain instructions everywhere else. Ask at the end of a turn or once as a session closes, and you get an ASCII chart and a few fixed lines of text that read the same in a terminal, a chat window, a phone or a log file.

```text
PASSBOOK  turn 2  [transcript]
context    [#...................]    6%  ~23k / 400k
risk       low  (low <50 | watch 50-70 | high >70)
this turn  in ~10k  out ~600  tools 2
session    8 req  weighted ~62k  w=openai
tokens     in 34k  cache-w 0  cache-r 121k  out 2.7k

where it went (% of weighted)
instructions    [##############......]   68.9%
conversation    [#...................]    2.7%
files+commands  [#####...............]   24.4%
web research    [....................]    0.3%
connectors      [#...................]    3.5%
subagents       [....................]    0.2%
other           [....................]    0.0%
basis      totals=transcript split=estimated window=known
```

- **instructions, 68.9%:** Codex's system prompt, AGENTS.md and the tool list were re-read on all eight requests.
- **files+commands, 24.4%:** Two test runs and a 6,000-character file read stayed in context for every request after them.
- **connectors, 3.5%:** One docs lookup through an MCP server returned 3,000 characters.
- **Next:** nothing to change.
- **Caveat:** Totals are read from the session log on disk, which some harnesses write incompletely. The split between groups is an estimate, because usage is metered per request and not per tool.

That block came from a Codex CLI session. The same command reads Claude Code and Gemini CLI sessions, and the block keeps its shape whichever model wrote the log.

## Contents

- [Why the format never changes](#why-the-format-never-changes)
- [Where it runs](#where-it-runs)
- [Quick install](#quick-install)
- [Setup by vendor](#setup-by-vendor): [Anthropic](#anthropic-claude) · [OpenAI](#openai-gpt) · [Google](#google-gemini) · [GitHub Copilot](#github-copilot) · [Cursor](#cursor) · [xAI](#xai-grok-build) · [Mistral](#mistral) · [Open-weight models](#open-weight-models) · [Anything else](#any-other-surface)
- [Use](#use)
- [Where the numbers come from](#where-the-numbers-come-from)
- [Weights](#weights)
- [The script on its own](#the-script-on-its-own)
- [What has been checked](#what-has-been-checked)
- [Repository layout](#repository-layout) · [Develop](#develop) · [License](#license)

## Why the format never changes

Ask a model for "a simple chart of my usage" three times and you get three charts. One app draws a native bar chart, another builds a table, a scheduled run writes a paragraph, and a second model draws something else again. Each one is fine to look at once. None of them can be compared with the last, which is the only reason to look twice.

So passbook fixes the shape, the way a bank passbook gets stamped one line at a time in the same columns. The same lines come out in the same order with the same labels, and a value it cannot ground prints as `n/a` while the line stays put. A Python script draws the bars and does the rounding, so the model's mood on a given turn has no say in what 37% looks like, and neither does the vendor. The output is plain 7-bit ASCII, at most 60 columns wide, which survives terminals, code blocks on a phone, log files and diffs. Every block says where its numbers came from (metered by the surface, read from a log, or estimated) and which price weights shaped the split.

## Where it runs

| Host | Loads the skill folder | Runs the renderer | `log` reads its sessions |
|---|---|---|---|
| Claude Code | Yes | Yes | Yes |
| Claude apps (web, desktop, mobile) | Yes, by upload | Yes, with code execution on | No |
| Claude API | Yes, through the Skills API | Yes, in the code execution container | No: render from the usage object |
| OpenAI Codex (CLI, IDE, app) | Yes | Yes | Yes |
| ChatGPT | Through plugins; [see below](#chatgpt) | Not documented | No |
| OpenAI API (Responses, Agents) | Yes, hosted or local shell | Yes | No: render from the usage object |
| Gemini CLI | Yes | Yes | Yes |
| Gemini app (web, Mac, mobile) | Yes, by upload | Not documented | No |
| Google ADK | Yes, `SkillToolset` | With a code executor | No |
| GitHub Copilot (CLI, cloud agent, VS Code) | Yes | Yes | No |
| Cursor | Yes | Yes | No |
| xAI Grok Build | Yes | Yes | No |
| Mistral Vibe and Agents SDK | Yes | Yes | No |
| Anything with an instructions field | Paste [the adapter](adapters/instructions.md) | Hand-drawn | No |

Where the renderer cannot run, the skill teaches the model to draw the block by hand from a template, with the same labels and rounding rules. Where `log` cannot read the host's sessions, the model uses a meter if the surface shows one, or estimates and says so on line 1.

## Quick install

Most coding agents now read `~/.agents/skills/`. Claude Code reads `~/.claude/skills/`. The install script covers both:

```bash
git clone https://github.com/makego-co/passbook.git
bash passbook/tools/install.sh                 # copies into ~/.agents/skills and ~/.claude/skills
```

Options: `--scope project` installs into the current repository instead (`.agents/skills/` and `.claude/skills/`), `--agents all` adds every folder a supported agent reads, `--link` symlinks to the clone so `git pull` updates it, and `--force` replaces an earlier install. `bash passbook/tools/install.sh --help` lists the folders.

Two package managers also install skills from a GitHub repository into whichever agents you have:

```bash
npx skills add makego-co/passbook                 # Vercel's skills CLI; -g for global, -a <agent> to pick one
gh skill install makego-co/passbook passbook      # GitHub CLI 2.90.0 or later (gh skill is in public preview)
```

For chat apps that take an upload, build the zip:

```bash
bash passbook/tools/build.sh      # dist/passbook.zip (folder at the top) and dist/passbook-flat.zip (SKILL.md at the root)
```

The [Releases](https://github.com/makego-co/passbook/releases) page carries both files for each version.

## Setup by vendor

### Anthropic (Claude)

#### Claude Code

```bash
cp -r passbook/skills/passbook ~/.claude/skills/          # every project
cp -r passbook/skills/passbook .claude/skills/            # this project, shared with everyone who clones it
```

Type `/passbook`, or ask in words ("where did my tokens go"). Claude Code reads `.claude/skills/`, not `.agents/skills/`, so a skill installed only for other agents will not show up here; `tools/install.sh` writes both.

As a plugin instead:

```text
/plugin marketplace add makego-co/passbook
/plugin install passbook@makego-skills
```

Claude Code namespaces plugin skills, so the plugin's command is `/passbook:passbook`. Claude still loads it when you ask in words. For the short command, use the copy above.

Claude Code writes a session log, so `python3 scripts/passbook.py log` reads real per-request figures with no setup.

#### Claude apps (web, desktop, mobile)

1. Turn on code execution: **Settings > Capabilities > Code execution and file creation** (called **Create and edit files** in the newer settings layout). On Team and Enterprise plans an owner enables skills and code execution in **Organization settings** first.
2. Upload `dist/passbook.zip` under **Customize > Skills** and switch it on.
3. Ask for it by name or in words.

The zip must hold the `passbook/` folder at its top level, which is what `build.sh` produces. Uploads accept only the six standard frontmatter keys; passbook uses no others. Skills you turn on also reach the Claude add-ins for Excel, PowerPoint, Word and Outlook.

The apps do not expose a session log, so the block shows `measured` when Claude is handed a usage readout and `estimated` otherwise.

#### Claude API

Skills run in the code execution container, so a request carries the code execution tool and lists the skill in `container`:

```python
import anthropic
from anthropic.lib import files_from_dir

client = anthropic.Anthropic()
skill = client.skills.create(files=files_from_dir("skills/passbook"))   # once per version

response = client.messages.create(
    model="claude-opus-5-5",
    max_tokens=4096,
    container={"skills": [{"type": "custom", "skill_id": skill.id, "version": "latest"}]},
    tools=[{"type": "code_execution_20250825", "name": "code_execution"}],
    messages=[{"role": "user", "content": "Run passbook and print the block."}],
)
```

The Skills API needs no beta header. Custom skills are shared across the workspace, a request takes up to 20 skills, and an upload must be under 30 MB uncompressed. Pin a version ID in production so a skill update never changes deployed behavior. Full script: [examples/anthropic_api.py](examples/anthropic_api.py).

Every API response carries exact token counts. For a `measured` block of your own app's session, sum them and render: [examples/render_from_usage.py](examples/render_from_usage.py).

### OpenAI (GPT)

#### Codex (CLI, IDE extension, app)

| Scope | Folder |
|---|---|
| You, every repository | `~/.agents/skills/passbook/` |
| One repository (Codex scans from the working directory up to the repo root) | `.agents/skills/passbook/` |
| Everyone on a machine or container | `/etc/codex/skills/passbook/` |

```bash
mkdir -p ~/.agents/skills && cp -r passbook/skills/passbook ~/.agents/skills/
```

Type `$passbook` or pick it from `/skills`; Codex also picks it up when your request matches the description. Codex notices new skills on its own; restart it if one does not appear. The bundled installer can fetch it too: ask `$skill-installer` to install passbook from `github.com/makego-co/passbook`. To switch it off without deleting it, add to `~/.codex/config.toml`:

```toml
[[skills.config]]
name = "passbook"
enabled = false
```

The skill carries `agents/openai.yaml`, which gives Codex and ChatGPT a display name and a default prompt.

Codex writes a rollout for every session, so `log` reads real per-request figures and the context window, and the block shows `window=known`.

#### ChatGPT

OpenAI's docs say skills bundled in plugins work in Chat and Work across ChatGPT on web, desktop and mobile, that standalone skills are available in the ChatGPT desktop app, and that `@` selects a skill. They do not yet describe how to add a standalone skill folder to ChatGPT itself. Until they do, you have two routes:

- **Package it in a plugin.** OpenAI's plugin directory is shared by ChatGPT and Codex; see [developers.openai.com/plugins](https://developers.openai.com/plugins/build/plugins) for the format.
- **Paste the adapter.** Put [adapters/instructions.md](adapters/instructions.md) in a Project's instructions or a custom GPT's instructions, or [adapters/instructions-compact.md](adapters/instructions-compact.md) in personal custom instructions. Swap in the `openai` weights line from the table at the end of the adapter.

ChatGPT shows no token meter in chat, so expect `estimated` blocks.

#### OpenAI API (Responses and Agents)

Upload once, then mount the skill in a hosted shell:

```bash
curl -X POST 'https://api.openai.com/v1/skills' \
  -H "Authorization: Bearer $OPENAI_API_KEY" \
  -F 'files=@dist/passbook.zip;type=application/zip'
```

```json
{
  "model": "gpt-5.5",
  "tools": [{
    "type": "shell",
    "environment": {
      "type": "container_auto",
      "skills": [{"type": "skill_reference", "skill_id": "<skill_id>"}]
    }
  }],
  "input": "Run passbook with --weights openai and print the block."
}
```

To run on your own machine, use the shell tool's local mode, which takes the folder directly: `"environment": {"type": "local", "skills": [{"name": "passbook", "description": "...", "path": "/abs/path/to/skills/passbook"}]}`. Agents API sessions find skills in directories inside their sandbox. Limits: a 50 MB zip, 500 files per version and 25 MB per file. Omitting `version` uses the skill's default version. The shell tool is a Responses API feature and is not in Chat Completions. Azure OpenAI offers the same skills flow on API versions that support the shell tool. Full script: [examples/openai_responses.sh](examples/openai_responses.sh).

### Google (Gemini)

#### Gemini CLI

```bash
gemini skills install https://github.com/makego-co/passbook --path skills/passbook                  # you
gemini skills install https://github.com/makego-co/passbook --path skills/passbook --scope workspace  # this project
gemini skills install ./passbook/skills/passbook                                                     # from a clone
```

Gemini CLI reads user skills from `~/.gemini/skills/` or `~/.agents/skills/` and workspace skills from `.gemini/skills/` or `.agents/skills/`; a workspace skill wins a name clash, and `.agents/skills/` wins over `.gemini/skills/` within a tier. When a request matches, Gemini asks you to approve the skill before loading it. `/skills list` shows what it found, `/skills reload` rescans, and `/skills disable passbook` switches it off.

Gemini CLI saves every session, so `log` reads real per-request figures.

#### Gemini app (web, Mac, mobile)

1. Open **Settings > Skills** on gemini.google.com (or the Skills page in the app).
2. Choose **Create**, then **Upload**, and select the `skills/passbook` folder. A zip also works: try `dist/passbook.zip` first and `dist/passbook-flat.zip` if the app asks for `SKILL.md` at the root.
3. Turn the skill on. Type `/` (or `@` where the shortcut has been updated) and pick passbook, or ask in words: Gemini applies a skill that is on when the request matches.

Skills in the Gemini app need a personal Google Account and a user 18 or over; Google says work and school accounts come later. Uploads may total 100 MB and must not contain hidden binaries such as `.DS_Store` or `.pyc`, which `build.sh` strips. Scripts that need the internet are not supported, and Google's page does not say whether bundled scripts run, so plan on hand-drawn `estimated` blocks with `w=google`. Skills made in the Gemini app do not sync to Workspace apps.

#### Google ADK and the Gemini API

ADK loads skill folders through `SkillToolset`:

```python
from google.adk import Agent
from google.adk.skills import load_skill_from_dir
from google.adk.tools import skill_toolset

passbook = load_skill_from_dir("skills/passbook")
root_agent = Agent(model="gemini-flash-latest", name="assistant",
                   instruction="When asked about token usage, use the passbook skill with the google weights.",
                   tools=[skill_toolset.SkillToolset(skills=[passbook])])
```

Full file: [examples/google_adk_agent.py](examples/google_adk_agent.py). The plain Gemini API has no skill loader; put [adapters/instructions.md](adapters/instructions.md) in `system_instruction`, or render `measured` blocks from each response's `usageMetadata` with [examples/render_from_usage.py](examples/render_from_usage.py).

### GitHub Copilot

Copilot CLI, Copilot cloud agent and agent mode in VS Code read:

| Scope | Folders |
|---|---|
| One repository | `.github/skills/`, `.claude/skills/` or `.agents/skills/` |
| You | `~/.copilot/skills/` or `~/.agents/skills/` |

Copy the folder into one of them (`tools/install.sh` already covers `~/.agents/skills/`), then start a CLI session or run `/skills reload`. `gh skill install makego-co/passbook passbook` does the same from the GitHub CLI.

### Cursor

Cursor reads `.cursor/skills/` or `.agents/skills/` anywhere in the repository and `~/.cursor/skills/` for you. For compatibility it also reads `.claude/skills/`, `.codex/skills/`, `~/.claude/skills/` and `~/.codex/skills/`, so the default install already works. Type `/passbook` in Agent chat, or let the agent pick it.

### xAI (Grok Build)

Grok Build reads skills from `.grok/skills/` in a project and `~/.grok/skills/` for you, and xAI's docs say it also reads Claude Code's skills, so the default install covers it. `tools/install.sh --agents grok` writes the Grok folder directly. (Folder names here come from published guides to Grok Build; check them against xAI's current docs.)

### Mistral

- **Vibe CLI.** User skills go in `~/.vibe/skills/`; project skills in `./.vibe/skills/` or `./.agents/skills/` once the folder is trusted. Extra folders can be listed under `skill_paths` in Vibe's `config.toml`. `tools/install.sh --agents vibe` writes the user folder.
- **Agents SDK.** Load the folder with `LocalSkillBundle.from_directory`: [examples/mistral_agent.py](examples/mistral_agent.py).
- **Vibe Work.** Mistral's workspace product follows the Agent Skills standard; workspace admins can turn skills on or off.

### Open-weight models

Llama, Qwen, DeepSeek, gpt-oss and other open-weight models have no vendor app of their own to load skills, so run them through a harness that does. Many of the agents listed by [agentskills.io](https://agentskills.io) can point at a local or self-hosted model; Codex, for one, takes any OpenAI-compatible provider and reads `.agents/skills/`. With a plain chat front end, paste [adapters/instructions.md](adapters/instructions.md) into the system prompt. For self-hosted models with no per-token price, use `--weights flat`, or your host's prices as custom weights.

### Any other surface

Paste [adapters/instructions.md](adapters/instructions.md) wherever the surface takes standing instructions. It carries the template, every fixed sentence and the drawing rules, so the block comes out identical to the script's. For fields with a tight character limit, [adapters/instructions-compact.md](adapters/instructions-compact.md) fits in under 3,000 characters.

## Use

### Ask for it

| Host | Explicit call |
|---|---|
| Claude Code, Cursor, Gemini app | `/passbook` |
| Codex | `$passbook`, or `/skills` |
| ChatGPT | `@` and pick the skill |
| Everywhere | "passbook", "explain usage", "where did my tokens go" |

### Per turn

Running passbook at the end of every turn turns sixteen lines into a time series. You watch context climb, you see which kind of work is paying for it, and you notice the turn where a single file read cost more than the last ten messages put together. To make it automatic, add one line to the instructions file your agent reads ([adapters/per-turn-rule.md](adapters/per-turn-rule.md) says which file each harness uses):

```text
At the end of every turn, run the passbook skill and print its block. Put its one-line tag in your session log entry for the turn.
```

For one line per turn instead of the whole block:

```bash
python3 scripts/passbook.py log --format tag      # [ctx~23k/400k 6% transcript]
```

### At session close

Run it once more after the last piece of work, before you sign off. That block is the session's closing figure: what the whole thing cost, and where it went. It is also the last line of a session record worth keeping, which is why a companion skill for closing and archiving sessions is on the way. Watch the org.

### Reading the block

- **Use one source for a series.** A measured turn next to an estimated one makes the bars look like they jumped. The tag on line 1 tells you which you have.
- **Keep one weight profile for a series.** Line 5 names it. Switching from `openai` to `flat` moves every share.
- **Watch the risk line.** `watch` starts at 50% of the window and `high` above 70%. Those are the points to finish the current piece of work, close, and start a fresh session from your notes instead of dragging a full context forward.
- **Read the split before you cut.** A big `instructions` share means the fixed prompt, tool list and memory are re-read on every request, so trimming them helps every turn. A big `web research` or `files+commands` share means large results stayed in context, so ask for summaries or narrower reads next time.

## Where the numbers come from

| Source | Basis tag | What you get |
|---|---|---|
| A meter on the surface | `measured` | The best case. Some apps and every API hand over exact token counts; the model passes them to `render`. |
| A session log on disk | `transcript` | Each request counted once from the harness's own log. The split between groups is estimated from content size. |
| Neither | `estimated` | The model counts what it can see and prints `n/a` for the rest. |

`log` understands three harnesses:

| Harness | Log it reads | What it adds |
|---|---|---|
| Claude Code | `~/.claude/projects/<encoded cwd>/<session>.jsonl` plus subagent files | Cache reads and writes per request; subagent usage |
| OpenAI Codex CLI | `~/.codex/sessions/YYYY/MM/DD/rollout-*.jsonl` | Running totals, per-request usage and the context window |
| Google Gemini CLI | `~/.gemini/tmp/<project hash>/chats/session-*.json` or `.jsonl` | Per-message tokens, cached and thinking tokens included |

With `--source auto` (the default) it takes the newest log started in the current directory, across all three, since the harness running now is the one writing. `--source claude|codex|gemini` or `--file PATH` picks one directly. Each vendor counts cached tokens differently; [the format spec](skills/passbook/references/format-spec.md) has the field-by-field mapping and the method behind the split.

## Weights

Shares in the chart are shares of a weighted total that tracks price, so a cache read counts for less than fresh input and output counts for more. Each profile is the ratio of one vendor's published prices for its flagship tier, base input = 1:

| Profile | Cache read | Cache write | Output | From (per 1M tokens, checked 2026-12-04) |
|---|---|---|---|---|
| `anthropic` | 0.1 | 2 | 5 | Claude Opus 5.5: $4 in, $20 out; cache reads 0.1x on most models, 1-hour cache writes 2x |
| `openai` | 0.1 | 1.25 | 6 | GPT-5.5: $5 in, $0.50 cached, $30 out; cache writes 1.25x where billed |
| `google` | 0.1 | 0 | 6 | Gemini 3.1 Pro: $2 in, $0.20 cached, $12 out |
| `flat` | 1 | 1 | 1 | Raw tokens, no prices |

`log` picks the profile from the harness. `render` takes `--weights`, or a `vendor` field in its JSON, and falls back to `anthropic`. Prices move and models differ (Claude Opus 5.5 and Sonnet 5.5 bill cache reads at 0.05x, for one), so custom weights are one flag away:

```bash
python3 scripts/passbook.py log --weights input=1,cache_read=0.05,cache_write=1.25,output=5
```

Custom weights print as `w=custom`.

## The script on its own

Python 3.10 or newer, standard library only. It reads files and prints text; it makes no network calls and writes nothing.

```bash
cd skills/passbook

python3 scripts/passbook.py log                                    # newest session log for this directory
python3 scripts/passbook.py log --source codex --format block      # a harness of your choice, block only
python3 scripts/passbook.py log --file ~/.gemini/tmp/<hash>/chats/session-<id>.jsonl

python3 scripts/passbook.py render --json usage.json --weights google
python3 scripts/passbook.py render --turn 3 --ctx 148000 --window 200000 --totals-basis estimated
python3 scripts/passbook.py render --json usage.json --format tag  # [ctx~148k/200k 74% estimated]
```

| Option | Effect |
|---|---|
| `--format full\|block\|tag\|json` | Block plus text lines (default), block only, one-line tag, or the normalized data |
| `--weights auto\|anthropic\|openai\|google\|flat\|k=v,...` | Weight profile; `auto` follows the harness or the JSON's `vendor` |
| `--source auto\|claude\|codex\|gemini` | `log` only: which harness wrote the log |
| `--file PATH` | `log` only: read this file instead of searching |
| `--window N` | Context window in tokens, when the surface states it |
| `--alert N` | Alert line drawn against when the window is unknown (default 1,000,000) |
| `--charset ascii\|unicode` | `unicode` swaps the bar characters for block glyphs and changes nothing else |
| `--turn`, `--ctx`, `--turn-in`, `--turn-out`, `--tools`, `--requests`, `--input`, `--cache-write`, `--cache-read`, `--output`, `--groups`, `--totals-basis`, `--split-basis` | Set or override single values |

`transcript` and `--transcript` still work as aliases of `log` and `--file`. The `render` input fields are listed in [the format spec](skills/passbook/references/format-spec.md).

## What has been checked

- **The format** is pinned by golden files in `tests/golden/`, the same contract as explain-usage format 1 with two lines changed.
- **The Claude Code reader** carries over from explain-usage 1.1.0 unchanged and is tested against a Claude Code session fixture.
- **The Codex and Gemini CLI readers** follow the record formats both projects document and write, and are tested against hand-built fixtures with numbers you can check by eye ([tests/fixtures/make_synthetic.py](tests/fixtures/make_synthetic.py)). They have not yet been run against live logs from every release of either harness. If one misreads your log, an issue with a trimmed copy fixes it fast.
- **The setup steps** were checked against each vendor's documentation on 2026-12-04. Two gaps remain in those docs, and this README says so where they matter: how to add a standalone skill to ChatGPT, and whether the Gemini app runs bundled scripts.
- **The skill folder** passes `tools/validate_skill.py`, which applies the Agent Skills specification plus the stricter upload rules some hosts add.

## Repository layout

```text
skills/passbook/
  SKILL.md                     what the agent follows
  scripts/passbook.py          the renderer and the three log readers
  references/format-spec.md    the format contract, field mapping and split method
  agents/openai.yaml           display metadata for Codex and ChatGPT
adapters/                      the contract as plain instructions, and the per-turn rule
examples/                      Claude API, OpenAI API, Google ADK, Mistral SDK, render from usage
tools/
  install.sh                   copy or link into every skills folder your agents read
  build.sh                     dist/passbook.zip and dist/passbook-flat.zip
  validate_skill.py            Agent Skills spec and host-rule checks
.claude-plugin/                Claude Code plugin and marketplace manifests
tests/                         unit tests, fixtures, golden output
```

## Develop

```bash
python3 tools/validate_skill.py skills/passbook
python3 -m unittest discover -s tests -v
```

The files in `tests/golden/` pin the format. A change that alters them changes the contract, so it gets a major version, an update to [the format spec](skills/passbook/references/format-spec.md), and a line in [CHANGELOG.md](CHANGELOG.md). Fixtures for the Codex and Gemini readers are rebuilt with `python3 tests/fixtures/make_synthetic.py`.

## Lineage

Passbook is the model-agnostic successor to [explain-usage](https://github.com/makego-co/claude-explain-usage), which stays available for Claude-only setups. Format 2 keeps format 1's lines, labels and fixed sentences; line 1 now opens with `PASSBOOK` and line 5 names the weight profile.

## License

Apache License 2.0. See [LICENSE](LICENSE) and [NOTICE](NOTICE).

Code published here stays under Apache-2.0 or a more permissive license. We will not move it to a more restrictive one.

This project is open source, not open contribution: forks are welcome, outside pull requests are not merged. Bug reports are, and [CONTRIBUTING.md](CONTRIBUTING.md) says what makes one useful. Report security issues privately, as [SECURITY.md](SECURITY.md) describes.

The license covers the code. It grants no rights to the MakeGo name or marks.

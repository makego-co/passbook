# Changelog

All notable changes to this project are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/). A change to the printed format is a
major version.

## [1.0.0] - 2026-12-04

First release. Passbook is the model-agnostic successor to
[explain-usage](https://github.com/makego-co/claude-explain-usage) 1.1.0, which
stays available for Claude-only setups.

### Added
- Readers for OpenAI Codex CLI rollouts and Google Gemini CLI sessions, next to
  the Claude Code reader. `log --source auto` reads the newest log started in the
  current directory across all three.
- Weight profiles `anthropic`, `openai`, `google` and `flat`, plus custom weights,
  so shares track each vendor's prices. The profile follows the harness when
  reading a log.
- The context window from Codex logs (`window=known`).
- `adapters/`: the contract as plain instructions (full and compact) for surfaces
  that do not load skill folders, and a per-turn rule for AGENTS.md, CLAUDE.md and
  GEMINI.md.
- `examples/` for the Claude API, OpenAI Responses API, Google ADK, Mistral
  Agents SDK, and rendering a measured block from any API's usage object.
- `tools/install.sh` (every known skills folder), `tools/build.sh` (two upload
  shapes) and `tools/validate_skill.py` (spec and host-rule checks).
- `agents/openai.yaml` with display metadata for Codex and ChatGPT.

### Changed from explain-usage
- Format version 2: line 1 opens with `PASSBOOK`, and line 5 ends with
  `w=<profile>`. The transcript caveat is worded for any harness. Every other line,
  label, rule and fixed sentence is unchanged.
- `transcript` is now `log` (`transcript` stays as an alias); `--transcript` is
  now `--file` (alias kept).
- Frontmatter carries only the six standard Agent Skills keys.

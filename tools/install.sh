#!/usr/bin/env bash
# Install passbook into the skill folders your agents read.
#
#   bash tools/install.sh                     # user scope: ~/.agents/skills and ~/.claude/skills
#   bash tools/install.sh --scope project     # this repository: .agents/skills and .claude/skills
#   bash tools/install.sh --agents all        # every known folder (see below)
#   bash tools/install.sh --link              # symlink to this clone, so git pull updates it
#   bash tools/install.sh --force             # replace an existing passbook install
#
# Folders (user scope / project scope) and who reads them:
#   agents   ~/.agents/skills   .agents/skills   Codex, Gemini CLI, Copilot, Cursor (project), Mistral Vibe (project)
#   claude   ~/.claude/skills   .claude/skills   Claude Code; also read by Copilot, Cursor and Grok Build
#   cursor   ~/.cursor/skills   .cursor/skills   Cursor
#   copilot  ~/.copilot/skills  .github/skills   GitHub Copilot
#   gemini   ~/.gemini/skills   .gemini/skills   Gemini CLI
#   grok     ~/.grok/skills     .grok/skills     xAI Grok Build
#   vibe     ~/.vibe/skills     .vibe/skills     Mistral Vibe
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
src="$root/skills/passbook"
scope=user agents="agents,claude" link=0 force=0
while [ $# -gt 0 ]; do
  case "$1" in
    --scope) scope="$2"; shift 2 ;;
    --agents) agents="$2"; shift 2 ;;
    --link) link=1; shift ;;
    --force) force=1; shift ;;
    -h|--help) sed -n '2,20p' "$0"; exit 0 ;;
    *) echo "unknown option: $1" >&2; exit 2 ;;
  esac
done
[ "$agents" = all ] && agents="agents,claude,cursor,copilot,gemini,grok,vibe"

dir_for() {  # $1 agent -> skills folder for the chosen scope
  local base
  if [ "$scope" = user ]; then base="$HOME"; else base="$(pwd)"; fi
  case "$1:$scope" in
    agents:*) echo "$base/.agents/skills" ;;
    claude:*) echo "$base/.claude/skills" ;;
    cursor:*) echo "$base/.cursor/skills" ;;
    copilot:user) echo "$base/.copilot/skills" ;;
    copilot:project) echo "$base/.github/skills" ;;
    gemini:*) echo "$base/.gemini/skills" ;;
    grok:*) echo "$base/.grok/skills" ;;
    vibe:*) echo "$base/.vibe/skills" ;;
    *) echo "unknown agent: $1" >&2; return 1 ;;
  esac
}

IFS=, read -r -a list <<< "$agents"
for a in "${list[@]}"; do
  dest="$(dir_for "$a")/passbook"
  if [ -e "$dest" ] || [ -L "$dest" ]; then
    if [ "$force" -ne 1 ]; then echo "skip   $dest (exists; --force replaces it)"; continue; fi
    rm -rf "$dest"
  fi
  mkdir -p "$(dirname "$dest")"
  if [ "$link" -eq 1 ]; then ln -s "$src" "$dest"; echo "link   $dest -> $src"
  else cp -R "$src" "$dest"; find "$dest" -name __pycache__ -prune -exec rm -rf {} +; echo "copy   $dest"; fi
done
echo "Restart your agent, or reload its skills (/skills reload in Copilot CLI and Gemini CLI)."

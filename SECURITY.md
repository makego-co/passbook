# Security policy

## Reporting a vulnerability

Please report security issues privately through GitHub: open the repository's **Security** tab and choose **Report a vulnerability**. Do not open a public issue.

Include what you found, how to reproduce it, and the version (`python3 scripts/passbook.py --version` from the skill folder). We aim to acknowledge reports within five working days and to tell you what we plan to do within fifteen.

## Scope

The renderer reads local session log files (Claude Code, Codex CLI, Gemini CLI) or numbers you pass in, and prints text. It makes no network calls and writes no files. Reports about reading files outside the session log folders, executing content from a log, or crashing on crafted input are in scope.

## Safe harbour

We will not pursue legal action against good-faith research that follows this policy, avoids privacy violations and data destruction, and gives us reasonable time to fix the issue before disclosure.

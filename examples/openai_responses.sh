#!/usr/bin/env bash
# Upload passbook to the OpenAI API and mount it in a hosted shell.
# Needs OPENAI_API_KEY and dist/passbook.zip (bash tools/build.sh).
# Docs: https://developers.openai.com/api/docs/guides/tools-skills
set -euo pipefail

# 1. Create the skill (the zip holds one top-level folder with SKILL.md in it).
skill_id=$(curl -s -X POST 'https://api.openai.com/v1/skills' \
  -H "Authorization: Bearer $OPENAI_API_KEY" \
  -F 'files=@dist/passbook.zip;type=application/zip' | python3 -c 'import json,sys; print(json.load(sys.stdin)["id"])')
echo "skill: $skill_id"

# 2. Attach it to a hosted shell. Omit "version" to use the skill's default version.
curl -s 'https://api.openai.com/v1/responses' \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $OPENAI_API_KEY" \
  -d @- <<JSON
{
  "model": "gpt-5.5",
  "tools": [{
    "type": "shell",
    "environment": {
      "type": "container_auto",
      "skills": [{"type": "skill_reference", "skill_id": "$skill_id"}]
    }
  }],
  "input": "Run passbook with --weights openai and print the block."
}
JSON

# Local shell mode instead: no upload, point at the folder on your machine.
#   "environment": {"type": "local", "skills": [{"name": "passbook",
#     "description": "Fixed ASCII token usage report", "path": "/abs/path/to/skills/passbook"}]}

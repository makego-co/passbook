#!/usr/bin/env bash
# Build the upload packages in dist/:
#   passbook.zip       the skill folder at the top of the archive. Claude apps,
#                      the Claude API, the OpenAI API and most hosts want this shape.
#   passbook-flat.zip  SKILL.md at the root of the archive, for hosts that expect
#                      that shape (the Gemini app takes a folder or a zip with
#                      SKILL.md in its root folder; try passbook.zip first).
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
python3 "$root/tools/validate_skill.py" "$root/skills/passbook" >/dev/null || {
  python3 "$root/tools/validate_skill.py" "$root/skills/passbook"; exit 1; }
out="$root/dist"; rm -rf "$out"; mkdir -p "$out"
stage="$(mktemp -d)"; trap 'rm -rf "$stage"' EXIT
cp -R "$root/skills/passbook" "$stage/passbook"
find "$stage" \( -name __pycache__ -o -name '*.pyc' -o -name .DS_Store \) -prune -exec rm -rf {} +
(cd "$stage" && zip -qrX "$out/passbook.zip" passbook)
(cd "$stage/passbook" && zip -qrX "$out/passbook-flat.zip" .)
ls -1 "$out"

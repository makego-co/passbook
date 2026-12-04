#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 MakeGo Co.
"""Check a skill folder against the Agent Skills specification and the stricter
upload rules some hosts add. Stdlib only.

    python3 tools/validate_skill.py skills/passbook

Exit code 0 and "valid" when every check passes; otherwise one line per problem.
Checks: https://agentskills.io/specification (name, description, optional fields),
plus host rules: only the six standard frontmatter keys (Claude uploads reject
others), no XML tags in name or description, no reserved words in the name,
SKILL.md under 500 lines, every file SKILL.md points to exists, no stray
binaries (.DS_Store, .pyc) that make some uploads fail.
"""
import os
import re
import sys

STANDARD_KEYS = ("name", "description", "license", "compatibility", "metadata", "allowed-tools")
NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
RESERVED = ("anthropic", "claude")
STRAY = (".DS_Store", "Thumbs.db")


def _scalar(raw):
    raw = raw.strip()
    if len(raw) >= 2 and raw[0] == raw[-1] and raw[0] in "\"'":
        return raw[1:-1]
    return raw


def frontmatter(text):
    """Parse the small YAML subset skills use: scalars, plus one level of mapping."""
    if not text.startswith("---\n"):
        raise ValueError("SKILL.md must start with a --- frontmatter line")
    end = text.find("\n---\n", 4)
    if end < 0:
        raise ValueError("frontmatter has no closing --- line")
    meta, current = {}, None
    for line in text[4:end].split("\n"):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if line.startswith((" ", "\t")):
            if current is None or not isinstance(meta.get(current), dict):
                raise ValueError("indented line outside a mapping: %r" % line)
            key, sep, value = line.strip().partition(":")
            if not sep:
                raise ValueError("bad mapping line: %r" % line)
            meta[current][key.strip()] = _scalar(value)
            continue
        key, sep, value = line.partition(":")
        if not sep:
            raise ValueError("bad frontmatter line: %r" % line)
        key = key.strip()
        if value.strip() == "":
            meta[key], current = {}, key
        else:
            meta[key], current = _scalar(value), None
    return meta


def validate(folder):
    problems = []
    path = os.path.join(folder, "SKILL.md")
    if not os.path.isfile(path):
        return ["no SKILL.md in %s" % folder]
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    try:
        meta = frontmatter(text)
    except ValueError as exc:
        return [str(exc)]
    name, desc = meta.get("name"), meta.get("description")
    if not isinstance(name, str) or not 1 <= len(name) <= 64 or not NAME_RE.match(name):
        problems.append("name must be 1-64 chars of a-z, 0-9 and single hyphens, not starting or ending with one")
    elif name != os.path.basename(os.path.abspath(folder)):
        problems.append("name %r does not match the folder name %r" % (name, os.path.basename(folder)))
    if isinstance(name, str) and any(word in name for word in RESERVED):
        problems.append("name contains a reserved word (%s)" % ", ".join(RESERVED))
    if not isinstance(desc, str) or not 1 <= len(desc) <= 1024:
        problems.append("description must be 1-1024 characters")
    for field in ("name", "description"):
        if isinstance(meta.get(field), str) and re.search(r"[<>]", meta[field]):
            problems.append("%s must not contain < or >" % field)
    comp = meta.get("compatibility")
    if comp is not None and (not isinstance(comp, str) or not 1 <= len(comp) <= 500):
        problems.append("compatibility must be 1-500 characters")
    md = meta.get("metadata")
    if md is not None and (not isinstance(md, dict) or not all(isinstance(v, str) for v in md.values())):
        problems.append("metadata must map string keys to string values")
    extra = sorted(set(meta) - set(STANDARD_KEYS))
    if extra:
        problems.append("non-standard frontmatter keys (rejected by some hosts): %s" % ", ".join(extra))
    body = text.split("\n---\n", 1)[1]
    if body.count("\n") >= 500:
        problems.append("SKILL.md body is 500 lines or more; move detail into references/")
    for ref in sorted(set(re.findall(r"\b((?:scripts|references|assets|agents)/[\w./-]+\.\w+)", body))):
        if not os.path.exists(os.path.join(folder, ref)):
            problems.append("SKILL.md points to %s, which does not exist" % ref)
    for root, dirs, files in os.walk(folder):
        if "__pycache__" in dirs:
            problems.append("stray folder %s" % os.path.join(root, "__pycache__"))
            dirs.remove("__pycache__")
        for f in files:
            if f in STRAY or f.endswith((".pyc", ".pyo")):
                problems.append("stray file %s" % os.path.join(root, f))
    return problems


def main(argv):
    folders = argv[1:] or ["."]
    bad = 0
    for folder in folders:
        problems = validate(folder)
        if problems:
            bad += 1
            for p in problems:
                print("%s: %s" % (folder, p))
        else:
            print("%s: valid" % folder)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))

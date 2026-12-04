"""Tests for the passbook renderer and log readers. Stdlib only: python -m unittest discover -s tests -v"""
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SKILL = os.path.join(ROOT, "skills", "passbook")
SCRIPT = os.path.join(SKILL, "scripts", "passbook.py")
sys.dont_write_bytecode = True  # keep __pycache__ out of the skill folder, which the validator flags
sys.path.insert(0, os.path.dirname(SCRIPT))
sys.path.insert(0, os.path.join(ROOT, "tools"))

import passbook as pb  # noqa: E402
import validate_skill  # noqa: E402

FIXTURES = os.path.join(HERE, "fixtures")
GOLDEN = os.path.join(HERE, "golden")
CASES = ("measured", "estimated", "empty")


def load(name):
    with open(os.path.join(FIXTURES, name + ".json"), encoding="utf-8") as fh:
        return json.load(fh)


def golden(name):
    with open(os.path.join(GOLDEN, name), encoding="utf-8") as fh:
        return fh.read().rstrip("\n")


def fixture(name):
    return os.path.join(FIXTURES, name)


class Formatting(unittest.TestCase):
    def test_weighting_matches_the_reference_session(self):
        session = {"input": 34, "cache_write": 283171, "cache_read": 4884308, "output": 83421}
        self.assertAlmostEqual(pb.weighted_total(session, pb.PROFILES["anthropic"]), 1471911.8, places=1)
        self.assertAlmostEqual(pb.weighted_total(session, pb.PROFILES["openai"]), 1342954.55, places=2)
        self.assertAlmostEqual(pb.weighted_total(session, pb.PROFILES["flat"]), 5250934, places=1)

    def test_human_numbers(self):
        pairs = [(None, "n/a"), (0, "0"), (34, "34"), (999, "999"), (1000, "1.0k"), (9449, "9.4k"),
                 (9950, "10k"), (283171, "283k"), (999499, "999k"), (999500, "1.00M"), (4884308, "4.88M")]
        for value, text in pairs:
            self.assertEqual(pb.human(value), text, value)

    def test_bar_is_twenty_cells_rounded_half_up(self):
        for pct, cells in [(None, 0), (0, 0), (2.4, 0), (2.5, 1), (37.2, 7), (50, 10), (97.5, 20), (100, 20), (130, 20)]:
            drawn = pb.bar(pct)
            self.assertEqual(len(drawn), pb.BAR_CELLS + 2)
            self.assertEqual(drawn.count("#"), cells, pct)

    def test_verdict_thresholds(self):
        for used, verdict in [(499999, "low"), (500000, "watch"), (700000, "watch"), (700001, "high")]:
            self.assertEqual(pb.normalize({"context": {"used": used}})["verdict"], verdict, used)
        self.assertEqual(pb.normalize({})["verdict"], "n/a")

    def test_known_window_replaces_the_alert_line(self):
        m = pb.normalize({"context": {"used": 100000, "window": 200000}})
        self.assertEqual((m["verdict"], m["basis"]["window"]), ("watch", "known"))

    def test_surface_group_names_map_onto_the_fixed_rows(self):
        groups = pb.normalize(load("measured"))["groups"]
        self.assertAlmostEqual(groups["connectors"], 11.6, places=6)  # five named connectors summed
        self.assertAlmostEqual(groups["instructions"], 34.7, places=6)
        self.assertEqual(groups["subagents"], 0.0)

    def test_largest_remainder_adds_to_one_hundred(self):
        out = pb.largest_remainder(dict(zip(pb.GROUP_KEYS, [1, 1, 1, 0, 0, 0, 0])))
        self.assertAlmostEqual(sum(out.values()), 100.0, places=6)

    def test_bad_basis_is_rejected(self):
        with self.assertRaises(ValueError):
            pb.normalize({"basis": {"totals": "guess"}, "session": {"output": 1}})


class Weights(unittest.TestCase):
    def test_profiles_and_aliases(self):
        self.assertEqual(pb.resolve_weights("openai")[0], "openai")
        self.assertEqual(pb.resolve_weights("gpt")[0], "openai")
        self.assertEqual(pb.resolve_weights("gemini")[0], "google")
        self.assertEqual(pb.resolve_weights("claude")[0], "anthropic")
        self.assertEqual(pb.resolve_weights(None)[0], pb.DEFAULT_PROFILE)

    def test_auto_follows_vendor_then_source(self):
        self.assertEqual(pb.resolve_weights("auto", {"vendor": "google"})[0], "google")
        self.assertEqual(pb.resolve_weights("auto", {}, "codex")[0], "openai")
        self.assertEqual(pb.normalize({"source": "gemini"})["weights"]["name"], "google")

    def test_custom_weights(self):
        name, w = pb.resolve_weights("input=1,cache-read=0.05,cache_write=1.25,output=5")
        self.assertEqual(name, "custom")
        self.assertEqual(w, {"input": 1.0, "cache_read": 0.05, "cache_write": 1.25, "output": 5.0})
        self.assertEqual(pb.resolve_weights({"output": 8})[1]["output"], 8.0)

    def test_bad_weights_are_rejected(self):
        for spec in ("mistral-ish", "input=1,speed=2"):
            with self.assertRaises(ValueError):
                pb.resolve_weights(spec)

    def test_profile_is_printed_on_line_five(self):
        self.assertEqual(pb.render(load("measured"), fmt="block", weights="openai"), golden("measured-openai.block.txt"))
        self.assertTrue(pb.render(load("measured"), fmt="block").split("\n")[4].endswith("w=anthropic"))


class Contract(unittest.TestCase):
    def test_golden_blocks(self):
        for case in CASES:
            self.assertEqual(pb.render(load(case), fmt="block"), golden(case + ".block.txt"), case)

    def test_golden_full_output(self):
        for case in CASES:
            self.assertEqual(pb.render(load(case), fmt="full"), golden(case + ".full.md"), case)

    def test_shape_is_identical_for_every_input(self):
        blocks = [pb.render(load(c), fmt="block") for c in CASES]
        blocks += [golden(n) for n in ("claude-code.block.txt", "codex.block.txt", "gemini.block.txt")]
        blocks += [pb.render(load("empty"), fmt="block", weights="input=1,cache_read=1,cache_write=1,output=1")]
        first = None
        for block in blocks:
            lines = block.split("\n")
            self.assertEqual(len(lines), pb.BLOCK_LINES)
            self.assertLessEqual(max(len(ln) for ln in lines), 60)
            self.assertTrue(lines[0].startswith("PASSBOOK  turn "))
            labels = [ln[:10] for ln in lines]
            first = first or labels
            self.assertEqual(labels[1:], first[1:])

    def test_default_output_is_seven_bit_ascii(self):
        for case in CASES:
            for fmt in ("full", "block", "tag"):
                pb.render(load(case), fmt=fmt).encode("ascii")

    def test_rendering_is_deterministic(self):
        self.assertEqual(pb.render(load("measured")), pb.render(load("measured")))

    def test_unicode_charset_only_changes_the_bar_glyphs(self):
        plain = pb.render(load("measured"), fmt="block")
        fancy = pb.render(load("measured"), fmt="block", charset="unicode")
        self.assertEqual(fancy.replace("▓", "#").replace("░", "."), plain)

    def test_tag(self):
        self.assertEqual(pb.render(load("measured"), fmt="tag"), "[ctx~372k/1.00M 37% measured]")
        self.assertEqual(pb.render(load("empty"), fmt="tag"), "[ctx n/a n/a]")

    def test_text_slots(self):
        text = pb.render_text(pb.normalize(load("measured")))
        self.assertEqual(len(text), 5)
        self.assertTrue(text[0].startswith("- **instructions, 34.7%:**"))
        self.assertTrue(text[3].startswith("- **Next:**"))
        self.assertTrue(text[4].startswith("- **Caveat:**"))
        self.assertEqual(len(pb.render_text(pb.normalize(load("empty")))), 3)


class ClaudeCodeLog(unittest.TestCase):
    def setUp(self):
        self.data = pb.parse_claude(fixture("claude-code-session.jsonl"))

    def test_requests_are_deduplicated_and_summed(self):
        self.assertEqual(self.data["session"], {"requests": 8, "input": 40, "cache_write": 22000,
                                                "cache_read": 89200, "output": 2580})

    def test_turn_and_context(self):
        self.assertEqual(self.data["turn"], 2)
        self.assertEqual(self.data["context"]["used"], 17324)
        self.assertEqual(self.data["turn_usage"], {"in": 1214, "out": 970, "tools": 2})

    def test_split_adds_to_one_hundred_and_charges_subagents(self):
        groups = self.data["groups"]
        self.assertAlmostEqual(sum(groups.values()), 100.0, places=6)
        self.assertGreater(groups["subagents"], 20)
        self.assertGreater(groups["instructions"], groups["conversation"])
        self.assertEqual(self.data["basis"], {"totals": "transcript", "split": "estimated"})

    def test_golden_block(self):
        self.assertEqual(pb.render(self.data, fmt="block"), golden("claude-code.block.txt"))

    def test_tool_classification(self):
        for name, group in [("Read", "files_commands"), ("Bash", "files_commands"), ("WebFetch", "web_research"),
                            ("mcp__drive__search", "connectors"), ("Agent", "subagents"), ("TodoWrite", "other")]:
            self.assertEqual(pb.classify_tool(name, "claude"), group)


class CodexLog(unittest.TestCase):
    def setUp(self):
        self.data = pb.parse_codex(fixture("codex-rollout.jsonl"))

    def test_session_totals_come_from_the_running_total(self):
        # input_tokens includes cached input, so plain input is 154,700 - 121,000
        self.assertEqual(self.data["session"], {"requests": 8, "input": 33700, "cache_read": 121000,
                                                "cache_write": 0, "output": 2700})

    def test_null_and_duplicate_token_counts_are_skipped(self):
        self.assertEqual(self.data["session"]["requests"], 8)

    def test_context_window_and_turn(self):
        self.assertEqual(self.data["context"], {"used": 23450, "window": 400000})
        self.assertEqual(self.data["turn"], 2)
        self.assertEqual(self.data["turn_usage"], {"in": 10200, "out": 600, "tools": 2})

    def test_split(self):
        g = self.data["groups"]
        self.assertAlmostEqual(sum(g.values()), 100.0, places=6)
        self.assertGreater(g["files_commands"], g["connectors"])
        self.assertGreater(g["connectors"], 0)
        self.assertGreater(g["web_research"], 0)
        self.assertGreater(g["subagents"], 0)

    def test_golden_block(self):
        self.assertEqual(pb.render(self.data, fmt="block"), golden("codex.block.txt"))

    def test_tool_classification(self):
        for name, group in [("exec_command", "files_commands"), ("apply_patch", "files_commands"),
                            ("web_search", "web_research"), ("spawn_agent", "subagents"),
                            ("update_plan", "other"), ("github__create_issue", "connectors"),
                            ("some_mcp_tool", "connectors")]:
            self.assertEqual(pb.classify_tool(name, "codex"), group)


class GeminiLog(unittest.TestCase):
    def setUp(self):
        self.data = pb.parse_gemini(fixture("gemini-session.json"))

    def test_json_and_jsonl_sessions_agree(self):
        self.assertEqual(pb.parse_gemini(fixture("gemini-session.jsonl")), self.data)

    def test_totals(self):
        # cached is inside input; thoughts are billed as output
        self.assertEqual(self.data["session"], {"requests": 6, "input": 15050, "cache_read": 53500,
                                                "cache_write": 0, "output": 1390})

    def test_turn_and_context(self):
        self.assertEqual(self.data["turn"], 2)
        self.assertEqual(self.data["context"], {"used": 13155})
        self.assertEqual(self.data["turn_usage"], {"in": 1350, "out": 455, "tools": 1})

    def test_golden_block(self):
        self.assertEqual(pb.render(self.data, fmt="block"), golden("gemini.block.txt"))

    def test_tool_classification(self):
        for name, group in [("run_shell_command", "files_commands"), ("google_web_search", "web_research"),
                            ("save_memory", "other"), ("github__get_release", "connectors")]:
            self.assertEqual(pb.classify_tool(name, "gemini"), group)


class SourceDetection(unittest.TestCase):
    def test_sniff(self):
        self.assertEqual(pb.sniff(fixture("claude-code-session.jsonl")), "claude")
        self.assertEqual(pb.sniff(fixture("codex-rollout.jsonl")), "codex")
        self.assertEqual(pb.sniff(fixture("gemini-session.jsonl")), "gemini")
        self.assertEqual(pb.sniff(fixture("gemini-session.json")), "gemini")

    def test_auto_prefers_a_log_started_in_this_directory(self):
        with tempfile.TemporaryDirectory() as home:
            work = os.path.join(home, "work", "demo")
            os.makedirs(work)
            day = os.path.join(home, ".codex", "sessions", "2026", "12", "04")
            os.makedirs(day)
            with open(fixture("codex-rollout.jsonl"), encoding="utf-8") as fh:
                body = fh.read().replace('"cwd": "/work/demo"', '"cwd": "%s"' % work)
            with open(os.path.join(day, "rollout-2026-12-04T10-00-00-x.jsonl"), "w", encoding="utf-8") as fh:
                fh.write(body)
            old = dict(os.environ)
            os.environ.update({"HOME": home, "CODEX_HOME": os.path.join(home, ".codex"),
                               "CLAUDE_CONFIG_DIR": os.path.join(home, ".claude")})
            try:
                source, path = pb.find_log("auto", cwd=work)
            finally:
                os.environ.clear()
                os.environ.update(old)
            self.assertEqual(source, "codex")
            self.assertTrue(path.endswith("x.jsonl"))


class CommandLine(unittest.TestCase):
    def run_cli(self, *args, **kw):
        return subprocess.run([sys.executable, SCRIPT] + list(args), capture_output=True, text=True, **kw)

    def test_render_from_file_and_stdin(self):
        path = fixture("measured.json")
        from_file = self.run_cli("render", "--json", path, "--format", "block")
        with open(path, encoding="utf-8") as fh:
            from_stdin = self.run_cli("render", "--json", "-", "--format", "block", input=fh.read())
        self.assertEqual(from_file.returncode, 0, from_file.stderr)
        self.assertEqual(from_file.stdout.rstrip("\n"), golden("measured.block.txt"))
        self.assertEqual(from_file.stdout, from_stdin.stdout)

    def test_flags_alone(self):
        out = self.run_cli("render", "--turn", "3", "--ctx", "520000", "--totals-basis", "estimated", "--format", "tag")
        self.assertEqual(out.stdout.strip(), "[ctx~520k/1.00M 52% estimated]")

    def test_log_subcommand_and_transcript_alias(self):
        for cmd, flag in (("log", "--file"), ("transcript", "--transcript")):
            out = self.run_cli(cmd, flag, fixture("codex-rollout.jsonl"), "--format", "block")
            self.assertEqual(out.stdout.rstrip("\n"), golden("codex.block.txt"), cmd)
            self.assertIn("codex log", out.stderr)

    def test_weights_flag_reweights_the_split_too(self):
        flat = self.run_cli("log", "--file", fixture("codex-rollout.jsonl"), "--weights", "flat", "--format", "block")
        self.assertIn("w=flat", flat.stdout)
        self.assertNotEqual(flat.stdout.rstrip("\n"), golden("codex.block.txt"))

    def test_missing_log_fails_cleanly(self):
        out = self.run_cli("log", "--file", fixture("nope.jsonl"))
        self.assertEqual(out.returncode, 1)
        self.assertIn("no session log found", out.stderr)

    def test_bad_weights_fail_cleanly(self):
        out = self.run_cli("render", "--weights", "cheap")
        self.assertEqual(out.returncode, 2)
        self.assertIn("unknown weight profile", out.stderr)


class Package(unittest.TestCase):
    def read(self, *parts):
        with open(os.path.join(ROOT, *parts), encoding="utf-8") as fh:
            return fh.read()

    def test_skill_follows_the_agent_skills_spec(self):
        self.assertEqual(validate_skill.validate(SKILL), [])

    def test_frontmatter_uses_only_portable_keys(self):
        meta = validate_skill.frontmatter(self.read("skills", "passbook", "SKILL.md"))
        self.assertEqual(meta["name"], "passbook")
        self.assertLessEqual(set(meta), set(validate_skill.STANDARD_KEYS))
        self.assertEqual(meta["metadata"]["version"], pb.__version__)
        self.assertEqual(meta["metadata"]["format"], str(pb.FORMAT_VERSION))

    def test_skill_template_matches_the_renderer(self):
        self.assertIn(golden("measured.block.txt"), self.read("skills", "passbook", "SKILL.md"))

    def test_adapter_template_matches_the_renderer(self):
        for name in ("instructions.md", "instructions-compact.md"):
            self.assertIn(golden("measured.block.txt"), self.read("adapters", name), name)

    def test_compact_adapter_fits_tight_instruction_fields(self):
        body = self.read("adapters", "instructions-compact.md").split("<!-- paste below -->", 1)[1].strip()
        self.assertLessEqual(len(body), 3000)

    def test_manifests_parse_and_agree_on_version(self):
        plugin = json.loads(self.read(".claude-plugin", "plugin.json"))
        market = json.loads(self.read(".claude-plugin", "marketplace.json"))
        self.assertEqual(plugin["version"], pb.__version__)
        self.assertEqual(plugin["name"], "passbook")
        self.assertEqual(market["plugins"][0]["name"], plugin["name"])

    def test_codex_metadata_file(self):
        text = self.read("skills", "passbook", "agents", "openai.yaml")
        self.assertIn("display_name:", text)
        self.assertIn("allow_implicit_invocation: true", text)

    def test_changelog_names_this_version(self):
        self.assertIn("[%s]" % pb.__version__, self.read("CHANGELOG.md"))

    def test_readme_sample_is_real_output(self):
        self.assertIn(golden("codex.block.txt"), self.read("README.md"))

    def test_readme_examples_name_real_paths(self):
        readme = self.read("README.md")
        for path in re.findall(r"\]\((?!https?://|#)([^)]+)\)", readme):
            self.assertTrue(os.path.exists(os.path.join(ROOT, path)), path)


if __name__ == "__main__":
    unittest.main()

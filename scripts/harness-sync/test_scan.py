# /// script
# requires-python = ">=3.14"
# ///
"""Critical paths of scan.py. Run: uv run test_scan.py (SCAN=<path> tests another copy)."""

import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

SCAN = os.environ.get("SCAN") or str(pathlib.Path(__file__).with_name("scan.py"))


def put(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text + "\n")


class Scan(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = pathlib.Path(tempfile.mkdtemp())
        cls.root, cls.projects = cls.tmp / "root", cls.tmp / "projects"
        r = cls.root
        for s in ("shared", "unwired"):
            put(r / f"agents/skills/{s}/SKILL.md", "a shared skill")
        for w in ("alpha", "self"):
            put(r / w / "CLAUDE.md", f"# {w}\n@../agents/rules.md")
            (r / w / ".claude/skills").mkdir(parents=True)
            (r / w / f"source/{w}-repo").mkdir(parents=True)
            (r / w / ".claude/skills/shared").symlink_to("../../../agents/skills/shared")
            put(r / w / ".claude/skills/both/SKILL.md", "in both")
        (r / "alpha/.claude/skills/unwired").symlink_to("../../../agents/skills/unwired")
        (r / "alpha/.claude/skills/gone").symlink_to("../../../agents/skills/gone")
        put(r / "self/.claude/skills/self-only/SKILL.md", "Generic too.")
        put(r / "self/.claude/skills/shared-copy/SKILL.md", "own copy of a shared skill")
        put(r / "agents/skills/shared-copy/SKILL.md", "the shared one")
        put(r / "agents/docs/base.md", "the shared base")
        put(r / "agents/docs/at-path.md", "read at its path")
        put(r / "agents/docs/folder/inner.md", "one file of a shared doc folder")
        put(
            r / "agents/rules.md",
            "Run the pass in `../agents/docs/at-path.md` and `../agents/docs/folder/inner.md` yourself. Start one with `../agents/skills/unwired/run.py`.",
        )
        put(r / "self/.claude/docs/base.md", "Read ../agents/docs/base.md first; this adds the deltas.")
        put(r / "alpha/.claude/skills/names-ticket/SKILL.md", "Branch as DPT-1234.")
        put(r / "alpha/.claude/skills/drafting-mail/SKILL.md", "Not a draft.")
        put(r / "alpha/.claude/skills/draft/SKILL.md", "a draft")
        put(r / "alpha/.claude/skills/draft-wip/SKILL.md", "half done")
        put(r / "alpha/.claude/skills/names-repo/SKILL.md", "Run it in source/alpha-repo first.")
        put(r / "alpha/.claude/skills/names-none/SKILL.md", "Run the self-test before you hand back.")
        (r / "alpha/.claude/skills/names-none/broken.md").symlink_to("gone.md")
        put(r / "alpha/.claude/skills/names-none/draft/notes.md", "Only for the self workspace.")
        put(r / "agents/skills/router/references/r.md", "shared references")
        put(r / "self/.claude/skills/router/SKILL.md", "the workspace router")
        (r / "self/.claude/skills/router/references").symlink_to("../../../../agents/skills/router/references")
        put(r / "alpha/.claude/rules/rule-only.md", "a rule")
        put(r / "alpha/.claude/settings.json", '{"hooks": {}, "budget": 0.02}')
        put(r / "self/.claude/settings.json", '{"hooks": {}}')
        put(r / "lone/CLAUDE.md", "# not wired")
        put(r / "lone/.claude/skills/lone-skill/SKILL.md", "never imports the rules")
        cls.mem = cls.projects / re.sub(r"[/.]", "-", str((r / "alpha").resolve())) / "memory"
        put(cls.mem / "MEMORY.md", "- index")
        put(cls.mem / "note-self.md", "Seen in the self workspace too.")

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp)

    def run_scan(self, *args, env=None, check=True):
        p = subprocess.run(
            [sys.executable, SCAN, "--root", str(self.root), *args],
            capture_output=True,
            text=True,
            env=env,
        )
        if check:
            self.assertEqual(p.returncode, 0, p.stderr)
        return p

    def rows(self, *args, **kw):
        return {tuple(l.split("\t")[:3]): l.split("\t") for l in self.run_scan(*args, **kw).stdout.splitlines()[1:]}

    def scan(self, *extra, **kw):
        return self.rows("--projects", str(self.projects), "--name", "alpha=DPT", *extra, **kw)

    def test_unwired_folder_is_not_scanned(self):
        self.assertFalse([k for k in self.scan() if k[0] == "lone"])

    def test_for_unwired_folder_is_refused(self):
        self.assertNotEqual(self.run_scan("--for", "lone", check=False).returncode, 0)

    def test_draft_paths_skipped_but_draft_prefixed_word_listed(self):
        r = self.scan()
        self.assertFalse([k for k in r if k[2] in ("draft", "draft-wip")])
        self.assertIn(("alpha", "skill", "drafting-mail"), r)

    def test_names_decide_stays_or_proposed_home(self):
        r = self.scan()
        self.assertEqual(r["alpha", "skill", "names-ticket"][4:], ["DPT", "stays"])
        self.assertEqual(r["alpha", "skill", "names-repo"][4:], ["alpha-repo", "stays"])
        self.assertEqual(r["alpha", "skill", "names-none"][4:6], ["-", "../agents/skills"])

    def test_item_both_hold_or_linked_from_shared_is_not_listed(self):
        self.assertFalse([k for k in self.scan() if k[2] in ("both", "shared")])

    def test_stale_link_and_unwired_shared_item_are_listed(self):
        r = self.scan()
        self.assertIn(("alpha", "stale link", "gone"), r)
        self.assertIn(("self", "not wired", "unwired"), r)
        self.assertNotIn(("alpha", "not wired", "unwired"), r)

    def test_doc_rules_md_reads_at_its_path_is_not_unwired(self):
        r = self.scan()
        self.assertIn(("alpha", "not wired", "base.md"), r)
        self.assertFalse([k for k in r if k[2] == "at-path.md"])
        self.assertIn(("self", "not wired", "folder"), r)
        self.assertIn(("self", "not wired", "unwired"), r)

    def test_shadow_listed_and_delta_not(self):
        r = self.scan()
        self.assertIn(("self", "shadows shared", "shared-copy"), r)
        self.assertFalse([k for k in r if k[0] == "self" and k[2] in ("base.md", "router")])

    def test_rule_and_setting_only_one_holds_are_listed(self):
        r = self.scan()
        self.assertIn(("alpha", "rule", "rule-only"), r)
        self.assertIn(("alpha", "setting", "budget"), r)

    def test_memory_note_listed_and_index_is_not(self):
        r = self.scan()
        self.assertEqual(r["alpha", "memory", "note-self"][4:6], ["self", "stays"])
        self.assertNotIn(("alpha", "memory", "MEMORY"), r)

    def test_memory_found_under_config_dir_with_no_projects_flag(self):
        cfg = self.tmp / "cfg"
        put(cfg / "projects" / self.mem.relative_to(self.projects) / "note-cfg.md", "Generic.")
        env = {**os.environ, "HOME": str(self.tmp / "nohome"), "CLAUDE_CONFIG_DIR": str(cfg)}
        self.assertIn(("alpha", "memory", "note-cfg"), self.rows(env=env))

    def test_for_lists_what_the_other_holds_and_it_lacks(self):
        r = self.scan("--for", "self")
        self.assertIn(("alpha", "skill", "names-none"), r)
        self.assertFalse([k for k in r if k[2] == "self-only"])
        self.assertIn(("self", "not wired", "unwired"), r)

    def test_settings_file_that_is_not_an_object_does_not_stop_the_scan(self):
        s = self.root / "self/.claude/settings.json"
        old = s.read_text()
        s.write_text("[1]\n")
        try:
            self.assertIn(("alpha", "skill", "names-none"), self.scan())
        finally:
            s.write_text(old)


if __name__ == "__main__":
    unittest.main()

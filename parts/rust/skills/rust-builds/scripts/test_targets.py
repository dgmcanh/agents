"""Critical paths of cap-targets and stale-targets on a temp workspace. Run: uv run test_targets.py"""

import json
import os
import pathlib
import subprocess
import tempfile
import unittest

HERE = pathlib.Path(__file__).parent
EXT = os.environ.get("EXT", ".py")


def run(name, *args):
    path = HERE / f"{name}{EXT}"
    cmd = ["sh", str(path)] if EXT == ".sh" else ["python3.14", str(path)]
    return subprocess.run([*cmd, *args], capture_output=True, text=True)


class Cap(unittest.TestCase):
    def setUp(self):
        self.r = pathlib.Path(tempfile.mkdtemp())

    def crate(self, rel, tag=True, idle=True):
        d = self.r / rel
        (d / "src").mkdir(parents=True)
        (d / "src/lib.rs").write_text("")
        (d / "Cargo.toml").write_text('[package]\nname = "x"\nversion = "0.1.0"\nedition = "2021"\n')
        (d / "target/debug/deps").mkdir(parents=True)
        (d / "target/debug/deps/libx.rlib").write_bytes(b"\0" * 65536)
        if tag:
            (d / "target/CACHEDIR.TAG").write_text("Signature: 8a477f597d28d172789f06886806bc55\n")
        if idle:
            for p in [d / "target", *(d / "target").rglob("*")]:
                os.utime(p, (1767225600, 1767225600))

    def built(self, rel):
        return (self.r / rel / "target/debug/deps/libx.rlib").exists()

    def test_cleans_an_idle_target_over_the_cap_in_a_checkout_and_a_worktree_only(self):
        for rel in ("source/app", ".workspace/.wt/app-x"):
            self.crate(rel)
        run("cap-targets", str(self.r), "1")
        self.assertEqual([self.built("source/app"), self.built(".workspace/.wt/app-x")], [True, True])
        run("cap-targets", str(self.r), "0")
        self.assertEqual([self.built("source/app"), self.built(".workspace/.wt/app-x")], [False, False])

    def test_takes_the_workspace_from_claude_project_dir_when_no_root_is_given(self):
        self.crate("source/app")
        path = HERE / f"cap-targets{EXT}"
        cmd = ["sh", str(path)] if EXT == ".sh" else ["python3.14", str(path)]
        fake = pathlib.Path(tempfile.mkdtemp())
        (fake / "du").write_text("#!/bin/sh\necho 41943040\n")
        (fake / "du").chmod(0o755)
        env = {**os.environ, "CLAUDE_PROJECT_DIR": str(self.r), "PATH": f"{fake}:{os.environ['PATH']}"}
        subprocess.run(cmd, env=env, capture_output=True)
        self.assertFalse(self.built("source/app"))

    def test_leaves_a_target_a_build_wrote_to_in_the_last_30_minutes(self):
        self.crate("source/busy", idle=False)
        self.crate("source/cross")
        (self.r / "source/cross/target/aarch64-apple-darwin/debug/deps").mkdir(parents=True)
        for p in ("target", "target/aarch64-apple-darwin", "target/aarch64-apple-darwin/debug"):
            os.utime(self.r / "source/cross" / p, (1767225600, 1767225600))
        run("cap-targets", str(self.r), "0")
        self.assertEqual([self.built("source/busy"), self.built("source/cross")], [True, True])

    def test_cleans_only_folders_cargo_made_and_never_under_node_modules(self):
        self.crate("source/plain", tag=False)
        self.crate("source/untagged", tag=False)
        (self.r / "source/untagged/target/.rustc_info.json").write_text("{}")
        for p in ("target", "target/.rustc_info.json"):
            os.utime(self.r / "source/untagged" / p, (1767225600, 1767225600))
        self.crate("source/app/node_modules/pkg")
        run("cap-targets", str(self.r), "0")
        got = [self.built(x) for x in ("source/plain", "source/untagged", "source/app/node_modules/pkg")]
        self.assertEqual(got, [True, False, True])

    def test_logs_a_target_it_could_not_clean_when_cargo_is_missing(self):
        self.crate("source/app")
        env = {**os.environ, "PATH": "/usr/bin:/bin"}
        path = HERE / f"cap-targets{EXT}"
        cmd = ["sh", str(path)] if EXT == ".sh" else ["/usr/bin/env", "python3.14", str(path)]
        env["PATH"] += ":" + os.path.dirname(
            subprocess.run(["which", "python3.14"], capture_output=True, text=True).stdout.strip()
        )
        subprocess.run([*cmd, str(self.r), "0"], env=env, capture_output=True)
        log = (self.r / ".workspace/cap-targets.log").read_text()
        self.assertIn("cargo clean failed", log)
        self.assertTrue(self.built("source/app"))


class Stale(unittest.TestCase):
    def test_lists_each_cargo_target_once_with_its_owner(self):
        r = pathlib.Path(tempfile.mkdtemp())
        for rel in (
            "source/app/target",
            "source/app/target/debug/build/x/target",
            "source/app/node_modules/pkg/target",
            ".workspace/.wt/app-x/target",
        ):
            (r / rel).mkdir(parents=True)
            (r / rel / "CACHEDIR.TAG").write_text("")
        (r / "source/lib/target").mkdir(parents=True)
        (r / "source/untagged/target").mkdir(parents=True)
        (r / "source/untagged/target/.rustc_info.json").write_text("{}")
        (r / ".workspace/board").mkdir(parents=True)
        rows = {tuple(line.split("\t")[1:]) for line in run("stale-targets", str(r)).stdout.splitlines()}
        expected = {
            ("source/app/target", "(checkout)"),
            (".workspace/.wt/app-x/target", "-"),
            ("source/untagged/target", "(checkout)"),
        }
        self.assertEqual(rows, expected)

    def test_names_the_board_item_that_owns_a_target(self):
        r = pathlib.Path(tempfile.mkdtemp())
        for rel in ("artifacts/t/blk/t.1/build/target", "artifacts/gone/blk/g.1/target"):
            (r / ".workspace/board" / rel).mkdir(parents=True)
            (r / ".workspace/board" / rel / "CACHEDIR.TAG").write_text("")
        items = r / "items.json"
        items.write_text(json.dumps({"items": [{"id": "t.1", "status": "in progress"}]}))
        rows = {
            tuple(line.split("\t")[1:])
            for line in run("stale-targets", str(r), "--statuses", str(items)).stdout.splitlines()
        }
        expected = {
            (".workspace/board/artifacts/t/blk/t.1/build/target", ".workspace/board/artifacts/t/blk/t.1 (in progress)"),
            (".workspace/board/artifacts/gone/blk/g.1/target", "(no item)"),
        }
        self.assertEqual(rows, expected)
        bare = {tuple(line.split("\t")[1:]) for line in run("stale-targets", str(r)).stdout.splitlines()}
        self.assertEqual({o for _, o in bare}, {"(status not given)"})


if __name__ == "__main__":
    unittest.main()

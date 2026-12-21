"""The edit gate on stdin against a hand-made lock: run with `python3.14 hooks/tests/test_edit_gate.py` from the part."""

import json
import os
import subprocess
import sys
import tempfile
import unittest

HOOK = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "edit-gate.py")


class EditGate(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        t = os.path.realpath(self.tmp.name)
        self.ws, self.home, self.src = (os.path.join(t, d) for d in ("ws", "home", "src"))
        os.makedirs(os.path.join(self.ws, ".claude/handbook"))
        os.makedirs(os.path.join(self.src, "parts/sample/skills/sample"))
        open(os.path.join(self.ws, ".claude/handbook.toml"), "w").close()
        self.lock(
            os.path.join(self.ws, ".claude/handbook"),
            [
                {"kind": "link", "path": ".claude/parts/sample", "to": "x", "parts": ["sample"]},
                {
                    "kind": "link",
                    "path": ".claude/skills/sample",
                    "to": "../parts/sample/skills/sample",
                    "parts": ["sample"],
                },
                {
                    "kind": "copy",
                    "path": ".claude/rules/handbook/sample/rules/b.md",
                    "sha256": "0",
                    "parts": ["sample"],
                },
                {
                    "kind": "member",
                    "file": ".claude/settings.local.json",
                    "at": ["permissions", "deny"],
                    "value": "X",
                    "parts": ["sample"],
                },
            ],
        )
        self.lock(
            os.path.join(self.home, ".handbook/state"),
            [{"kind": "link", "path": ".claude/skills/su", "to": "../parts/u/skills/su", "parts": ["u"]}],
        )

    def tearDown(self):
        self.tmp.cleanup()

    def lock(self, state, targets):
        os.makedirs(state, exist_ok=True)
        with open(os.path.join(state, "lock.json"), "w") as f:
            json.dump({"version": 1, "targets": targets}, f)

    def call(self, tool, cwd=None, **tool_input):
        env = {"PATH": os.environ["PATH"], "HOME": self.home, "CLAUDE_PROJECT_DIR": self.ws}
        data = {"tool_name": tool, "tool_input": tool_input, "cwd": cwd or self.ws}
        p = subprocess.run([sys.executable, HOOK], input=json.dumps(data), capture_output=True, text=True, env=env)
        self.assertEqual(p.returncode, 0, p.stderr)
        return json.loads(p.stdout)["hookSpecificOutput"]["permissionDecisionReason"] if p.stdout.strip() else None

    def refused(self, tool, **kw):
        reason = self.call(tool, **kw)
        self.assertIsNotNone(reason, f"{tool} {kw} passed")
        self.assertIn("handbook apply", reason)
        return reason

    def test_an_edit_of_each_kind_of_applied_output_is_refused_naming_handbook(self):
        ws = self.ws
        for path in [
            ".claude/skills/sample",
            ".claude/skills/sample/SKILL.md",
            ".claude/parts/sample/part.toml",
            ".claude/rules/handbook/sample/rules/b.md",
            ".claude/settings.local.json",
            ".claude/handbook/lock.json",
            ".claude/handbook/requests/r1.json",
        ]:
            self.refused("Edit", file_path=os.path.join(ws, path))
        self.refused("Write", file_path=".claude/skills/sample/SKILL.md")
        self.refused("MultiEdit", file_path=os.path.join(ws, ".claude/settings.local.json"))
        self.refused("NotebookEdit", notebook_path=os.path.join(ws, ".claude/parts/sample/n.ipynb"))
        self.assertIn("`sample`", self.refused("Edit", file_path=os.path.join(ws, ".claude/skills/sample/SKILL.md")))

    def test_a_file_handbook_does_not_own_and_the_part_folder_itself_pass(self):
        for path in [
            os.path.join(self.ws, "src/main.rs"),
            os.path.join(self.ws, ".claude/settings.json"),
            os.path.join(self.ws, ".claude/skills/mine/SKILL.md"),
            os.path.join(self.src, "parts/sample/skills/sample/SKILL.md"),
        ]:
            self.assertIsNone(self.call("Write", file_path=path), path)
        self.assertIsNone(self.call("Read", file_path=os.path.join(self.ws, ".claude/handbook/lock.json")))

    def test_each_shell_writer_naming_applied_output_is_refused(self):
        for command in [
            "echo x > .claude/skills/sample/SKILL.md",
            "echo x >> .claude/settings.local.json",
            "printf x 2> .claude/handbook/lock.json",
            "cat a | tee -a .claude/settings.local.json",
            "rm -f .claude/rules/handbook/sample/rules/b.md",
            "mv .claude/skills/sample /tmp/b",
            "sed -i '' 's/a/b/' .claude/settings.local.json",
            "cp /tmp/x .claude/skills/sample/SKILL.md",
            "ln -sf /tmp/x .claude/skills/sample",
            "cd .claude && rm handbook/lock.json",
            "true\nrm .claude/parts/sample/part.toml",
            "rm $CLAUDE_PROJECT_DIR/.claude/skills/sample/SKILL.md",
            "rm ~/.claude/skills/su/SKILL.md",
            "handbook list > .claude/settings.local.json",
        ]:
            self.refused("Bash", command=command)

    def test_a_read_a_copy_out_and_a_handbook_command_pass(self):
        for command in [
            "cat .claude/settings.local.json",
            "cp .claude/skills/sample/SKILL.md /tmp/x",
            "grep -r x .claude/rules/handbook 2>&1",
            "echo 'rm .claude/skills/sample' > /tmp/note",
            "handbook apply",
            "handbook off sample && handbook apply",
            "ls .claude/parts > /tmp/out 2>&1",
        ]:
            self.assertIsNone(self.call("Bash", command=command), command)

    def test_removing_or_moving_a_folder_that_holds_applied_output_is_refused(self):
        for command in [
            "rm -rf .claude",
            "rm -rf .claude/handbook",
            "rm -rf .claude/skills",
            "rm -rf .",
            "mv .claude /tmp/x",
            "rm .claude/handbook/lock.*",
        ]:
            self.refused("Bash", command=command)
        for command in ["rm -rf .claude/skills/mine", "rm -rf /tmp/scratch", "mv /tmp/a ~"]:
            self.assertIsNone(self.call("Bash", command=command), command)

    def test_a_copy_into_a_folder_over_applied_output_is_refused(self):
        for command in [
            "cp /tmp/settings.local.json .claude/",
            "cp -t .claude /tmp/settings.local.json",
            "cp --target-directory=.claude /tmp/settings.local.json",
            "mv /tmp/lock.json .claude/handbook",
        ]:
            self.refused("Bash", command=command)
        self.assertIsNone(self.call("Bash", command="cp .claude/settings.local.json /tmp/"))

    def test_a_writer_behind_a_wrapper_a_shell_or_a_substitution_is_refused(self):
        s = ".claude/settings.local.json"
        for command in [
            f"sudo rm {s}",
            f"env X=1 rm {s}",
            f"command rm {s}",
            f"bash -c 'rm {s}'",
            f'sh -lc "echo x > {s}"',
            f"echo `echo x > {s}`",
            f"echo x >&{s}",
            f"true;>{s}",
            f"cat >{s} <<EOF\nit's\nEOF",
            f"sed -ni 's/a/b/p' {s}",
            f"(cd /tmp); rm {s}",
            "pushd .claude && rm settings.local.json",
            f"X={s}; rm $X",
            f"sudo -u root rm {s}",
            f"nice -n 5 rm {s}",
            f"{{ rm {s}; }}",
            f"if true; then rm {s}; fi",
            f"for i in 1; do cp a {s}; done",
            f"! rm {s}",
            "{ cd .claude; }; rm settings.local.json",
            f"echo x > >(tee {s})",
            f'echo "$(rm {s})"',
            f'x="`rm {s}`"',
            f"xargs -n 1 rm {s}",
            f"timeout 5 rm {s}",
            f"echo $((1<<2))\nrm {s}",
            f"echo 'a<<b' > /tmp/n\nrm {s}",
            f"echo $((n<<shift)) > /tmp/n\nrm {s}",
            f"x=$(cat <<'EOF'\nbody\nEOF)\nrm {s}",
            f"export X={s}; rm $X",
            f"cat > /tmp/n <<EOF\nEOF \nrm {s}\nEOF",
            f"echo $((1<<4))\nrm {s}\ncase $x in\n  4) echo four ;;\nesac",
            f"cat > /tmp/notes.md <<'EOF'\nintro\nEOF) won't parse\nEOF\nrm {s}",
            f"x=$(cat <<'EOF')\nrm {s}\nEOF",
            f"cat > /tmp/notes.md <<'EOF'\nintro\nEOF) won't parse\nEOF\necho \"$(rm {s})\"",
            f"cat > /tmp/n.md <<'EOF'\nm=$(cat <<'X'\nEOF)\nThen python3 - <<'PY' reads it.\nEOF\nrm {s}\npython3 - <<'PY'\nprint(1)\nPY",
        ]:
            self.refused("Bash", command=command)
        for command in [
            f"cat > /tmp/n.md <<'EOF'\nrm {s}\nEOF",
            "echo x >/tmp/o 2>&1",
            "(cd .claude); rm settings.local.json",
            f"cat > /tmp/n <<\\EOF\nrm {s}\nEOF",
            f"cat > /tmp/n <<'END-X'\nrm {s}\nEND-X",
            f"D=/tmp rm $D/x; cd; rm {s}",
            f"git commit -m 'docs: never `rm {s}` by hand'",
            f"echo '$(rm {s})' > /tmp/note",
        ]:
            self.assertIsNone(self.call("Bash", command=command), command)

    @unittest.skipUnless(sys.platform == "darwin", "the macOS file system ignores case")
    def test_a_path_in_another_case_is_the_same_file(self):
        self.refused("Edit", file_path=os.path.join(self.ws, ".CLAUDE/SETTINGS.LOCAL.JSON"))

    def test_a_malformed_lock_still_guards_itself_and_every_other_scope(self):
        state = os.path.join(self.ws, ".claude/handbook")
        for body in ["[]", '{"targets": null}', '{"targets": [{"kind": "link"}, 3]}', "{"]:
            with open(os.path.join(state, "lock.json"), "w") as f:
                f.write(body)
            self.refused("Edit", file_path=os.path.join(state, "lock.json"))
            self.refused("Write", file_path=os.path.join(self.home, ".claude/skills/su/SKILL.md"))

    def test_the_user_scope_lock_guards_its_targets_from_any_workspace(self):
        self.refused("Write", file_path=os.path.join(self.home, ".claude/skills/su/SKILL.md"))
        for name in ["lock.json", "requests/r1.json"]:
            self.refused("Edit", file_path=os.path.join(self.home, ".handbook/state", name))

    def test_a_listed_workspace_is_guarded_from_a_session_outside_it(self):
        other = os.path.join(os.path.dirname(self.ws), "other")
        self.lock(
            os.path.join(other, ".claude/handbook"),
            [{"kind": "link", "path": ".claude/skills/o", "to": "x", "parts": ["o"]}],
        )
        with open(os.path.join(self.home, ".handbook/state/workspaces"), "w") as f:
            f.write(other + "\n")
        self.refused("Write", file_path=os.path.join(other, ".claude/skills/o/SKILL.md"))

    def gate_part(self):
        """Part `g` of the source, on in the workspace, whose gate runs `hooks/g.sh` through its folder link."""
        os.makedirs(os.path.join(self.src, "parts/g/hooks"))
        for f in ["hooks/g.sh", "README.md"]:
            open(os.path.join(self.src, "parts/g", f), "w").close()
        os.makedirs(os.path.join(self.ws, ".claude/parts"))
        os.symlink(os.path.join(self.src, "parts/g"), os.path.join(self.ws, ".claude/parts/g"))
        script = '"$CLAUDE_PROJECT_DIR/.claude/parts/g/hooks/g.sh"'
        command = f"[ -f {script} ] || exit 2; sh {script}"
        state = os.path.join(self.ws, ".claude/handbook")
        with open(os.path.join(state, "lock.json")) as f:
            targets = json.load(f)["targets"]
        targets.append(
            {
                "kind": "member",
                "file": ".claude/settings.local.json",
                "at": ["hooks", "PreToolUse"],
                "value": {"matcher": "Bash", "hooks": [{"type": "command", "command": command}]},
                "parts": ["g"],
                "gate": True,
            }
        )
        self.lock(state, targets)

    def test_removing_or_moving_a_gate_part_in_its_source_is_refused(self):
        self.gate_part()
        for command in [
            "rm -rf parts/g",
            "rm -rf parts",
            "rm parts/g/hooks/g.sh",
            "mv parts/g parts/h",
            "git rm -r parts/g",
            "git mv parts/g parts/h",
            f"cd /tmp && git -C {self.src} rm -rq parts/g",
        ]:
            reason = self.refused("Bash", command=command, cwd=self.src)
            self.assertIn("handbook off g", reason, command)
        for command in [
            "rm parts/g/README.md",
            "sed -i '' 's/a/b/' parts/g/hooks/g.sh",
            "rm -rf parts/sample",
            "git rm parts/sample/skills/sample/SKILL.md",
        ]:
            self.assertIsNone(self.call("Bash", command=command, cwd=self.src), command)
        self.assertIsNone(self.call("Write", file_path=os.path.join(self.src, "parts/g/hooks/g.sh")))

    def test_removing_or_moving_a_file_of_a_part_a_scope_applies_is_refused(self):
        os.makedirs(os.path.join(self.src, "parts/kit/hooks"))
        open(os.path.join(self.src, "parts/kit/hooks/_lib.py"), "w").close()
        os.makedirs(os.path.join(self.ws, ".claude/parts"))
        os.symlink(os.path.join(self.src, "parts/kit"), os.path.join(self.ws, ".claude/parts/kit"))
        state = os.path.join(self.ws, ".claude/handbook")
        with open(os.path.join(state, "lock.json")) as f:
            targets = json.load(f)["targets"]
        self.lock(state, targets + [{"kind": "link", "path": ".claude/parts/kit", "to": "x", "parts": ["kit"]}])
        for command in [
            "git mv parts/kit/hooks/_lib.py parts/other/_lib.py",
            "rm parts/kit/hooks/_lib.py",
            "rm -rf parts/kit",
            "mv parts/kit parts/kit2",
        ]:
            reason = self.refused("Bash", command=command, cwd=self.src)
            self.assertIn("copy it", reason.lower(), command)
        for command in ["cp parts/kit/hooks/_lib.py parts/other/_lib.py", "sed -i '' 's/a/b/' parts/kit/hooks/_lib.py"]:
            self.assertIsNone(self.call("Bash", command=command, cwd=self.src), command)

    def test_a_workspace_with_no_lock_refuses_nothing(self):
        os.remove(os.path.join(self.ws, ".claude/handbook/lock.json"))
        os.remove(os.path.join(self.home, ".handbook/state/lock.json"))
        self.assertIsNone(self.call("Write", file_path=os.path.join(self.ws, ".claude/settings.local.json")))
        self.assertIsNone(self.call("Bash", command="rm -r .claude/skills/sample"))


class VersionGate(unittest.TestCase):
    """A commit in a parts source that changes a part must raise its version in the same commit."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = os.path.realpath(self.tmp.name)
        self.git("init", "-q")
        self.write("parts/sample/part.toml", 'name = "sample"\nversion = "1.2.0"\n')
        self.write("parts/sample/SKILL.md", "a\n")
        self.write("README.md", "r\n")
        self.git("add", ".")
        self.git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "init")

    def tearDown(self):
        self.tmp.cleanup()

    def git(self, *args):
        subprocess.run(["git", "-C", self.repo, *args], check=True, capture_output=True)

    def write(self, rel, text):
        os.makedirs(os.path.dirname(os.path.join(self.repo, rel)), exist_ok=True)
        with open(os.path.join(self.repo, rel), "w") as f:
            f.write(text)

    def bash(self, command):
        env = {"PATH": os.environ["PATH"], "HOME": self.repo, "CLAUDE_PROJECT_DIR": self.repo}
        data = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": self.repo}
        p = subprocess.run([sys.executable, HOOK], input=json.dumps(data), capture_output=True, text=True, env=env)
        self.assertEqual(p.returncode, 0, p.stderr)
        return json.loads(p.stdout)["hookSpecificOutput"]["permissionDecisionReason"] if p.stdout.strip() else None

    def test_an_only_commit_of_a_part_file_without_a_raised_version_is_refused(self):
        self.write("parts/sample/SKILL.md", "b\n")
        reason = self.bash(f"git -C {self.repo} commit --only -m 'fix: x' -- parts/sample/SKILL.md")
        self.assertIn("`sample`", reason)
        self.assertIn("parts/sample/part.toml", reason)

    def test_a_version_raised_on_disk_but_left_out_of_the_only_paths_is_refused(self):
        self.write("parts/sample/SKILL.md", "b\n")
        self.write("parts/sample/part.toml", 'name = "sample"\nversion = "1.2.1"\n')
        self.assertIsNotNone(self.bash("git commit --only -m x -- parts/sample/SKILL.md"))

    def test_an_only_commit_with_the_raised_part_toml_passes(self):
        self.write("parts/sample/SKILL.md", "b\n")
        self.write("parts/sample/part.toml", 'name = "sample"\nversion = "2.0.0"\n')
        self.assertIsNone(self.bash("git commit --only -m x -- parts/sample/SKILL.md parts/sample/part.toml"))

    def test_a_staged_commit_reads_the_staged_part_toml(self):
        self.write("parts/sample/SKILL.md", "b\n")
        self.git("add", "parts/sample/SKILL.md")
        self.write("parts/sample/part.toml", 'name = "sample"\nversion = "1.3.0"\n')
        self.assertIsNotNone(self.bash("git commit -m x"))
        self.git("add", "parts/sample/part.toml")
        self.assertIsNone(self.bash("git commit -m x"))

    def test_a_commit_all_reads_the_working_tree(self):
        self.write("parts/sample/SKILL.md", "b\n")
        self.assertIsNotNone(self.bash(f"cd {self.repo} && git commit -am x"))
        self.write("parts/sample/part.toml", 'name = "sample"\nversion = "1.2.1"\n')
        self.assertIsNone(self.bash(f"cd {self.repo} && git commit -am x"))

    def test_a_new_part_and_a_file_outside_parts_pass(self):
        self.write("parts/new/part.toml", 'name = "new"\nversion = "0.1.0"\n')
        self.write("README.md", "s\n")
        self.assertIsNone(self.bash("git commit --only -m x -- parts/new/part.toml README.md"))

    def test_commit_own_reads_the_files_and_the_version_from_its_patch(self):
        script = "uv run .claude/parts/self-git/scripts/commit-own.py"
        patch = os.path.join(self.repo, "p.diff")
        skill = "--- a/parts/sample/SKILL.md\n+++ b/parts/sample/SKILL.md\n@@ -1 +1 @@\n-a\n+b\n"
        with open(patch, "w") as f:
            f.write("diff --git a/parts/sample/SKILL.md b/parts/sample/SKILL.md\n" + skill)
        self.assertIsNotNone(self.bash(f"{script} {self.repo} {patch} -m 'fix: x'"))
        with open(patch, "a") as f:
            f.write(
                "diff --git a/parts/sample/part.toml b/parts/sample/part.toml\n--- a/parts/sample/part.toml\n"
                '+++ b/parts/sample/part.toml\n@@ -2 +2 @@\n-version = "1.2.0"\n+version = "1.2.1"\n'
            )
        self.assertIsNone(self.bash(f"{script} {self.repo} {patch} -m 'fix: x'"))
        self.assertIsNone(self.bash(f"{script} -m 'fix: x' {self.repo} {patch}"))
        with open(patch, "w") as f:
            f.write("diff --git a/parts/sample/SKILL.md b/parts/sample/SKILL.md\n" + skill)
        self.assertIsNotNone(self.bash(f"{script} -m 'fix: x' {self.repo} {patch}"))

    def test_a_patch_quoting_a_diff_header_inside_a_file_changes_no_part(self):
        patch = os.path.join(self.repo, "p.diff")
        with open(patch, "w") as f:
            f.write(
                'diff --git a/README.md b/README.md\n@@ -1 +1 @@\n-r\n+x("diff --git a/parts/sample/SKILL.md b/x")\n'
            )
        self.assertIsNone(self.bash(f"uv run commit-own.py {self.repo} {patch} -m x"))

    def test_a_command_that_only_names_commit_own_is_no_commit(self):
        patch = os.path.join(self.repo, "p.diff")
        with open(patch, "w") as f:
            f.write("diff --git a/parts/sample/SKILL.md b/parts/sample/SKILL.md\n@@ -1 +1 @@\n-a\n+b\n")
        self.assertIsNone(self.bash(f"grep -n commit-own.py {self.repo} {patch}"))

    def test_a_part_file_added_in_the_same_command_counts_as_staged(self):
        self.write("parts/sample/SKILL.md", "b\n")
        self.assertIsNotNone(self.bash("git add parts/sample/SKILL.md && git commit -m x"))

    def test_a_folder_pathspec_reaches_the_part_files_under_it(self):
        self.write("parts/sample/SKILL.md", "b\n")
        for spec in ("parts/sample", "parts", "."):
            self.assertIsNotNone(self.bash(f"git commit --only -m x -- {spec}"), spec)

    def test_commit_own_behind_runner_options_is_still_a_commit(self):
        patch = os.path.join(self.repo, "p.diff")
        with open(patch, "w") as f:
            f.write("diff --git a/parts/sample/SKILL.md b/parts/sample/SKILL.md\n@@ -1 +1 @@\n-a\n+b\n")
        for runner in ("uv run --with rich", "python3.14 -I"):
            self.assertIsNotNone(self.bash(f"{runner} x/commit-own.py {self.repo} {patch} -m x"), runner)

    def test_a_git_rm_or_mv_in_the_same_command_counts_as_staged(self):
        self.write("parts/sample/sub/x.md", "x\n")
        self.git("add", ".")
        self.git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "sub")
        self.assertIsNotNone(self.bash("git rm parts/sample/sub/x.md && git commit -m x"))
        self.assertIsNotNone(self.bash("git mv README.md parts/sample/README.md && git commit -m x"))

    def test_untracked_files_and_attached_messages_are_no_commit_all(self):
        self.write("parts/sample/SKILL.md", "b\n")
        self.write("README.md", "s\n")
        self.git("add", "README.md")
        self.assertIsNone(self.bash("git commit -u -m x"))
        self.assertIsNone(self.bash("git commit -mfeat"))

    def test_a_message_that_looks_like_a_flag_is_read_as_the_message(self):
        self.write("parts/sample/SKILL.md", "b\n")
        self.git("add", "parts/sample/SKILL.md")
        self.assertIsNotNone(self.bash("git commit -m --"))
        self.assertIsNotNone(self.bash("git commit -m -a"))


if __name__ == "__main__":
    unittest.main()

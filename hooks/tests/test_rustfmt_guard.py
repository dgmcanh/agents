# /// script
# requires-python = ">=3.14"
# ///
"""Feeds Bash calls to rustfmt-guard.py: rustfmt writing a file in place is refused, stdin, a check and cargo fmt pass."""

import json
import subprocess
import sys
import unittest
from pathlib import Path

HOOK = Path(__file__).resolve().parents[1] / "rustfmt-guard.py"


def verdict(command: str) -> tuple[int, str]:
    payload = {"hook_event_name": "PreToolUse", "tool_name": "Bash", "cwd": "/w", "tool_input": {"command": command}}
    r = subprocess.run([sys.executable, HOOK], input=json.dumps(payload), capture_output=True, text=True)
    return r.returncode, r.stderr


class Refused(unittest.TestCase):
    def assertRefused(self, command: str) -> None:
        code, err = verdict(command)
        self.assertEqual(code, 2, command)
        self.assertIn("cargo fmt -p", err)

    def test_a_crate_root_formatted_in_place(self):
        self.assertRefused("cd /w && rustfmt --edition 2024 apps/x/src/main.rs")

    def test_a_file_formatted_in_place_inside_sh_c(self):
        self.assertRefused("sh -c 'cd /w/crate && ~/.cargo/bin/rustfmt src/lib.rs'")
        self.assertRefused("/bin/sh -c 'rustfmt src/a.rs'")

    def test_a_batch_of_files_however_it_is_listed(self):
        self.assertRefused("git ls-files '*.rs' | xargs rustfmt --edition 2021")
        self.assertRefused("find src -name '*.rs' -exec rustfmt --edition 2021 {} +")
        self.assertRefused('for f in src/*.rs; do rustfmt --edition 2021 "$f"; done')
        self.assertRefused("rustfmt --edition 2021 $(git ls-files '*.rs')")
        self.assertRefused("find src -name '*.rs' -execdir rustfmt --edition 2021 {} +")

    def test_a_run_on_the_line_after_an_escaped_backslash_or_a_comment(self):
        self.assertRefused("echo foo\\\\\nrustfmt src/a.rs")
        self.assertRefused("ls  # list \\\nrustfmt src/a.rs")
        self.assertRefused("ls;# note \\\nrustfmt src/a.rs")
        self.assertRefused('echo "step #1"; rustfmt --edition \\\n2021 src/a.rs')

    def test_xargs_inside_sh_c_or_behind_a_wrapper(self):
        self.assertRefused("sh -c 'git ls-files | xargs rustfmt --edition 2021'")
        self.assertRefused("git ls-files | timeout 60 xargs rustfmt")
        self.assertRefused("git ls-files | xargs -J % rustfmt %")
        self.assertRefused("git ls-files | xargs -- rustfmt")

    def test_the_second_body_of_a_find(self):
        self.assertRefused("find src -exec echo {} \\; -exec rustfmt --edition 2021 {} \\;")
        self.assertRefused("find src -name a -exec echo {} \\; -o -name '*.rs' -exec rustfmt {} \\;")
        self.assertRefused("find src -name '*.rs' -exec sh -c 'rustfmt --edition 2021 \"$0\"' {} \\;")
        self.assertRefused("find src -exec timeout 60 rustfmt {} +")

    def test_through_a_rustup_toolchain(self):
        self.assertRefused("rustup run --install nightly rustfmt --edition 2021 src/lib.rs")
        self.assertRefused("rustup run nightly -- rustfmt src/a.rs")

    def test_a_check_after_the_end_of_options_is_a_file(self):
        self.assertRefused("rustfmt --edition 2021 -- src/main.rs --check")
        self.assertRefused("rustfmt --edition 2021 src/lib.rs  # format only lib.rs, not --check")


class Passed(unittest.TestCase):
    def assertPassed(self, command: str) -> None:
        self.assertEqual(verdict(command), (0, ""), command)

    def test_one_file_through_stdin(self):
        self.assertPassed("rustfmt --edition 2021 < src/main.rs > /tmp/m.rs && mv /tmp/m.rs src/main.rs")

    def test_a_check_or_stdout_writes_nothing(self):
        self.assertPassed("rustfmt --check --edition 2021 src/main.rs")
        self.assertPassed("rustfmt --emit=stdout src/main.rs | head")
        self.assertPassed("rustup run nightly rustfmt --check src/a.rs")

    def test_one_file_through_stdin_over_two_lines_with_a_comment(self):
        self.assertPassed("rustfmt --edition 2021 \\\n  < src/a.rs > /tmp/a.rs  # format a.rs")

    def test_a_mention_of_xargs_beside_a_stdin_run(self):
        self.assertPassed("grep -rn 'xargs rustfmt' docs; rustfmt --edition 2021 < src/a.rs > /tmp/a.rs")

    def test_a_heredoc_that_mentions_xargs(self):
        self.assertPassed("cat > /tmp/n.md <<'EOF'\ngit ls-files | xargs rustfmt\nEOF")

    def test_cargo_fmt(self):
        self.assertPassed("cargo fmt -p claude-pet-agent && cargo fmt -p x -- --check")

    def test_a_mention_is_no_run(self):
        self.assertPassed("grep -n rustfmt notes.md src/main.rs; echo 'run rustfmt src/main.rs'")

    def test_a_malformed_payload_fails_open(self):
        r = subprocess.run([sys.executable, HOOK], input="not json", capture_output=True, text=True)
        self.assertEqual(r.returncode, 0)


if __name__ == "__main__":
    unittest.main()

# /// script
# requires-python = ">=3.14"
# ///
"""Feeds Bash calls to tmp-rm.py: a pick of another run's temp files by wildcard or age is refused, a named path passes."""

import json
import subprocess
import sys
import unittest
from pathlib import Path

HOOK = Path(__file__).resolve().parents[1] / "tmp-rm.py"


def verdict(command: str) -> tuple[int, str]:
    payload = {"hook_event_name": "PreToolUse", "tool_name": "Bash", "cwd": "/w", "tool_input": {"command": command}}
    r = subprocess.run([sys.executable, HOOK], input=json.dumps(payload), capture_output=True, text=True)
    return r.returncode, r.stderr


class Refused(unittest.TestCase):
    def assertRefused(self, command: str) -> None:
        code, err = verdict(command)
        self.assertEqual(code, 2, command)
        self.assertIn("mktemp", err)

    def test_the_newest_temp_folder_picked_by_age_in_a_later_call(self):
        self.assertRefused("T=$(ls -dt /private/var/folders/gw/r7480000gn/T/tmp.* | head -1); cd $T && ls")

    def test_the_newest_temp_folder_picked_by_age_for_rm(self):
        self.assertRefused('rm -rf "$(ls -td "$TMPDIR"/tmp.* | head -1)"')

    def test_an_unquoted_age_pick(self):
        self.assertRefused("cd /w && rm -rf $(ls -td /tmp/tmp.* | head -1)")

    def test_a_wildcard_on_the_line_after_an_escaped_backslash_or_a_comment(self):
        self.assertRefused("echo done\\\\\nrm -rf /tmp/tmp.*")
        self.assertRefused("# clean up \\\nrm -rf /tmp/tmp.*")
        self.assertRefused("ls;# note \\\nrm -rf /tmp/tmp.*")

    def test_a_wildcard_after_a_heredoc_on_its_opener_line(self):
        self.assertRefused("cat > n.md <<'EOF'; rm -rf /tmp/tmp.*\nx\nEOF")

    def test_a_wildcard_in_tmpdir(self):
        self.assertRefused('rm -rf "$TMPDIR"/tmp.*')

    def test_a_wildcard_in_the_macos_temp_folder_inside_sh_c(self):
        self.assertRefused("sh -c 'rm -rf /var/folders/x8/k2abc0000gn/T/tmp.*'")

    def test_an_age_pick_inside_sh_c(self):
        self.assertRefused("sh -c 'T=$(ls -dt /tmp/tmp.* | head -1); cd $T'")

    def test_mktemps_own_form_on_macos_with_no_slash_after_tmpdir(self):
        self.assertRefused('rm -rf "${TMPDIR}"tmp.*')

    def test_an_age_pick_by_a_path_to_ls(self):
        self.assertRefused("T=$(/bin/ls -dt /tmp/tmp.* | head -1)")

    def test_an_age_pick_piped_into_xargs(self):
        self.assertRefused("ls -dt /tmp/tmp.* | head -1 | xargs rm -rf")

    def test_an_age_pick_read_through_process_substitution(self):
        self.assertRefused("read T < <(ls -dt /tmp/tmp.* | head -1)")

    def test_a_wildcard_after_an_arithmetic_shift_and_before_a_case_arm(self):
        self.assertRefused("echo $((1<<4))\nrm -rf /tmp/tmp.*\ncase $x in\n  4) echo four ;;\nesac")

    def test_a_wildcard_past_a_false_opener_in_a_body_cut_short_by_a_loose_end(self):
        self.assertRefused(
            "cat > /tmp/notes.md <<'EOF'\nm=$(cat <<'X'\nEOF)\nThen python3 - <<'PY' reads it.\nEOF\n"
            "rm -rf /tmp/tmp.*\npython3 - <<'PY'\nprint(1)\nPY"
        )

    def test_a_wildcard_after_a_heredoc_whose_substitution_closes_on_its_own_line(self):
        self.assertRefused("x=$(cat <<'EOF')\nrm -rf /tmp/tmp.*\nEOF")

    def test_a_wildcard_past_a_heredoc_opened_on_a_substitution_end_line(self):
        self.assertRefused("m=$(cat <<'EOF'\nx\nEOF) && cat > n.md <<'B'\ntext <<'C'\nB\nrm -rf /tmp/tmp.*\nC")

    def test_a_find_that_runs_rm_on_every_temp_folder_by_wildcard(self):
        self.assertRefused("find \"$TMPDIR\" -mindepth 1 -maxdepth 1 -type d -name 'tmp.*' -exec rm -rf {} +")

    def test_a_find_that_deletes_every_temp_folder_by_wildcard(self):
        self.assertRefused("find /tmp -maxdepth 1 -name 'tmp.??????' -delete")

    def test_a_find_that_deletes_temp_files_by_age(self):
        self.assertRefused('find "$TMPDIR" -mmin +60 -delete')

    def test_a_find_delete_with_a_symlink_option_before_the_temp_folder(self):
        self.assertRefused("find -L /tmp -name 'tmp.*' -delete")


class Passed(unittest.TestCase):
    def assertPassed(self, command: str) -> None:
        self.assertEqual(verdict(command), (0, ""), command)

    def test_a_find_delete_on_a_prefix_of_the_sessions_own(self):
        self.assertPassed("find /tmp -maxdepth 1 -name 'peer-review.*' -exec rm -rf {} +")

    def test_an_aged_find_delete_on_a_prefix_of_the_sessions_own(self):
        self.assertPassed("find /tmp -maxdepth 1 -name 'peer-review.*' -mtime +1 -delete")

    def test_a_find_delete_inside_a_folder_of_the_sessions_own(self):
        self.assertPassed("find /tmp/alsfinal.lTaC -name '*.log' -delete")

    def test_a_find_that_only_lists_the_temp_folders(self):
        self.assertPassed("find \"$TMPDIR\" -maxdepth 1 -name 'tmp.*'")

    def test_the_path_saved_from_mktemp(self):
        self.assertPassed('d=$(mktemp -d) && touch "$d/x" && rm -rf "$d"')

    def test_a_literal_named_temp_path(self):
        self.assertPassed("rm -rf /tmp/test-peerctl-abc123")

    def test_a_wildcard_outside_the_temp_folders(self):
        self.assertPassed("rm -rf ./build/*")

    def test_a_substitution_that_names_no_temp_folder(self):
        self.assertPassed('rm -rf "$(git rev-parse --show-toplevel)/dist"')

    def test_a_wildcard_after_a_prefix_of_the_sessions_own(self):
        self.assertPassed("rm -rf /tmp/d94bin /tmp/d94-*")

    def test_a_wildcard_inside_a_folder_of_the_sessions_own(self):
        self.assertPassed("rm -f /tmp/alsfinal.lTaC/*.log")

    def test_a_newest_pick_in_a_folder_of_the_sessions_own(self):
        self.assertPassed("T=$(ls -dt /tmp/peer-review.*/run-* | head -1)")

    def test_a_path_read_back_from_where_the_session_saved_it(self):
        self.assertPassed("rm -rf $(cat /tmp/T) /tmp/T")

    def test_a_lookup_inside_a_heredoc_body(self):
        self.assertPassed("cat > notes.md <<'EOF'\nT=$(ls -dt /tmp/tmp.* | head -1)\nEOF")

    def test_a_wildcard_in_the_second_heredoc_body_of_a_line(self):
        self.assertPassed("cat > a.md <<'A'; cat > b.md <<'B'\nx\nA\nrm -rf /tmp/tmp.*\nB")

    def test_a_wildcard_in_a_body_past_a_line_that_starts_with_the_tag(self):
        self.assertPassed("cat > n.md <<'A'\nA note for later:\nrm -rf /tmp/tmp.*\nA")

    def test_a_wildcard_in_a_body_on_a_line_with_an_arithmetic_shift(self):
        self.assertPassed("echo $((1<<4)); cat > n.md <<'EOF'\nrm -rf /tmp/tmp.*\nEOF")

    def test_a_display_of_the_newest_temp_folders(self):
        self.assertPassed("ls -dt /tmp/tmp.* | head -3")

    def test_a_mention_inside_a_string(self):
        self.assertPassed('echo "never rm -rf /tmp/*"')


if __name__ == "__main__":
    unittest.main()

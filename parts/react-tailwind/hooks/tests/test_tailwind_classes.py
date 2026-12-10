"""Critical paths of tailwind-classes.py: which React writes it refuses, which it lets through, and that it fails open."""

import json, os, pathlib, subprocess, tempfile, unittest

HOOK = os.path.join(os.path.dirname(__file__), "..", "tailwind-classes.py")


def run(payload, env=None):
    raw = payload if isinstance(payload, str) else json.dumps(payload)
    return subprocess.run(
        ["python3.14", HOOK], input=raw, capture_output=True, text=True, env={**os.environ, **(env or {})}
    )


def write(path, content):
    return run(
        {"hook_event_name": "PreToolUse", "tool_name": "Write", "tool_input": {"file_path": path, "content": content}}
    )


REFUSED = {
    "a class string constant": "const HOVER_CLASSES = 'bg-red-500 h-4 flex';\n",
    "an exported constant built with cn": "export const CARD = cn(\n  'flex flex-col gap-3',\n  'rounded-xl px-5',\n);\n",
    "a map of variant to classes": "const TONES: Record<Tone, string> = {\n  ok: 'bg-green-100 text-green-800',\n  bad: 'bg-red-100 text-red-800',\n};\n",
    "a constant inside a component body": "function Row() {\n  const cell = 'px-3 py-2 text-sm';\n  return <td className={cell} />;\n}\n",
    "a conditional class constant": "const cls = open ? 'bg-white shadow-md' : 'bg-transparent';\n",
}

PASSED = {
    "classes inline with cn": "export function Row({ open }) {\n  return (\n    <div\n      className={cn(\n        'flex h-4 gap-2',\n        open && 'bg-red-500',\n      )}\n    />\n  );\n}\n",
    "a column definition handing classes to a table": "const COLUMNS = [\n  { label: 'Name', className: 'text-berlin font-semibold' },\n  {\n    label: 'Date',\n    headerClassName:\n      'pb-4 border-b border-border',\n  },\n];\n",
    "a cva variant recipe": "const buttonVariants = cva('inline-flex items-center gap-2', {\n  variants: { size: { sm: 'h-8 px-3' } },\n});\n",
    "a tailwind-variants recipe": "export const badge = tv({\n  base: 'inline-flex rounded-md px-2',\n});\n",
    "a component written as an arrow function": 'export const Card = ({ children }) => (\n  <div className="flex flex-col gap-3">{children}</div>\n);\n',
    "a text constant": "const LABEL = 'Enter your name';\nconst HINT = 'border is hidden';\n",
}


class TailwindClasses(unittest.TestCase):
    def test_refuses_a_constant_holding_classes(self):
        for name, src in REFUSED.items():
            with self.subTest(name):
                r = write("/w/src/App.tsx", src)
                self.assertEqual(r.returncode, 2, r.stderr)
                self.assertIn("cn(", r.stderr)

    def test_lets_inline_classes_and_other_code_through(self):
        for name, src in PASSED.items():
            with self.subTest(name):
                r = write("/w/src/App.tsx", src)
                self.assertEqual(r.returncode, 0, r.stderr)

    def test_a_ts_file_is_gated_only_in_a_tailwind_project(self):
        src = REFUSED["a class string constant"]
        with tempfile.TemporaryDirectory() as d:
            (pathlib.Path(d) / ".git").mkdir()
            (pathlib.Path(d) / "package.json").write_text('{"devDependencies": {"tailwindcss": "^4.1.0"}}')
            (pathlib.Path(d) / "src").mkdir()
            env = {"CLAUDE_PROJECT_DIR": d + "/p"}
            payload = {"tool_name": "Write", "tool_input": {"file_path": f"{d}/src/actionTones.ts", "content": src}}
            self.assertEqual(run(payload, env).returncode, 2)
            (pathlib.Path(d) / "package.json").write_text('{"dependencies": {"vscode-textmate": "^9.0.0"}}')
            self.assertEqual(run(payload, env).returncode, 0)

    def test_an_edit_beside_an_old_constant_passes_and_a_new_one_is_refused(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "App.tsx")
            old = "const OLD = 'flex gap-2 px-3';\nconst label = 'x';\n"
            pathlib.Path(path).write_text(old)
            edit = {"old_string": "const label = 'x';", "new_string": "const label = 'y';"}
            ok = run({"tool_name": "Edit", "tool_input": {"file_path": path, **edit}}, {"CLAUDE_PROJECT_DIR": d + "/p"})
            self.assertEqual(ok.returncode, 0, ok.stderr)
            edit["new_string"] = "const label = 'y';\nconst NEW = 'flex gap-4 px-2';"
            bad = run(
                {"tool_name": "Edit", "tool_input": {"file_path": path, **edit}}, {"CLAUDE_PROJECT_DIR": d + "/p"}
            )
            self.assertEqual(bad.returncode, 2)
            self.assertIn("NEW", bad.stderr)
            self.assertNotIn("OLD", bad.stderr)

    def test_a_shell_write_of_a_class_constant_is_blocked(self):
        with tempfile.TemporaryDirectory() as d:
            pathlib.Path(d, "App.tsx").write_text(REFUSED["a class string constant"])
            payload = {
                "hook_event_name": "PostToolUse",
                "tool_name": "Bash",
                "cwd": d,
                "tool_input": {"command": "cat > App.tsx"},
            }
            r = run(payload, {"CLAUDE_PROJECT_DIR": d})
            self.assertEqual(json.loads(r.stdout)["decision"], "block")

    def test_the_first_react_read_of_a_session_states_the_rule_once(self):
        sid = f"tw-test-{os.getpid()}"
        read = lambda path: run({"session_id": sid, "tool_name": "Read", "tool_input": {"file_path": path}}).stdout  # noqa: E731
        try:
            self.assertEqual(read("/w/src/server.ts"), "")
            self.assertIn("never put Tailwind classes in a constant", read("/w/src/App.tsx"))
            self.assertEqual(read("/w/src/Other.jsx"), "")
        finally:
            pathlib.Path(tempfile.gettempdir(), "claude-tailwind-" + sid.replace("-", "")).unlink(missing_ok=True)

    def test_a_malformed_payload_fails_open(self):
        self.assertEqual(run("not json").returncode, 0)


if __name__ == "__main__":
    unittest.main()

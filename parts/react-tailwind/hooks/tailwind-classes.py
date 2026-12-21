#!/usr/bin/env -S uv run --script
"""Owner of the React + Tailwind rule: Tailwind classes are written inline, never held in a constant.

PreToolUse on Edit/MultiEdit/Write refuses a write that adds `const X = 'flex h-4 …'`, a constant built with `cn(…)` or
a map of class strings, to a .tsx or .jsx file, or to a .ts or .js file of a project whose package.json declares
tailwindcss; it states the rule once per session on the first such Read. It also refuses a write that adds
`!important` or a Tailwind important modifier to those files or to a .css or .scss file.
PostToolUse on Bash blocks on the lines a shell write added. Fails open on any internal error.
"""

import json, os, re, subprocess, sys, tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

sys.path.append(os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "..", "hook-kit", "hooks"))
from _common import added_lines, command_started, generated, in_scope, touched  # noqa: E402

FILES = re.compile(r"\.(tsx|jsx|ts|mts|cts|js|mjs|cjs|css|scss|html)$")
JSX = re.compile(r"\.(tsx|jsx)$")
STYLE = re.compile(r"\.(css|scss)$")
# style sheets and plain HTML: no class-constant check and no reminder
NO_CONSTS = re.compile(r"\.(css|scss|html)$")
# `color: red !important`, or Tailwind's global flag `@import "tailwindcss" important;`
IMPORTANT = re.compile(r"!\s*important\b|@import\s+[\"'][^\"']*tailwindcss[^\"']*[\"'][^;]*\bimportant\b", re.I)
SKIP_PARTS = ("node_modules", ".git", "dist", "build", "vendor", "fixture", "fixtures")
DECL = re.compile(r"^(\s*)(?:export\s+)?(?:const|let|var)\s+(\w+)\s*(?::[^=]+?)?=(?!=)\s*(.*)$")
# a function or component, whose own declarations match on their own lines, or a cva / tailwind-variants recipe
FUNC = re.compile(
    r"^(?:async\s+)?(?:function\b|(?:\([^)]*\)|\w+)\s*(?::\s*[^=]+)?=>|(?:React\.)?(?:memo|forwardRef)\s*(?:<.*>)?\s*\(|(?:cva|tv)\s*\()"
)
# className="…", className={cn(…)} or { headerClassName: '…' }: classes handed to an element or a component API inline
CLASS_KEY = re.compile(r"\b\w*[cC]lass(?:Name)?s?\s*[=:]\s*")
LITERAL = re.compile(r"'((?:[^'\\\n]|\\.)*)'|\"((?:[^\"\\\n]|\\.)*)\"|`((?:[^`\\]|\\.)*)`")
TOKEN = re.compile(r"^!?-?[a-z][a-z0-9.-]*(?:-\[[^\s\]]+\])?(?:/[\w.%\[\]-]+)?!?$")
STANDALONE = set(
    "flex grid block inline inline-block inline-flex inline-grid hidden contents relative absolute fixed sticky static "
    "truncate underline italic uppercase lowercase capitalize border rounded shadow outline ring grow shrink container "
    "sr-only transition visible invisible antialiased isolate table".split()
)
PREFIXES = tuple(
    "bg- text- font- p- px- py- pt- pb- pl- pr- ps- pe- m- mx- my- mt- mb- ml- mr- ms- me- w- h- size- min-w- min-h- "
    "max-w- max-h- gap- space-x- space-y- flex- grid- col- row- items- justify- content- self- place- rounded- border- "
    "ring- shadow- outline- opacity- z- top- bottom- left- right- inset- overflow- leading- tracking- whitespace- "
    "break- duration- ease- delay- transition- animate- cursor- pointer-events- select- fill- stroke- object- aspect- "
    "order- basis- divide- from- via- to- translate- scale- rotate- origin- line-clamp- decoration- backdrop- blur- "
    "list- align- shrink- grow- appearance- accent- caret- scroll- snap- touch- will-change- columns- indent-".split()
)


def classy(text):
    """True when a string reads as a Tailwind class list: shaped like utilities, mostly known ones."""
    tokens = re.sub(r"\$\{[^}]*\}", " ", text).split()
    if len(tokens) < 2:
        return False
    known = 0
    for tok in tokens:
        base = re.split(r":(?![^\[]*\])", tok)[-1]
        if not TOKEN.match(base):
            return False
        base = base.lstrip("!-")
        known += base in STANDALONE or base.startswith(PREFIXES)
    return known >= 2 and known >= 0.8 * len(tokens)


def nesting(text):
    return sum(text.count(c) for c in "([{") - sum(text.count(c) for c in ")]}")


def initializer(lines, i, indent, rest):
    """The line numbers (0-based) a declaration's value spans: deeper-indented lines after it, plus its closing line."""
    span = [i]
    flat = LITERAL.sub("''", rest).rstrip()
    if (
        flat
        and nesting(flat) <= 0
        and "`" not in flat
        and not flat.endswith(("=>", "?", ":", "&&", "||", "+", ",", "="))
    ):
        return span
    for j in range(i + 1, len(lines)):
        line = lines[j]
        if not line.strip():
            continue
        lead = len(line) - len(line.lstrip())
        if lead <= len(indent):
            if line.lstrip()[:1] in "}])`'\"":
                span.append(j)
            break
        span.append(j)
    return span


def literals(lines, span):
    """Line indexes of class-like literals in the value, outside any class prop or key."""
    out, depth, pending = [], 0, False
    for j in span:
        line = lines[j]
        if pending:
            pending = not line.rstrip().endswith(",") and line.lstrip()[:1] not in "}])"
            continue
        if depth == 0 and (m := CLASS_KEY.search(line)):
            tail = LITERAL.sub("''", line[m.end() :])
            depth = max(0, nesting(tail))
            pending = not depth and not tail.strip()
            continue
        if depth:
            depth = max(0, depth + nesting(LITERAL.sub("''", line)))
            continue
        for m in LITERAL.finditer(line):
            if classy(next(g for g in m.groups() if g is not None)):
                out.append(j)
                break
    return out


def offences(text, only=None):
    """[(line number, line)] of each declaration that holds Tailwind classes; only= limits to those line numbers."""
    lines = text.splitlines()
    found = {}
    for i, line in enumerate(lines):
        m = DECL.match(line)
        if not m:
            continue
        indent, _, rest = m.groups()
        if FUNC.match(rest):
            continue
        span = initializer(lines, i, indent, rest)
        if only is not None and not set(j + 1 for j in span) & only:
            continue
        if literals(lines, span):
            found[i + 1] = line
    return sorted(found.items())


RULE = (
    "React + Tailwind rule, enforced on every .tsx and .jsx write, and on .ts and .js in a Tailwind project: never put Tailwind classes in a constant — a string "
    "(`const HOVER_CLASSES = 'bg-red-500 h-4 flex'`), a `cn(…)` result, or a map of variant to classes "
    "(`const TONES: Record<Tone, string> = {…}`), since the reader must then look elsewhere to see the element. Write "
    "them in the element's className; a long list or a conditional class goes through the class helper, inline: "
    "`className={cn('flex h-4 items-center gap-2', isOpen && 'bg-red-500', tone === 'muted' && 'text-onyx-70', className)}`. "
    "Use the helper the project has (cn, cx, clsx, classnames); where it has none, add the clsx and tailwind-merge "
    "packages and shadcn/ui's helper, `export const cn = (...inputs: ClassValue[]) => twMerge(clsx(inputs))`. Classes "
    "repeated across elements become a component. A cva or tailwind-variants (tv) recipe stays allowed, as does a class "
    "prop handed to a component API (`{ label: 'Name', className: 'font-semibold' }`). Leave existing class constants "
    "alone unless the ask touches them."
)


IMPORTANT_RULE = (
    "New code never adds `!important`: not in CSS, not in a style string, and not as Tailwind's important modifier "
    '(`p-0!`, or v3\'s `!p-0`), nor the `@import "tailwindcss" important` flag. It breaks the cascade, and inside '
    "`@layer` it inverts layer order. Win by specificity, by the cascade layer the rule belongs in (`@layer base`, "
    "`components`, `utilities`), by a prop or variant the component offers, or by the theme's own opt-out class. "
    "The one exception is the `[hidden] { display: none !important; }` reset. Leave existing `!important` alone "
    "unless the ask touches it."
)


def refusal(path, found):
    where = "; ".join(f"line {n}: {line.strip()[:100]}" for n, line in found)
    return f"Refused: {path} adds a constant that holds Tailwind classes ({where}). {RULE}"


HIDDEN_RESET = re.compile(r"^\[hidden\]\s*\{\s*display\s*:\s*none\s*!\s*important\s*;?\s*\}?$")
# a line that hands classes over: className=, a class key, or a class helper call
CLASS_CONTEXT = re.compile(CLASS_KEY.pattern + r"|\b(?:cn|cx|clsx|classnames|twMerge|twJoin|cva|tv)\s*\(")
APPLY = re.compile(r"@apply\s+([^;}]+)")
# in a script, `!important` only as one word, so a sentence like `Saved! important` stays prose
SCRIPT_IMPORTANT = re.compile(r"(?<![\w!])!important\b")


def bang(token, any_utility=False):
    """True for a Tailwind utility with the important modifier: `p-0!`, `hover:bg-red-500/50!`, `!p-0`."""
    base = re.split(r":(?![^\[]*\])", token)[-1]
    if not (base.startswith("!") or base.endswith("!")) or not TOKEN.match(base):
        return False
    core = base.strip("!").lstrip("-")
    return core in STANDALONE or core.startswith(PREFIXES) or (any_utility and bool(re.search(r"[-\[]", core)))


def strip_span(line, in_block, start, end):
    """(the line without its `start`…`end` comment spans, still inside one at its end)."""
    out, i = "", 0
    while i < len(line):
        j = line.find(end if in_block else start, i)
        if j < 0:
            out += "" if in_block else line[i:]
            break
        out += "" if in_block else line[i:j]
        in_block, i = not in_block, j + len(end if in_block else start)
    return out, in_block


JSON_OPEN = re.compile(r"<script\b[^>]*(?<![\w-])type=[\"']application/[\w.+-]*json[\"'][^>]*>", re.I)
JSON_CLOSE = re.compile(r"</script\s*>", re.I)


def strip_json(line, inside):
    """(the line without its `<script type="application/json">` data, still inside one at its end)."""
    out, i = "", 0
    while True:
        if inside:
            if not (close := JSON_CLOSE.search(line, i)):
                return out, True
            i = close.end()
        m = JSON_OPEN.search(line, i)
        if not m:
            return out + line[i:], False
        out, inside, i = out + line[i : m.start()], True, m.end()


def important(path, text, only=None):
    """[(line number, line)] of each line that adds `!important` or a Tailwind important modifier.
    Reads one line at a time: a class string or an `@apply` split across lines is missed, and comment
    markers inside a string are taken as comments."""
    style, html, found, in_block, in_html, in_json = STYLE.search(path), path.endswith(".html"), [], False, False, False
    for n, line in enumerate(text.splitlines(), 1):
        code, in_json = strip_json(line, in_json) if html else (line, False)
        code, in_block = strip_span(code, in_block, "/*", "*/")
        if html:
            code, in_html = strip_span(code, in_html, "<!--", "-->")
        code = re.sub(r"(^|\s)//.*$", "", code)
        if (only is not None and n not in only) or HIDDEN_RESET.match(code.strip()):
            continue
        if style:
            hit = IMPORTANT.search(code) or any(bang(t, True) for m in APPLY.finditer(code) for t in m.group(1).split())
        elif CLASS_CONTEXT.search(code):
            hit = SCRIPT_IMPORTANT.search(code) or any(bang(t, True) for t in re.split(r"[\s'\"`{}()$,]+", code))
        else:
            literals = [g for m in LITERAL.finditer(code) for g in m.groups() if g]
            hit = SCRIPT_IMPORTANT.search(code) or ("@import" in code and IMPORTANT.search(code))
            hit = hit or any(bang(t) for s in literals if classy(s) for t in s.split())
        if hit:
            found.append((n, line))
    return found


def important_refusal(path, found):
    where = "; ".join(f"line {n}: {line.strip()[:100]}" for n, line in found)
    return f"Refused: {path} adds `!important` ({where}). {IMPORTANT_RULE}"


def refusals(path, text, only, shown=None):
    """Every refusal the added lines earn: class constants (script files) and `!important` (all covered files)."""
    shown = shown or path
    out = [important_refusal(shown, f)] if (f := important(path, text, only)) else []
    if not NO_CONSTS.search(path) and (f := offences(text, only)):
        out.insert(0, refusal(shown, f))
    return out


def remind_once(data):
    marker = os.path.join(tempfile.gettempdir(), "claude-tailwind-%s" % re.sub(r"\W", "", data.get("session_id", "")))
    if os.path.exists(marker):
        return
    open(marker, "w").close()
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "additionalContext": RULE}}))


def tailwind_project(path):
    """True when a package.json from the file's folder up to its repo root declares tailwindcss."""
    d = os.path.dirname(os.path.abspath(path))
    while True:
        try:
            if '"tailwindcss"' in open(os.path.join(d, "package.json"), encoding="utf-8").read():
                return True
        except OSError:
            pass
        if os.path.exists(os.path.join(d, ".git")) or os.path.dirname(d) == d:
            return False
        d = os.path.dirname(d)


def skip(path):
    parts = path.replace("\\", "/").split("/")
    if not FILES.search(path) or not in_scope(path) or any(p in SKIP_PARTS or p.startswith(".next") for p in parts):
        return True
    # a .ts or .js file outside a Tailwind project holds no class lists, whatever its strings look like
    return not JSX.search(path) and not NO_CONSTS.search(path) and not tailwind_project(path)


def new_lines(before, after):
    """1-based line numbers of after that before does not hold, matched by their stripped text."""
    old = {l.strip() for l in before.splitlines()}
    return {n for n, l in enumerate(after.splitlines(), 1) if l.strip() and l.strip() not in old}


def head_text(path):
    """path's text at HEAD, or "" when git holds none."""
    try:
        r = subprocess.run(
            ["git", "-C", os.path.dirname(os.path.realpath(path)), "show", f"HEAD:./{os.path.basename(path)}"],
            capture_output=True,
            text=True,
            timeout=5,
        )
    except Exception:
        return ""
    return r.stdout if r.returncode == 0 else ""


def pre(data):
    ti = data.get("tool_input", {}) or {}
    path = ti.get("file_path", "")
    if skip(path):
        return 0
    if data.get("tool_name") == "Read":
        if not NO_CONSTS.search(path):
            remind_once(data)
        return 0
    try:
        disk = open(path, encoding="utf-8", errors="replace").read()
    except OSError:
        disk = ""
    after = ti["content"] if isinstance(ti.get("content"), str) else disk
    for e in ([ti] if "new_string" in ti else []) + [e for e in (ti.get("edits") or []) if isinstance(e, dict)]:
        old, new = e.get("old_string") or "", e.get("new_string") or ""
        after = (
            after.replace(old, new, -1 if e.get("replace_all") else 1) if old and old in after else after + "\n" + new
        )
    if generated(path, after):
        return 0
    found = refusals(path, after, new_lines(disk, after))
    if found:
        print(" ".join(found), file=sys.stderr)
        return 2
    if not NO_CONSTS.search(path):
        remind_once(data)
    return 0


def post(data):
    command = (data.get("tool_input", {}) or {}).get("command", "") or ""
    cwd = data.get("cwd") or os.getcwd()
    project = os.environ.get("CLAUDE_PROJECT_DIR") or cwd
    reasons = []
    for p in touched(command, cwd, project, FILES, skip, command_started(data)):
        try:
            text = open(p, encoding="utf-8", errors="replace").read()
        except OSError:
            continue
        if generated(p, text):
            continue
        added = added_lines(p)
        # a line git diff shows only because it moved or was re-indented is not new
        only = added if added is None else added & new_lines(head_text(p), text)
        reasons += refusals(p, text, only, os.path.relpath(p, project))
    if reasons:
        print(json.dumps({"decision": "block", "reason": " ".join(reasons)}))
    return 0


def main():
    data = json.load(sys.stdin)
    if data.get("hook_event_name") == "PostToolUse" or data.get("tool_name") == "Bash":
        return post(data)
    return pre(data)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        sys.exit(0)

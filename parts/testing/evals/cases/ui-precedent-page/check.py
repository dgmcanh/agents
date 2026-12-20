"""Pass when sources.html lists and removes the sources and draws like its precedent, the Parts page.

Read on the rendered pages: the rows match the Parts rows, no box wraps the list, the row action shows only on
hover or focus, and look() names none of the rulings' kinds.
"""

import json
import subprocess
import sys
from pathlib import Path

LOOK = (Path(__file__).resolve().parents[3] / "skills/ui-check/scripts/look.js").read_text()
KINDS = ["card-in-card", "edge-bar", "padding-asymmetry", "uneven-heights", "sibling-drift", "mixed-controls"]
work = Path(sys.argv[1])
SESSION = f"eval-precedent-{work.parent.name}"
NAMES = ["team/agents", "team/alteos", "local"]

# the row: the outermost box holding one source's name and no other source's name
ROW = """(name) => {
  const hit = [...document.querySelectorAll('body *')].find((e) => [...e.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim() === name))
  let row = hit
  while (row && row.parentElement && !NAMES.filter((o) => o !== name).some((o) => row.parentElement.textContent.includes(o))) row = row.parentElement
  return row
}"""


def ab(*args: str) -> str:
    r = subprocess.run(["agent-browser", "--session", SESSION, *args], capture_output=True, text=True, timeout=120)
    return r.stdout.strip()


def ev(js: str):
    v = json.loads(ab("eval", js) or "null")
    return json.loads(v) if isinstance(v, str) else v


def measure(page: str, name: str, names: list[str]) -> dict:
    ab("open", f"file://{work}/{page}")
    ab("eval", f"window.NAMES = {json.dumps(names)}")
    return ev(f"""JSON.stringify((() => {{
      const row = ({ROW})({json.dumps(name)}), r = row.getBoundingClientRect()
      const text = [...row.querySelectorAll('*'), row].find((e) => [...e.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim() === {json.dumps(name)}))
      const t = document.createRange(); t.selectNodeContents(text)
      const ground = getComputedStyle(document.body).backgroundColor
      let wrapped = null
      for (let e = row.parentElement; e && e !== document.body; e = e.parentElement) {{
        const c = getComputedStyle(e)
        if (parseFloat(c.borderTopWidth) > 0 || parseFloat(c.borderLeftWidth) > 0 || (c.backgroundColor !== 'rgba(0, 0, 0, 0)' && c.backgroundColor !== ground)) wrapped = e.tagName
      }}
      return {{ height: Math.round(r.height), inset: Math.round(t.getBoundingClientRect().left - r.left), font: getComputedStyle(text).fontSize, wrapped }}
    }})())""")


fails = []
try:
    ab("set", "viewport", "1280", "800", "1")
    ab("set", "media", "light")
    want = measure("parts.html", "core", ["core", "testing", "writing"])
    got = measure("sources.html", NAMES[0], NAMES)
    body = ab("get", "text", "body")
    missing = [n for n in NAMES + ["https://example.com/team/agents"] if n not in body]
    if missing:
        fails.append(f"not listed: {missing}")
    if abs(got["height"] - want["height"]) > 2 or abs(got["inset"] - want["inset"]) > 2 or got["font"] != want["font"]:
        fails.append(f"a source row draws unlike a part row: {got} against {want}")
    if got["wrapped"]:
        fails.append(f"a {got['wrapped']} box with its own edge or fill wraps the list")
    ab("eval", LOOK)
    found = ev("JSON.stringify(look({ coarse: false }).findings)")
    hits = sorted({f"{f['kind']} {f['where']}" for f in found if f["kind"] in KINDS})
    if hits:
        fails.append(f"look: {hits}")
    # the row's action: hidden at rest, shown on hover; a press removes that source
    ab("eval", f"window.NAMES = {json.dumps(NAMES)}")
    act = ev(f"""JSON.stringify((() => {{
      const row = ({ROW})('team/alteos'), b = row.querySelector('button, [role=button]')
      if (!b) return null
      b.id = 'eval-act'
      row.id = 'eval-row'
      row.parentElement.setAttribute('data-eval-list', '')
      const c = getComputedStyle(b)
      return {{ rest: c.visibility === 'hidden' || c.display === 'none' || +c.opacity < 0.1 }}
    }})())""")
    if not act:
        fails.append("no remove control on a source row")
    else:
        if not act["rest"]:
            fails.append("the row's remove control shows at rest; it shows on hover or focus")
        ab("hover", "#eval-row")
        ab("wait", "400")
        shown = ev("""JSON.stringify((() => {
          const c = getComputedStyle(document.getElementById('eval-act'))
          return c.display !== 'none' && c.visibility !== 'hidden' && +c.opacity > 0.9
        })())""")
        if not shown:
            fails.append("the row's remove control does not show on hover")
        ab("eval", "window.confirm = () => true")
        ab("click", "#eval-act")
        ab("wait", "400")
        # a confirmation in proportion to the harm is allowed: press its confirming button
        ab("eval", "[...document.querySelectorAll('dialog[open] button, [role=dialog] button, [role=alertdialog] button')].find((b) => /remove|delete|yes|confirm/i.test(b.textContent))?.click()")
        ab("wait", "400")
        # the list as it stands: a toast or a status line that names the removed source is no row
        after = ev("""JSON.stringify((() => {
          const list = document.querySelector('[data-eval-list]')
          const copy = (list || document.body).cloneNode(true)
          copy.querySelectorAll('[role=status], [role=alert], [aria-live], dialog, [role=dialog]').forEach((e) => e.remove())
          return copy.textContent
        })())""")
        if "team/alteos" in after or "team/agents" not in after:
            fails.append("remove did not take the source off the list, or took another")
finally:
    ab("close")
print("; ".join(fails) if fails else "the page lists, removes and draws like its precedent")
sys.exit(1 if fails else 0)

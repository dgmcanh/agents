#!/bin/sh
# Drives look.js over the fixtures headless: every check bites on dirty.html and none fires on clean.html.
D=$(cd "$(dirname "$0")" && pwd)
S=$(agent-browser session id --scope worktree --prefix "lookcheck-$$")
T=$(mktemp -d)
A() { agent-browser --session "$S" "$@"; }
fail=0
ok() { echo "ok   $1"; }
bad() { echo "FAIL $1"; fail=1; }
decode() { uv run python -c 'import json,sys; v=json.load(sys.stdin); v=json.loads(v) if isinstance(v,str) else v; print(json.dumps(v))'; }
A open "file://$D/fixtures/dirty.html" >/dev/null
A set viewport 800 600 1 >/dev/null
A eval "$(cat "$D/look.js")" >/dev/null
A eval "JSON.stringify(look({ coarse: true }))" | decode > $T/dirty.json
has() { uv run python -c 'import json,sys; d=json.load(open(sys.argv[3])); k,w=sys.argv[1],sys.argv[2]; sys.exit(0 if any(f["kind"]==k and f["where"]==w for f in d["findings"]) else 1)' "$1" "$2" "$T/dirty.json"; }
for pair in "page-overflow:html" "clipped:#clip" "uneven-gaps:#gaps" "uneven-sizes:#sizes" "misaligned-edges:#edges" "misaligned-edges:#edges-img" "misaligned-edges:#stripe" "off-centre:#centre" "radius-nesting:#nest > div:nth-child(1)" "tap-target:#small" "wrapped:#wrap" "lowercase-label:#lower" "all-caps:#caps" "covered-tabbable:#under" "boundary-contrast:#faint" "tap-target:#crowd > button:nth-child(1)" "tap-target:#deco" "tap-target:#tip" "tap-target:#srlab" "tap-target:#clipfx" "tap-target:#xf" "off-centre:#framed" "off-centre:#fill > span:nth-child(1)"; do
  k=${pair%%:*}; w=${pair#*:}
  if has "$k" "$w"; then ok "dirty: $k at $w"; else bad "dirty: $k at $w"; fi
done
sev() { uv run python -c 'import json,sys; d=json.load(open(sys.argv[3])); k,w,s=sys.argv[1],sys.argv[2],sys.argv[4]; sys.exit(0 if any(f["kind"]==k and f["where"]==w and f["severity"]==s for f in d["findings"]) else 1)' "$1" "$2" "$T/dirty.json" "$3"; }
if sev tap-target "#tabdiv" bad && ! has tap-target "#scrollbox" && has tap-target "#hang"; then ok "dirty: a small focusable box is a spaced target, one whose child hangs out too, a scroll box that takes focus for its keys is none and crowds nothing"; else bad "dirty: scroll box target"; fi
if sev tap-target "#small" bad && sev tap-target "#crowd > button:nth-child(1)" broken; then ok "dirty: a spaced small target is bad, a crowded one broken"; else bad "dirty: target tiers"; fi
A eval "look.capture('off'); for (const id of ['flip', 'ok', 'menu', 'round', 'shove', 'endb', 'txtx', 'contz', 'instep', 'glow', 'deco']) document.getElementById(id).classList.add('on'); look.capture('on'); JSON.stringify(look.diff('off', 'on'))" | decode > $T/diff.json
if uv run python -c 'import json,sys; d=json.load(open(sys.argv[1])); sys.exit(0 if any(f["where"]=="#flip" and "background-color" in f["missing"] and "translate" in f["missing"] for f in d) and not any(f["where"]=="#ok" for f in d) else 1)' "$T/diff.json"; then ok "dirty: no-transition at #flip, none at #ok"; else bad "dirty: no-transition diff"; cat "$T/diff.json"; fi
if uv run python -c 'import json,sys; d=json.load(open(sys.argv[1])); w=[f["where"] for f in d]; sys.exit(0 if "#glow > b:nth-child(2)" in w and "#glow > span:nth-child(1)" not in w and "#glow" not in w else 1)' "$T/diff.json"; then ok "dirty: a colour inherited from a parent under transition is left alone, a child's own colour at #glow > b"; else bad "dirty: inherited colour"; cat "$T/diff.json"; fi
if uv run python -c 'import json,sys; d=json.load(open(sys.argv[1])); sys.exit(0 if any(f["where"]=="#menu" and "display" in f["discrete"] for f in d) and any(f["where"]=="#round" and "border-top-left-radius" in f["missing"] for f in d) else 1)' "$T/diff.json"; then ok "dirty: display without allow-discrete at #menu, a radius under transition: border at #round"; else bad "dirty: discrete and shorthand diff"; cat "$T/diff.json"; fi
if uv run python -c 'import json,sys; d=json.load(open(sys.argv[1])); sys.exit(0 if any(f["where"]=="#shove" and "margin-left" in f["missing"] for f in d) else 1)' "$T/diff.json"; then ok "dirty: a margin that moves its box with no transition at #shove"; else bad "dirty: margin diff"; cat "$T/diff.json"; fi
if uv run python -c 'import json,sys; d=json.load(open(sys.argv[1])); sys.exit(0 if any(f["where"]=="#endb" and "margin-left" in f["missing"] for f in d) else 1)' "$T/diff.json"; then ok "dirty: a margin that moves a sibling, its own box still, at #endb"; else bad "dirty: a margin that moves a sibling"; fi
if uv run python -c 'import json,sys; d=json.load(open(sys.argv[1])); w=lambda s: any(f["where"]==s and "margin-left" in f["missing"] for f in d); sys.exit(0 if w("#txtx") and w("#contz") else 1)' "$T/diff.json"; then ok "dirty: a margin that moves a text sibling at #txtx, and one inside a display: contents box at #contz"; else bad "dirty: a margin beside text or inside display: contents"; fi
if uv run python -c 'import json,sys; d=json.load(open(sys.argv[1])); sys.exit(0 if any(f["where"]=="#instep" and "left" in f["missing"] for f in d) else 1)' "$T/diff.json"; then ok "dirty: an inset that moves its box with no transition at #instep"; else bad "dirty: inset diff"; fi
if uv run python -c 'import json,sys; d=json.load(open(sys.argv[1])); sys.exit(0 if any(f["where"]=="#deco" and "text-decoration-color" in f["missing"] for f in d) else 1)' "$T/diff.json"; then ok "dirty: an underline colour that changes with no transition at #deco"; else bad "dirty: text-decoration-color diff"; cat "$T/diff.json"; fi
A eval "document.getElementById('glow').classList.remove('on'); look.capture('in-off', '#glow > span'); document.getElementById('glow').classList.add('on'); look.capture('in-on', '#glow > span'); JSON.stringify(look.diff('in-off', 'in-on'))" | decode > $T/diff-root.json
if uv run python -c 'import json,sys; d=json.load(open(sys.argv[1])); sys.exit(0 if not any(f["kind"]=="no-transition" for f in d) else 1)' "$T/diff-root.json"; then ok "dirty: a capture rooted at a child leaves its colour to the parent outside the root"; else bad "dirty: inherited colour at the capture root"; cat "$T/diff-root.json"; fi
A open "file://$D/fixtures/clean.html" >/dev/null
A eval "$(cat "$D/look.js")" >/dev/null
A eval "JSON.stringify(look({ coarse: true }))" | decode > $T/clean.json
n=$(uv run python -c 'import json,sys; print(json.load(open(sys.argv[1]))["count"])' "$T/clean.json")
if [ "$n" = "0" ]; then ok "clean: no finding"; else bad "clean: $n findings"; uv run python -c 'import json,sys; [print("  ", f["kind"], f["where"], f["say"]) for f in json.load(open(sys.argv[1]))["findings"]]' "$T/clean.json"; fi
A eval "look.capture('off'); for (const id of ['flip', 'ghost', 'panel', 'ring', 'grow', 'cbox', 'ibox', 'udeco', 'nodeco', 'pdeco']) document.getElementById(id).classList.add('on'); document.getElementById('mount').append(Object.assign(document.createElement('div'), { textContent: 'row c' })); document.getElementById('dim').classList.add('on'); document.getElementById('dim').append(Object.assign(document.createElement('div'), { textContent: 'dim row 2' })); look.capture('on'); JSON.stringify(look.diff('off', 'on'))" | decode > $T/diff-clean.json
if [ "$(uv run python -c 'import json,sys; print(len([f for f in json.load(open(sys.argv[1])) if f["severity"] != "note"]))' "$T/diff-clean.json")" = "0" ] && [ "$(uv run python -c 'import json,sys; print(len([f for f in json.load(open(sys.argv[1])) if f["kind"] == "entering"]))' "$T/diff-clean.json")" = "2" ]; then ok "clean: transitioned changes, a zero-width border colour, a shown panel's size, a focus ring, a growing panel's ancestors, a mounted row, a fading panel that grows around a new row and an auto margin and an auto inset in a box that grows pass diff"; else bad "clean: diff"; cat "$T/diff-clean.json"; fi
A eval "look.capture('light')" >/dev/null; A set media dark >/dev/null; A eval "look.capture('dark'); JSON.stringify(look.diff('light', 'dark'))" | decode > $T/diff-scheme.json
if uv run python -c 'import json,sys; d=json.load(open(sys.argv[1])); sys.exit(0 if not any(f["kind"]=="no-transition" for f in d) else 1)' "$T/diff-scheme.json"; then ok "clean: a scheme switch reports no missing transition"; else bad "clean: scheme diff"; cat "$T/diff-scheme.json"; fi
A set media light >/dev/null
A open "file://$D/fixtures/offscreen.html" >/dev/null; A eval "$(cat "$D/look.js")" >/dev/null
A eval "JSON.stringify(look({ coarse: false }))" | decode > $T/offscreen.json
if uv run python -c 'import json,sys; d=json.load(open(sys.argv[1])); sys.exit(0 if [f["kind"] for f in d["findings"]] == ["offscreen"] and d["findings"][0]["where"] == "#past" else 1)' "$T/offscreen.json"; then ok "offscreen: a fixed box past the window edge, and nothing else"; else bad "offscreen"; cat "$T/offscreen.json"; fi
A open "file://$D/fixtures/compose.html" >/dev/null; A eval "$(cat "$D/look.js")" >/dev/null
A eval "JSON.stringify(look({ coarse: false }))" | decode > $T/compose.json
got=$(uv run python -c 'import json,sys; print(" ".join(sorted(f["kind"]+":"+f["where"].replace(" ","") for f in json.load(open(sys.argv[1]))["findings"] if f["kind"] in ("mixed-controls","notch","cramped","joined-end","joined-strength") or "#c-" in f["where"])))' "$T/compose.json")
want="cramped:#d-cramped cramped:#d-tab joined-end:#d-osplit>button:nth-child(2) joined-end:#d-split>button:nth-child(2) joined-strength:#d-dim>button:nth-child(2) mixed-controls:#d-edge mixed-controls:#d-fill mixed-controls:#d-height mixed-controls:#d-plain notch:#d-notch-row>div:nth-child(2) notch:#d-notch>div:nth-child(2)>div:nth-child(1) notch:#d-ocard>div:nth-child(2)"
if [ "$got" = "$want" ]; then ok "compose: a bar whose value controls differ in edge, fill or height, a control or a tab crammed into its bar, a joined group that stops square or is dimmed in part, filled or outlined, and rounded boxes that touch, filled or bordered, are findings; the clean rows give none"; else bad "compose: got [$got]"; fi
A open "file://$D/fixtures/border.html" >/dev/null; A eval "$(cat "$D/look.js")" >/dev/null
A eval "look.capture('light')" >/dev/null; A set media dark >/dev/null; A eval "look.capture('dark'); JSON.stringify(look.diff('light', 'dark'))" | decode > $T/border.json
if uv run python -c 'import json,sys; d=json.load(open(sys.argv[1])); sys.exit(0 if [f["where"] for f in d if f["kind"]=="border-contrast"] == ["#hard"] and not any(f["kind"]=="no-transition" for f in d) else 1)' "$T/border.json"; then ok "border: a border stronger in dark at #hard only"; else bad "border"; cat "$T/border.json"; fi
A eval "JSON.stringify(look.diff('dark', 'light'))" | decode > $T/border-rev.json
if uv run python -c 'import json,sys; d=json.load(open(sys.argv[1])); sys.exit(0 if [f["where"] for f in d if f["kind"]=="border-contrast"] == ["#hard"] else 1)' "$T/border-rev.json"; then ok "border: the dark capture first, as a --dark cell takes them, still names #hard only"; else bad "border reversed"; cat "$T/border-rev.json"; fi
A set media light >/dev/null
A open about:blank >/dev/null
PORT=$(A get cdp-url | sed 's|.*127.0.0.1:\([0-9]*\)/.*|\1|')
node "$D/cell.mjs" "$PORT" "file://$D/fixtures/dirty.html" "$T/cells" dirty --touch --open "document.getElementById('flip').classList.add('on')" > "$T/cell.txt" 2>&1
if grep -q "^dirty: [0-9]*px coarse light; [1-9][0-9]* lines" "$T/cell.txt" && uv run python -c 'import json,sys; d=json.load(open(sys.argv[1])); sys.exit(0 if d["rest"]["count"] > 10 and d["env"]["coarse"] is True and any(f["where"] == "#flip" for f in d["diff"]) else 1)' "$T/cells/dirty.json"; then ok "cell: the runner reads count, env and diff on the dirty fixture under touch"; else bad "cell runner"; cat "$T/cell.txt" | head -5; fi
A set media light reduced-motion >/dev/null
node "$D/cell.mjs" "$PORT" "file://$D/fixtures/motion.html" "$T/cells" leak --w 900 --h 600 > "$T/leak.txt" 2>&1
A set media light >/dev/null
if uv run python -c 'import json,sys; sys.exit(0 if json.load(open(sys.argv[1]))["env"].get("reduced") is False else 1)' "$T/cells/leak.json"; then ok "cell: a reduced-motion setting left in the session does not reach a cell"; else bad "cell: reduced motion leaks into a cell"; cat "$T/leak.txt" | head -3; fi
node "$D/cell.mjs" "$PORT" "file://$D/fixtures/late.html" "$T/cells" late --w 800 --h 600 > "$T/late.txt" 2>&1
if uv run python -c 'import json,sys; d=json.load(open(sys.argv[1])); sys.exit(0 if any(f["kind"]=="tap-target" and f["where"]=="#late" for f in d["rest"]["findings"]) else 1)' "$T/cells/late.json"; then ok "cell: the first probe waits until the page is quiet after load"; else bad "cell: load wait"; cat "$T/late.txt"; fi
A open "file://$D/fixtures/motion.html" >/dev/null; A eval "$(cat "$D/look.js")" >/dev/null
n=$(A eval "(async () => { const t = swap(); await t.ready; look(); return document.getAnimations().filter((a) => a.playState === 'running' && a.effect?.pseudoElement?.startsWith('::view-transition')).length })()")
if [ "$n" = "0" ]; then ok "look: a running view transition is finished before the read"; else bad "look: a view transition left running ($n)"; fi
node "$D/cell.mjs" "$PORT" "file://$D/fixtures/motion.html" "$T/cells" motion-dirty --w 900 --h 600 --open "dirty()" > "$T/motion-dirty.txt" 2>&1
if uv run python -c 'import json,sys; m=json.load(open(sys.argv[1]))["motion"]; got={(f["kind"],f["where"]) for f in m}; want={("snap","#snap"),("snap","#now"),("pop","#gone"),("pop","#arrive"),("anchor-drift","#pop-menu")}; sys.exit(0 if want <= got and not any(w in ("#glide","#fade") for _,w in got) else 1)' "$T/cells/motion-dirty.json"; then ok "motion: a change in the action itself, a snap mid-glide, a vanish, an opaque arrival and a re-centring list are named"; else bad "motion dirty"; cat "$T/motion-dirty.txt"; fi
if uv run python -c 'import json,sys; m=json.load(open(sys.argv[1]))["motion"]; s=[f for f in m if f["kind"]=="snap" and f["where"]=="#snap"]; sys.exit(0 if s and s[0].get("with",0) >= 1 and not any(f["kind"]=="snap" and f["where"]=="#arrive" for f in m) else 1)' "$T/cells/motion-dirty.json"; then ok "motion: the boxes a hop pushes are one line with the hop"; else bad "motion: snap grouping"; fi
node "$D/cell.mjs" "$PORT" "file://$D/fixtures/motion.html" "$T/cells" motion-clean --w 900 --h 600 --open "clean()" > "$T/motion-clean.txt" 2>&1
if uv run python -c 'import json,sys; sys.exit(0 if json.load(open(sys.argv[1]))["motion"] == [] else 1)' "$T/cells/motion-clean.json"; then ok "motion: a glide, a fade-out unmount, a fade-in mount, a fill fading in and a list scaling in read clean"; else bad "motion clean"; cat "$T/motion-clean.txt"; fi
node "$D/cell.mjs" "$PORT" "file://$D/fixtures/motion.html" "$T/cells" motion-scroll --w 900 --h 600 --open "scrolled()" > "$T/motion-scroll.txt" 2>&1
if uv run python -c 'import json,sys; sys.exit(0 if not any(f["kind"]=="snap" for f in json.load(open(sys.argv[1]))["motion"]) else 1)' "$T/cells/motion-scroll.json"; then ok "motion: a window scroll moves every box at once, a fixed box inside a translated one and popovers hung from a scrolling anchor with it, and is no snap"; else bad "motion: window scroll read as a snap"; cat "$T/motion-scroll.txt"; fi
snaps() { uv run python -c 'import json,sys; print(" ".join(sorted({f["where"] for f in json.load(open(sys.argv[1]))["motion"] if f["kind"]=="snap"})))' "$1"; }
node "$D/cell.mjs" "$PORT" "file://$D/fixtures/motion.html" "$T/cells" motion-pinned --w 900 --h 600 --open "pinned()" > "$T/motion-pinned.txt" 2>&1
if [ "$(snaps "$T/cells/motion-pinned.json")" = "#pin" ]; then ok "motion: a fixed box that jumps in the frame the window scrolls is a snap, the scroll is not"; else bad "motion: fixed box snap during a scroll ($(snaps "$T/cells/motion-pinned.json"))"; fi
node "$D/cell.mjs" "$PORT" "file://$D/fixtures/motion.html" "$T/cells" motion-glided --w 900 --h 600 --open "glided()" > "$T/motion-glided.txt" 2>&1
if [ "$(snaps "$T/cells/motion-glided.json")" = "#jump" ]; then ok "motion: a hop during a smooth scroll is a snap, the scroll is not"; else bad "motion: smooth scroll ($(snaps "$T/cells/motion-glided.json"))"; fi
node "$D/cell.mjs" "$PORT" "file://$D/fixtures/motion.html" "$T/cells" motion-panned --w 900 --h 600 --open "panned()" > "$T/motion-panned.txt" 2>&1
if [ -z "$(snaps "$T/cells/motion-panned.json")" ]; then ok "motion: an instant scroll inside an overflow pane, its sticky head held, is no snap"; else bad "motion: pane scroll read as a snap ($(snaps "$T/cells/motion-panned.json"))"; fi
node "$D/cell.mjs" "$PORT" "file://$D/fixtures/motion.html" "$T/cells" motion-slid --w 900 --h 600 --open "slid()" > "$T/motion-slid.txt" 2>&1
if [ -z "$(snaps "$T/cells/motion-slid.json")" ]; then ok "motion: a smooth pane scroll, a popover hung from an anchor inside it, is no snap"; else bad "motion: smooth pane scroll read as a snap ($(snaps "$T/cells/motion-slid.json"))"; fi
node "$D/cell.mjs" "$PORT" "file://$D/fixtures/motion.html" "$T/cells" motion-hopped --w 900 --h 600 --open "hopped()" > "$T/motion-hopped.txt" 2>&1
if [ "$(snaps "$T/cells/motion-hopped.json")" = "#pane-hop #pane-pop" ]; then ok "motion: a box, and an anchored one moved across, that jump in the frame their pane scrolls are snaps, the scroll is not"; else bad "motion: hop during a pane scroll ($(snaps "$T/cells/motion-hopped.json"))"; fi
node "$D/cell.mjs" "$PORT" "file://$D/fixtures/motion.html" "$T/cells" motion-vt --w 900 --h 600 --open "swap()" > "$T/motion-vt.txt" 2>&1
if uv run python -c 'import json,sys; d=json.load(open(sys.argv[1])); m=d["motion"]; sys.exit(0 if not any(f["kind"] in ("snap","pop") for f in m) and any(f["kind"]=="view-transition" for f in m) and not any(f["kind"]=="no-transition" and f["severity"]!="note" for f in d["diff"]) else 1)' "$T/cells/motion-vt.json"; then ok "motion: changes made under a view transition are left to the frames and named once"; else bad "motion: view transition"; cat "$T/motion-vt.txt"; fi
node "$D/cell.mjs" "$PORT" "file://$D/fixtures/motion.html" "$T/cells" motion-root --w 900 --h 600 --watch "#pop-menu" --open "dirty()" > "$T/motion-root.txt" 2>&1
if uv run python -c 'import json,sys; m=json.load(open(sys.argv[1]))["motion"]; sys.exit(0 if ("anchor-drift","#pop-menu") in {(f["kind"],f["where"]) for f in m} else 1)' "$T/cells/motion-root.json"; then ok "motion: --watch on the list itself reads the list"; else bad "motion --watch root"; cat "$T/motion-root.txt"; fi
A open "file://$D/fixtures/motion.html" >/dev/null; A eval "$(cat "$D/look.js")" >/dev/null
A eval "look.watch(600)" >/dev/null; A eval "document.getElementById('gone').remove(); 'ok'" >/dev/null; sleep 0.8
if A eval "JSON.stringify(look.motion())" | grep -q 'vanishes whole'; then ok "motion: by hand, a change in the eval right after look.watch is judged"; else bad "motion: by hand right after watch"; fi
A open "file://$D/fixtures/motion.html" >/dev/null; A eval "$(cat "$D/look.js")" >/dev/null
A eval "look.watch(600)" >/dev/null; A eval "swap(); 'ok'" >/dev/null; sleep 0.8; A eval "look.motion(); look.capture('a'); 'ok'" >/dev/null
A eval "document.getElementById('glide').style.marginLeft = '30px'; 'ok'" >/dev/null
A eval "look.capture('b'); JSON.stringify(look.diff('a', 'b'))" | decode > $T/after-vt.json
if uv run python -c 'import json,sys; d=json.load(open(sys.argv[1])); sys.exit(0 if any(f["kind"]=="no-transition" and f["where"]=="#glide" and f["severity"]=="bad" for f in d) else 1)' "$T/after-vt.json"; then ok "diff: a jump made after a view transition ended is still bad"; else bad "diff: a jump after a view transition"; cat "$T/after-vt.json"; fi
if [ "$(A eval "(() => { try { look.watch(100, '#nope'); return 'no throw' } catch { return 'threw' } })()")" = '"threw"' ]; then ok "motion: a --watch selector that matches nothing throws"; else bad "motion: watch on a missing root"; fi
A open "file://$D/fixtures/motion.html" >/dev/null; A set viewport 400 600 3 >/dev/null
node "$D/frames.mjs" "$PORT" motion.html "$T/dpr" "dirty()" 600 --crop "#now" > /dev/null 2>&1
if uv run python -c 'import json,struct,sys; d=json.load(open(sys.argv[1]+"/frames.json")); w=struct.unpack(">I", open(sys.argv[1]+"/"+d["frames"][-1]["file"],"rb").read()[16:20])[0]; x,y,cw,ch=d["crop"]; sys.exit(0 if x+cw<=w and 100<=cw<=w else 1)' "$T/dpr"; then ok "frames: --crop at device scale 3 lands inside the screencast frame"; else bad "frames: crop at device scale 3"; cat "$T/dpr/frames.json" | head -3; fi
dark() { uv run --with pillow python -c 'import json,sys; from PIL import Image; d=json.load(open(sys.argv[1]+"/frames.json")); x,y,w,h=d["crop"]; im=Image.open(sys.argv[1]+"/"+d["frames"][-1]["file"]).convert("L").crop((x,y,x+w,y+h)); px=list(im.getdata()); print(sum(v<128 for v in px)/len(px))' "$1"; }
A set viewport 402 874 1 >/dev/null
node "$D/frames.mjs" "$PORT" motion.html "$T/dpr1" "dirty()" 600 --crop "#now" > /dev/null 2>&1
f=$(dark "$T/dpr1")
if uv run python -c 'import sys; sys.exit(0 if float(sys.argv[1]) >= 0.6 else 1)' "$f"; then ok "frames: --crop at scale 1 after a cell cleared the device metrics holds the box ($f dark)"; else bad "frames: crop at scale 1 after a cell ($f dark)"; fi
A close >/dev/null
rm -rf "$T"
exit $fail

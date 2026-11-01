#!/usr/bin/env node
// One cell of the ui-check matrix over CDP: the page at a viewport, scheme and pointer, the probe at rest, an optional open
// action with its motion read, capture and diff, the scheme flip for the border band, and a screenshot per state. Prints the lines.
// node cell.mjs <cdp port> <url> <out dir> <tag> [--w 1440 --h 900 --scale 2] [--dark] [--reduced] [--touch] [--open "<js>"] [--wait 600] [--watch <selector>]
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs'
import { join, dirname } from 'node:path'
import { fileURLToPath } from 'node:url'
const argv = process.argv.slice(2)
const flag = (name, dflt) => { const i = argv.indexOf(name); return i < 0 ? dflt : argv[i + 1] }
const has = (name) => argv.includes(name)
const [port, url, out, tag] = argv
if (!tag) { console.error('usage: cell.mjs <cdp port> <url> <out dir> <tag> [--w 1440 --h 900 --scale 2] [--dark] [--reduced] [--touch] [--open "<js>"] [--wait 600] [--watch <selector>]'); process.exit(1) }
const w = Number(flag('--w', has('--touch') ? 390 : 1440)), h = Number(flag('--h', has('--touch') ? 844 : 900)), scale = Number(flag('--scale', 2))
const dark = has('--dark'), reduced = has('--reduced'), touch = has('--touch'), open = flag('--open', ''), settle = Number(flag('--wait', 600)), watch = flag('--watch', 'body')
const list = await (await fetch(`http://127.0.0.1:${port}/json/list`)).json()
const target = list.find((t) => t.type === 'page' && !t.url.startsWith('chrome://') && !t.url.startsWith('devtools://'))
if (!target) { console.error('no page target: open about:blank in the agent-browser session first'); process.exit(1) }
const ws = new WebSocket(target.webSocketDebuggerUrl)
await new Promise((res, rej) => { ws.onopen = res; ws.onerror = rej })
let seq = 0
const pending = new Map()
let loaded = () => {}
ws.onmessage = (e) => {
  const m = JSON.parse(e.data)
  if (m.id && pending.has(m.id)) { pending.get(m.id)(m.result ?? m.error); pending.delete(m.id); return }
  if (m.method === 'Page.loadEventFired') loaded()
}
const call = (method, params = {}) => new Promise((res) => { const id = ++seq; pending.set(id, res); ws.send(JSON.stringify({ id, method, params })) })
const evaluate = async (expression) => {
  const r = await call('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true })
  if (r.exceptionDetails) throw new Error(`eval failed: ${r.exceptionDetails.text} ${r.exceptionDetails.exception?.description ?? ''}`)
  let v = r.result?.value
  while (typeof v === 'string') { try { v = JSON.parse(v) } catch { break } }
  return v
}
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))
// reduced motion is set every time: a setting left in the browser session would otherwise carry into the cell
const media = (scheme) => call('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-color-scheme', value: scheme }, { name: 'prefers-reduced-motion', value: reduced ? 'reduce' : 'no-preference' }] })
const shot = async (file) => { const r = await call('Page.captureScreenshot', { format: 'png' }); writeFileSync(join(out, file), Buffer.from(r.data, 'base64')) }
mkdirSync(out, { recursive: true })
await call('Page.enable')
await call('Page.bringToFront')
await call('Emulation.setDeviceMetricsOverride', { width: w, height: h, deviceScaleFactor: scale, mobile: touch })
await call('Emulation.setTouchEmulationEnabled', { enabled: touch, maxTouchPoints: touch ? 5 : 1 })
await media(dark ? 'dark' : 'light')
const load = new Promise((r) => (loaded = r))
await call('Page.navigate', { url })
await load
await sleep(300)
// the first read waits until the page is quiet: no running animation and no DOM change for 6 frames, at most 3s
await evaluate(`new Promise((done) => { let calm = 0; const t0 = performance.now(); const mo = new MutationObserver(() => (calm = 0)); mo.observe(document, { subtree: true, childList: true, attributes: true, characterData: true }); const tick = () => { calm = document.getAnimations().some((a) => a.playState === 'running') ? 0 : calm + 1; if (calm >= 6 || performance.now() - t0 > 3000) { mo.disconnect(); done('quiet') } else requestAnimationFrame(tick) }; requestAnimationFrame(tick) })`)
await evaluate(readFileSync(join(dirname(fileURLToPath(import.meta.url)), 'look.js'), 'utf8'))
const env = await evaluate(`JSON.stringify({ coarse: matchMedia('(pointer: coarse)').matches, dark: matchMedia('(prefers-color-scheme: dark)').matches, reduced: matchMedia('(prefers-reduced-motion: reduce)').matches, width: innerWidth, pointer: document.documentElement.dataset.pointer ?? null })`)
const result = { tag, url, env, rest: await evaluate(`JSON.stringify(look({ coarse: ${touch} }))`) }
await evaluate(`look.capture('rest'); 'ok'`)
await shot(`${tag}-rest.png`)
// the border band: the other scheme against this one, at rest
await media(dark ? 'light' : 'dark')
await sleep(settle)
result.scheme = await evaluate(`look.capture('other'); JSON.stringify(look.diff('rest', 'other'))`)
await media(dark ? 'dark' : 'light')
await sleep(settle)
if (open) {
  await evaluate(`look.watch(${settle + 200}, ${JSON.stringify(watch)})`)
  await evaluate(`(() => { ${open} })(); 'ok'`)
  await sleep(settle)
  // before look(), which finishes every running transition
  result.motion = await evaluate(`JSON.stringify(look.motion())`)
  result.open = await evaluate(`JSON.stringify(look({ coarse: ${touch} }))`)
  result.diff = await evaluate(`look.capture('open'); JSON.stringify(look.diff('rest', 'open'))`)
  await shot(`${tag}-open.png`)
}
await call('Emulation.clearDeviceMetricsOverride')
ws.close()
writeFileSync(join(out, `${tag}.json`), JSON.stringify(result, null, 1))
const lines = (name, v) => (Array.isArray(v) ? v : v?.findings ?? []).map((f) => `  ${name} ${f.severity} ${f.kind} ${f.where ?? ''} | ${f.say}`)
const all = [...lines('rest', result.rest), ...lines('scheme', result.scheme), ...(open ? [...lines('motion', result.motion), ...lines('open', result.open), ...lines('diff', result.diff)] : [])]
const counted = all.filter((l) => !l.includes(' note '))
console.log(`${tag}: ${env.width}px ${env.coarse ? 'coarse' : 'fine'} ${env.dark ? 'dark' : 'light'}${env.pointer ? ` data-pointer=${env.pointer}` : ''}; ${counted.length} line${counted.length === 1 ? '' : 's'} (rest ${(result.rest.findings ?? []).length}, scheme ${result.scheme.length}${open ? `, motion ${result.motion.length}, open ${(result.open.findings ?? []).length}, diff ${result.diff.filter((f) => f.severity !== 'note').length}` : ''})`)
for (const l of all) console.log(l)

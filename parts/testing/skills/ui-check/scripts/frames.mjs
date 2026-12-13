#!/usr/bin/env node
// Captures the frames Chrome paints around a trigger, over CDP Page.startScreencast, with no window and no ffmpeg.
// node frames.mjs <cdp port> <url needle> <out dir> <trigger js> [settle ms, default 1500] [--crop <selector>]; frames.py reads the result.
// With --crop, the read is cut to that element's box in its end state, so a ground that changes under a mover is left out.
import { mkdirSync, writeFileSync } from 'node:fs'
import { join } from 'node:path'
const cropAt = process.argv.indexOf('--crop')
const cropSelector = cropAt > 0 ? process.argv[cropAt + 1] : ''
const [port, needle, out, trigger, settle = '1500'] = process.argv.slice(2).filter((a, i, all) => a !== '--crop' && all[i - 1] !== '--crop')
if (!trigger) { console.error('usage: frames.mjs <cdp port> <url needle> <out dir> <trigger js> [settle ms]'); process.exit(1) }
const list = await (await fetch(`http://127.0.0.1:${port}/json/list`)).json()
const target = list.find((t) => t.type === 'page' && t.url.includes(needle))
if (!target) { console.error(`no page matching ${needle}:\n` + list.map((t) => `  ${t.type} ${t.url}`).join('\n')); process.exit(1) }
const ws = new WebSocket(target.webSocketDebuggerUrl)
await new Promise((res, rej) => { ws.onopen = res; ws.onerror = rej })
let seq = 0
const pending = new Map()
const frames = []
let frameScale = 0
mkdirSync(out, { recursive: true })
ws.onmessage = (e) => {
  const m = JSON.parse(e.data)
  if (m.id && pending.has(m.id)) { pending.get(m.id)(m.result ?? m.error); pending.delete(m.id); return }
  if (m.method === 'Page.screencastFrame') {
    const { data, metadata, sessionId } = m.params
    const file = `${String(frames.length).padStart(3, '0')}.png`
    const png = Buffer.from(data, 'base64')
    frameScale = png.readUInt32BE(16) / metadata.deviceWidth
    writeFileSync(join(out, file), png)
    frames.push({ file, t: metadata.timestamp * 1000 })
    call('Page.screencastFrameAck', { sessionId })
  }
}
const call = (method, params = {}) => new Promise((res) => { const id = ++seq; pending.set(id, res); ws.send(JSON.stringify({ id, method, params })) })
const now = async () => (await call('Runtime.evaluate', { expression: 'performance.timeOrigin + performance.now()', returnByValue: true })).result.value
await call('Page.enable')
// a tab behind another (a chrome:// page the CLI opened) paints no frame, so the screencast would catch nothing
await call('Page.bringToFront')
await call('Page.startScreencast', { format: 'png', everyNthFrame: 1 })
await new Promise((r) => setTimeout(r, 300))
const t0 = await now()
const r = await call('Runtime.evaluate', { expression: trigger, returnByValue: true, awaitPromise: true })
if (r.exceptionDetails) console.error('trigger threw:', r.exceptionDetails.text, r.exceptionDetails.exception?.description ?? '')
await new Promise((r) => setTimeout(r, Number(settle)))
await call('Page.stopScreencast')
let crop = null
if (cropSelector) {
  // the first match that has a box: a selector such as `dialog` also matches the closed ones, whose box is empty
  const r = await call('Runtime.evaluate', { expression: `(() => { const e = [...document.querySelectorAll(${JSON.stringify(cropSelector)})].find((e) => { const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0 }); if (!e) return null; const r = e.getBoundingClientRect(); return [r.left, r.top, r.width, r.height] })()`, returnByValue: true })
  const box = r.result?.value
  // the screencast paints at its own size, not at devicePixelRatio: its frame's pixels per CSS px of its deviceWidth
  crop = box ? box.map((v) => Math.round(v * (frameScale || 1))) : null
  if (!crop) console.error(`--crop ${cropSelector}: no element with a box in the end state; reading the whole picture`)
}
await new Promise((r) => setTimeout(r, 200))
ws.close()
const rel = frames.map((f) => ({ file: f.file, ms: Math.round(f.t - t0) }))
writeFileSync(join(out, 'frames.json'), JSON.stringify({ url: target.url, trigger, settle: Number(settle), crop, frames: rel }, null, 1))
const first = rel.find((f) => f.ms >= 0)
console.log(`${rel.length} frames in ${out}; ${first ? `first after the trigger at ${first.ms}ms, last at ${rel.at(-1).ms}ms` : 'none after the trigger'}`)

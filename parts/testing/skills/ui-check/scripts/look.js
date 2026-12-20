// Reads a rendered page for the look misses a token check cannot see. Load it with
// `agent-browser eval "$(cat look.js)"`, then call look({ root, coarse }), look.capture(name), look.diff(a, b).
;(() => {
  const px = (v) => parseFloat(v) || 0
  const cs = (el, p) => getComputedStyle(el, p)
  const rect = (el) => el.getBoundingClientRect()
  // the target as the pointer finds it, hit-tested outward from each edge: a pseudo hit area counts, a hidden, clipped or covering one not
  const hitRect = (el, r) => {
    const takes = (x, y) => {
      if (x < 0 || y < 0 || x >= innerWidth || y >= innerHeight) return false
      const h = document.elementFromPoint(x, y)
      return !!h && (h === el || el.contains(h))
    }
    const cx = (r.left + r.right) / 2, cy = (r.top + r.bottom) / 2
    if (!takes(cx, cy)) return { left: r.left, top: r.top, right: r.right, bottom: r.bottom, width: r.width, height: r.height, unread: true }
    // Chrome hit-tests a fractional point as the next whole pixel, so step out in whole pixels: a left or top edge at -1, a right or bottom at 0
    const reach = (x, y, dx, dy) => { const k = (dx || dy) < 0 ? 1 : 0; let n = 0; while (n < 24 && takes(x + dx * (n + k), y + dy * (n + k))) n++; return n }
    const left = r.left - reach(r.left, cy, -1, 0), right = r.right + reach(r.right, cy, 1, 0)
    const top = r.top - reach(cx, r.top, 0, -1), bottom = r.bottom + reach(cx, r.bottom, 0, 1)
    return { left, top, right, bottom, width: right - left, height: bottom - top }
  }
  const path = (el) => {
    const parts = []
    for (let e = el; e && e.nodeType === 1 && parts.length < 5; e = e.parentElement) {
      if (e.id) { parts.unshift('#' + CSS.escape(e.id)); break }
      const tag = e.tagName.toLowerCase()
      const i = e.parentElement ? [...e.parentElement.children].indexOf(e) + 1 : 1
      parts.unshift(e.parentElement ? `${tag}:nth-child(${i})` : tag)
    }
    return parts.join(' > ')
  }
  const visible = (el) => {
    const r = rect(el), c = cs(el)
    if (r.width <= 1 && r.height <= 1) return false
    return r.width > 0 && r.height > 0 && c.visibility !== 'hidden' && c.display !== 'none' && c.opacity !== '0' && !/inset\(50%\)/.test(c.clipPath)
  }
  const inFlow = (el) => visible(el) && !/absolute|fixed/.test(cs(el).position)
  const textNodes = (el) => [...el.childNodes].filter((n) => n.nodeType === 3 && n.textContent.trim())
  const text = (el) => textNodes(el).map((n) => n.textContent.trim()).join(' ')
  const textBox = (el) => {
    const nodes = textNodes(el)
    if (!nodes.length) return null
    const r = document.createRange()
    r.setStart(nodes[0], 0)
    r.setEnd(nodes.at(-1), nodes.at(-1).length)
    return { rect: r.getBoundingClientRect(), lines: new Set([...r.getClientRects()].filter((x) => x.width > 0).map((x) => Math.round(x.top))).size }
  }
  // the visible content of a box: its in-flow children and its own text
  const contentBox = (el) => {
    const parts = [...el.children].filter(inFlow).map(rect)
    const tb = textBox(el)
    if (tb) parts.push(tb.rect)
    if (!parts.length) return null
    return { left: Math.min(...parts.map((p) => p.left)), right: Math.max(...parts.map((p) => p.right)), top: Math.min(...parts.map((p) => p.top)), bottom: Math.max(...parts.map((p) => p.bottom)), lines: tb ? tb.lines : 1, text: tb ? text(el) : '' }
  }
  const canvas = document.createElement('canvas')
  canvas.width = canvas.height = 1
  const ctx = canvas.getContext('2d', { willReadFrequently: true })
  const rgb = (color) => {
    ctx.clearRect(0, 0, 1, 1)
    ctx.fillStyle = '#000'
    ctx.fillStyle = color
    ctx.fillRect(0, 0, 1, 1)
    const d = ctx.getImageData(0, 0, 1, 1).data
    return [d[0], d[1], d[2], d[3] / 255]
  }
  const over = (fg, bg) => [0, 1, 2].map((i) => fg[i] * fg[3] + bg[i] * (1 - fg[3])).concat([1])
  const lum = ([r, g, b]) => {
    const f = (v) => ((v /= 255) <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4)
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)
  }
  const contrast = (a, b) => {
    const [hi, lo] = [lum(a), lum(b)].sort((p, q) => q - p)
    return Math.round(((hi + 0.05) / (lo + 0.05)) * 100) / 100
  }
  const bgOf = (el) => {
    const layers = []
    for (let e = el; e; e = e.parentElement) {
      const c = rgb(cs(e).backgroundColor)
      if (c[3] > 0) { layers.push(c); if (c[3] >= 1) break }
    }
    let out = [255, 255, 255, 1]
    for (const c of layers.reverse()) out = over(c, out)
    return out
  }
  const borderContrast = (el) => {
    const c = cs(el)
    if (px(c.borderTopWidth) === 0 || c.borderTopStyle === 'none') return null
    const under = bgOf(el.parentElement || el)
    // a translucent border paints over the box's own fill unless that fill stops at the padding box
    const base = c.backgroundClip === 'border-box' ? over(rgb(c.backgroundColor), under) : under
    return contrast(over(rgb(c.borderTopColor), base), under)
  }
  const radius = (c, r) => {
    const v = c.borderTopLeftRadius
    const n = v.endsWith('%') ? (parseFloat(v) / 100) * Math.min(r.width, r.height) : px(v)
    return Math.min(n, Math.min(r.width, r.height) / 2)
  }
  const LIVE = '[aria-live]:not([aria-live=off]), [role=status], [role=alert]'
  const POINTER = 'button, a[href], input:not([type=hidden]), select, textarea, summary, [role=button], [role=tab], [role=option], [role=menuitem]'
  const INTERACTIVE = `${POINTER}, [tabindex]`
  const LABELLED = 'button, label, h1, h2, h3, h4, h5, h6, summary, a[href], [role=tab], [role=option], [role=menuitem]'
  const ONE_LINE = 'button, summary, [role=tab], [role=option], [role=menuitem], label:has(> input[type=radio]), label:has(> input[type=checkbox])'
  const CONTROL = 'input:not([type=checkbox]):not([type=radio]):not([type=range]):not([type=hidden]), select, textarea'
  const spread = (xs) => Math.max(...xs) - Math.min(...xs)
  const TRIGGER = '[role=combobox], [aria-haspopup]:not([aria-haspopup=false]):not([aria-haspopup=dialog]), button[popovertarget]'
  const BOXY = `${CONTROL}, ${TRIGGER}, button, [role=button]`
  const PRESSED = 'input[type=submit], input[type=button], input[type=reset], input[type=image], input[type=file], input[type=color]'
  const isValue = (el) => (el.matches(CONTROL) && !el.matches(PRESSED)) || el.matches(TRIGGER)
  const ROOM = 4
  const CORNERS = ['borderTopLeftRadius', 'borderTopRightRadius', 'borderBottomRightRadius', 'borderBottomLeftRadius']
  const differs = (a, b) => [0, 1, 2].some((i) => Math.abs(a[i] - b[i]) >= 3)
  // a ring drawn as a shadow with no offset and no blur is an edge too
  const ringOf = (c, under) => { for (const s of c.boxShadow.split(/,(?![^(]*\))/)) { const m = s.trim().match(/^(.+\)|\S+) 0px 0px 0px ([\d.]+)px/); if (m && +m[2] > 0 && differs(over(rgb(m[1]), under), under)) return over(rgb(m[1]), under) } return null }
  const lineOf = (c, face) => px(c.borderTopWidth) > 0 && c.borderTopStyle !== 'none' && differs(over(rgb(c.borderTopColor), face), face) ? over(rgb(c.borderTopColor), face) : null
  const paint = (e) => { const c = cs(e), under = bgOf(e.parentElement || e), face = over(rgb(c.backgroundColor), under); return { edge: lineOf(c, face) || ringOf(c, under), fill: differs(face, under) ? face : null } }
  // a field drawn by its wrapper: the nearest ancestor with an edge or a fill that holds no other value control
  const boxOf = (el, stop) => {
    if (!el.matches(CONTROL) || paint(el).edge || paint(el).fill) return el
    for (let e = el.parentElement, n = 0; e && e !== stop && n < 3; e = e.parentElement, n++) {
      if ([...e.querySelectorAll(BOXY)].filter(isValue).length > 1) break
      if (paint(e).edge || paint(e).fill) return e
    }
    return el
  }
  const shownText = (el) => { const w = document.createTreeWalker(el, NodeFilter.SHOW_TEXT); for (let n = w.nextNode(); n; n = w.nextNode()) if (n.textContent.trim() && visible(n.parentElement)) return true; return false }
  const seen = (x, ground) => differs(over(rgb(x.c.backgroundColor), bgOf(x.el.parentElement || x.el)), ground) || !!lineOf(x.c, ground)
  // the strip a control sits in: its toolbar, else the outermost ancestor no taller than a bar
  const barOf = (el, root) => {
    const tb = el.closest('[role=toolbar]')
    if (tb) return tb
    const cap = Math.max(64, rect(el).height * 2)
    let b = el.parentElement
    while (b && b !== root && b.parentElement && rect(b.parentElement).height <= cap) b = b.parentElement
    return b && rect(b).height <= cap ? b : null
  }
  const sameKind = (kids) => kids.every((k) => k.tagName === kids[0].tagName && k.className === kids[0].className)
  const prose = (el) => cs(el).display === 'inline' && !!el.parentElement && textNodes(el.parentElement).length > 0
  // a box the eye can see: a border or a fill; padding on an invisible box moves its content, not an edge
  const boxed = (el) => { const c = cs(el); return px(c.borderLeftWidth) > 0 || rgb(c.backgroundColor)[3] > 0 }
  const inScroller = (el, axis) => {
    for (let e = el.parentElement; e && e !== document.body; e = e.parentElement) {
      if (/auto|scroll/.test(cs(e)[axis === 'x' ? 'overflowX' : 'overflowY'])) return true
    }
    return false
  }
  const dist = (p, q, r) => Math.hypot(Math.max(r.left - p, 0, p - r.right), Math.max(r.top - q, 0, q - r.bottom))

  // a hidden tab paints no frame, so a running transition sits at 0ms however long you wait; every read takes the settled values
  const settle = () => { for (const a of document.getAnimations()) if (a instanceof CSSTransition || a.effect?.pseudoElement?.startsWith('::view-transition')) a.finish() }
  const look = (opts = {}) => {
    settle()
    const root = typeof opts.root === 'string' ? document.querySelector(opts.root) : opts.root || document.body
    const coarse = opts.coarse ?? matchMedia('(pointer: coarse)').matches
    const f = []
    const say = (kind, severity, el, detail, line) => f.push({ kind, severity, where: path(el), ...detail, say: line })
    const de = document.documentElement
    if (de.scrollWidth > de.clientWidth + 1) say('page-overflow', 'broken', de, { scrollWidth: de.scrollWidth, clientWidth: de.clientWidth }, `the page scrolls sideways: ${de.scrollWidth}px of content in a ${de.clientWidth}px viewport`)
    const tops = [...document.querySelectorAll(':popover-open, dialog[open]')].filter((d) => !d.matches(':modal')).map((d) => ({ d, r: rect(d) }))
    const all = [root, ...root.querySelectorAll('*')].filter(visible)
    const cards = [], painted = []
    // a radio or checkbox hidden by sr-only styling is tapped through its label, so the label is the target
    const hiddenBox = [...root.querySelectorAll('input[type=radio], input[type=checkbox]')].filter((i) => !all.includes(i) && !i.disabled && i.closest('label') && visible(i.closest('label'))).map((i) => i.closest('label'))
    // an open modal makes the rest of the page inert, so only its own controls are targets
    const modal = document.querySelector(':modal')
    const targets = [...all, ...new Set(hiddenBox)].filter((el) => (el.matches(INTERACTIVE) || hiddenBox.includes(el)) && !el.disabled && !el.closest('[inert]') && (!modal || modal.contains(el)) && (el.tabIndex >= 0 || hiddenBox.includes(el)) && !(el.matches('a') && prose(el))).map((el) => {
      const box = el.matches('input[type=radio], input[type=checkbox]') && el.closest('label') ? rect(el.closest('label')) : rect(el)
      const r = box.width < 44 || box.height < 44 ? hitRect(el, box) : box
      // a box that takes focus only so its keys scroll it is no pointer target
      const o = cs(el), scroll = !el.matches(POINTER) && ((el.scrollWidth > el.clientWidth && /auto|scroll/.test(o.overflowX)) || (el.scrollHeight > el.clientHeight && /auto|scroll/.test(o.overflowY)))
      return { el, r, scroll, small: r.width < 24 || r.height < 24 }
    }).filter((t) => t.r.width >= 1 && t.r.height >= 1)
    for (const el of all) {
      const c = cs(el), r = rect(el), t = text(el)
      if ((rgb(c.backgroundColor)[3] > 0 || (px(c.borderTopWidth) > 0 && c.borderTopStyle !== 'none' && rgb(c.borderTopColor)[3] > 0)) && r.width >= 16 && r.height >= 16) painted.push({ el, c, r })
      if (painted.at(-1)?.el === el && r.width >= 24 && CORNERS.some((k) => px(c[k]) >= 2)) cards.push(painted.at(-1))
      // what the box cuts off
      const spills = (side) => t || [...el.querySelectorAll('*')].some((k) => visible(k) && (side === 'x' ? rect(k).right > r.right + 1 : rect(k).bottom > r.bottom + 1))
      if (/hidden|clip/.test(c.overflowX) && el.scrollWidth > el.clientWidth + 1 && c.textOverflow !== 'ellipsis' && spills('x')) say('clipped', t ? 'broken' : 'bad', el, { axis: 'x', scrollWidth: el.scrollWidth, clientWidth: el.clientWidth, text: t.slice(0, 40) }, `${el.scrollWidth - el.clientWidth}px of content is cut at the right edge of a ${c.overflowX} box${t ? ' holding text' : ''}`)
      if (/hidden|clip/.test(c.overflowY) && el.scrollHeight > el.clientHeight + 1 && c.webkitLineClamp === 'none' && spills('y')) say('clipped', t ? 'broken' : 'bad', el, { axis: 'y', scrollHeight: el.scrollHeight, clientHeight: el.clientHeight, text: t.slice(0, 40) }, `${el.scrollHeight - el.clientHeight}px of content is cut at the bottom of a ${c.overflowY} box${t ? ' holding text' : ''}`)
      if (de.scrollWidth <= de.clientWidth + 1 && (r.right > innerWidth + 1 || r.left < -1) && !inScroller(el, 'x')) say('offscreen', 'bad', el, { left: Math.round(r.left), right: Math.round(r.right), innerWidth }, `the box runs past the viewport edge (${Math.round(r.left)} to ${Math.round(r.right)} in ${innerWidth}px) and is cut at the window`)
      // centring: where the style centres, the content sits on the centre of the padding box
      const cb = contentBox(el)
      const row = /flex|grid/.test(c.display) && c.flexDirection !== 'column'
      // a row reads off its vertical centre only in a box that shows its top and bottom: its own, or one it fills
      const showsY = () => {
        for (let e = el; e && e !== de; e = e.parentElement) {
          const s = cs(e), q = rect(e)
          if (e !== el && (Math.abs(q.top + px(s.borderTopWidth) - r.top) > 1 || Math.abs(q.bottom - px(s.borderBottomWidth) - r.bottom) > 1)) return false
          if (e.matches(INTERACTIVE) || rgb(s.backgroundColor)[3] > 0 || s.backgroundImage !== 'none' || s.boxShadow !== 'none' || (px(s.borderTopWidth) > 0 && px(s.borderBottomWidth) > 0)) return true
        }
        return false
      }
      const centresX = (c.textAlign === 'center' && !/flex|grid/.test(c.display) && !!t) || (row && c.justifyContent === 'center')
      const centresY = row && c.alignItems === 'center' && showsY()
      if (cb && cb.lines === 1) {
        const dx = (cb.left + cb.right) / 2 - (r.left + px(c.borderLeftWidth) + r.right - px(c.borderRightWidth)) / 2
        const dy = (cb.top + cb.bottom) / 2 - (r.top + px(c.borderTopWidth) + r.bottom - px(c.borderBottomWidth)) / 2
        const what = cb.text ? `"${cb.text.slice(0, 20)}"` : 'the content'
        if (centresX && Math.abs(dx) > 1) say('off-centre', Math.abs(dx) >= 2 ? 'broken' : 'bad', el, { axis: 'x', offset: Math.round(dx * 10) / 10, text: cb.text.slice(0, 20) }, `${what} sits ${Math.abs(Math.round(dx * 10) / 10)}px ${dx > 0 ? 'right' : 'left'} of the centre of a box that centres it`)
        if (centresY && Math.abs(dy) > 1) say('off-centre', Math.abs(dy) >= 2 ? 'broken' : 'bad', el, { axis: 'y', offset: Math.round(dy * 10) / 10, text: cb.text.slice(0, 20) }, `${what} sits ${Math.abs(Math.round(dy * 10) / 10)}px ${dy > 0 ? 'below' : 'above'} the centre of a box that centres it`)
      }
      // a nested corner is the outer radius minus the inset
      const p = el.parentElement
      if (p && p !== de && visible(p) && !/absolute|fixed/.test(c.position) && (rgb(c.backgroundColor)[3] > 0 || px(c.borderTopWidth) > 0)) {
        const pc = cs(p), pr = rect(p), prad = radius(pc, pr), rc = radius(c, r)
        const ix = r.left - pr.left, iy = r.top - pr.top
        if (prad > 0 && ix >= 0 && iy >= 0 && ix < prad && iy < prad && !/hidden|clip/.test(pc.overflow)) {
          const want = Math.max(0, prad - Math.max(ix, iy))
          if (Math.abs(rc - want) > 1) say('radius-nesting', 'bad', el, { radius: Math.round(rc), outer: Math.round(prad), inset: Math.round(Math.max(ix, iy)), want: Math.round(want) }, `a ${Math.round(rc)}px corner ${Math.round(Math.max(ix, iy))}px inside a ${Math.round(prad)}px corner; concentric would be ${Math.round(want)}px`)
        }
      }
      // the boundary of a text control reads against the page
      if (el.matches(CONTROL) && !el.disabled) {
        const box = boxOf(el, de), under = bgOf(box.parentElement || box)
        const bc = borderContrast(box) ?? contrast(over(rgb(cs(box).backgroundColor), under), under)
        if (bc < 3) say('boundary-contrast', 'bad', el, { contrast: bc, by: borderContrast(box) ? 'border' : 'fill' }, `the control's ${borderContrast(box) ? 'border' : 'fill'} reads ${bc}:1 against the surface; 3:1 marks a boundary`)
      }
      // targets: undersized and crowded is the failure; a modal makes the page inert, a popover does not
      const tg = targets.find((x) => x.el === el)
      if (tg) {
        const w = Math.round(tg.r.width), h = Math.round(tg.r.height), cx = (tg.r.left + tg.r.right) / 2, cy = (tg.r.top + tg.r.bottom) / 2
        if (tg.small && !tg.scroll) {
          const crowded = targets.some((o) => o.el !== el && !o.scroll && (dist(cx, cy, o.r) < 12 || (o.small && Math.hypot(cx - (o.r.left + o.r.right) / 2, cy - (o.r.top + o.r.bottom) / 2) < 24)))
          const unread = tg.r.unread ? '; its centre is off the viewport or covered, so only its box was read' : ''
          say('tap-target', crowded ? 'broken' : 'bad', el, { width: w, height: h, crowded }, `a ${w}×${h}px target${crowded ? ' with another target inside its 24px circle' : ', spaced'}; WCAG 2.5.8 asks 24×24${unread}`)
        } else if (coarse && !tg.scroll && (w < 44 || h < 44)) say('tap-target', 'bad', el, { width: w, height: h, coarse: true }, `a ${w}×${h}px target on a touch screen; 44×44 is the platform floor${tg.r.unread ? '; only its box was read' : ''}`)
        for (const { d, r: tr } of tops) if (!d.contains(el) && r.left < tr.right - 4 && r.right > tr.left + 4 && r.top < tr.bottom - 4 && r.bottom > tr.top + 4) say('covered-tabbable', 'bad', el, { under: path(d) }, `a focusable control sits under the open ${d.tagName.toLowerCase()}: Tab must not land on it while the ${d.tagName.toLowerCase()} is open`)
        // a toast or status painted over the control, sampled at its centre and inset corners; a pointer-events: none layer is not seen
        const pts = [[(r.left + r.right) / 2, (r.top + r.bottom) / 2], [r.left + 2, r.top + 2], [r.right - 2, r.top + 2], [r.left + 2, r.bottom - 2], [r.right - 2, r.bottom - 2]].filter(([x, y]) => x >= 0 && y >= 0 && x < innerWidth && y < innerHeight)
        // a corner point off a rounded control's shape does not hit it, so only the points that reach the control count
        const reads = pts.map(([x, y]) => { const s = document.elementsFromPoint(x, y), i = s.findIndex((e) => e === el || el.contains(e)); return i < 0 ? null : s.slice(0, i).map((e) => e.closest(LIVE)).find((l) => l && !l.contains(el) && visible(l)) || false }).filter((v) => v !== null)
        const covers = reads.filter(Boolean)
        if (covers.length) say('covered-control', covers.length === reads.length ? 'broken' : 'bad', el, { by: path(covers[0]), points: `${covers.length}/${reads.length}` }, `${covers.length === reads.length ? 'the whole control' : 'part of the control'} sits under ${path(covers[0])}, a toast or status layer: move the layer off it, since a focused control hidden whole fails WCAG 2.4.11`)
      }
      // the words
      if (t && el.matches(LABELLED) && !(el.matches('a') && prose(el))) {
        const first = t[0]
        if (first !== first.toUpperCase() && first === first.toLowerCase() && /\p{L}/u.test(first)) say('lowercase-label', 'bad', el, { text: t.slice(0, 30) }, `"${t.slice(0, 30)}" starts with a lowercase letter`)
        if (c.textTransform === 'uppercase' || (/\s/.test(t) && /\p{L}/u.test(t) && t === t.toUpperCase())) say('all-caps', 'bad', el, { text: t.slice(0, 30) }, `"${t.slice(0, 30)}" is set in all caps`)
      }
      if (cb && cb.lines > 1 && el.matches(ONE_LINE)) say('wrapped', 'bad', el, { lines: cb.lines, text: t.slice(0, 30) }, `"${t.slice(0, 30)}" wraps onto ${cb.lines} lines in a one-line control`)
      // repeated children: even gaps, equal cells, shared edges
      const kids = [...el.children].filter(inFlow)
      if (kids.length >= 2) {
        const rs = kids.map(rect)
        const inRow = rs.every((k) => Math.abs(k.top - rs[0].top) <= 1)
        const column = !inRow && rs.every((k, i) => i === 0 || k.top >= rs[i - 1].bottom - 1)
        if (kids.length >= 3 && inRow && sameKind(kids)) {
          const gaps = rs.slice(1).map((k, i) => Math.round((k.left - rs[i].right) * 10) / 10)
          // a last child pushed to the far edge is a spacer, not an uneven gap
          const spacer = gaps.at(-1) === Math.max(...gaps) && Math.abs(rs.at(-1).right - (r.right - px(c.paddingRight) - px(c.borderRightWidth))) <= 1 && spread(gaps.slice(0, -1)) <= 1
          if (spread(gaps) > 1 && gaps.every((g) => g >= -1) && !spacer) say('uneven-gaps', 'bad', el, { axis: 'x', gaps }, `the gaps between the ${kids.length} children in a row are ${gaps.join(', ')}px`)
        }
        if (kids.length >= 3 && column && sameKind(kids)) {
          const gaps = rs.slice(1).map((k, i) => Math.round((k.top - rs[i].bottom) * 10) / 10)
          if (spread(gaps) > 1) say('uneven-gaps', 'bad', el, { axis: 'y', gaps }, `the gaps between the ${kids.length} stacked children are ${gaps.join(', ')}px`)
        }
        if (column) {
          // rows of one kind where only some carry a fill or a border: a lit row's state, so each row is read by its text
          const lit = sameKind(kids) && kids.some(boxed) && !kids.every(boxed)
          const lead = (k) => { if (boxed(k) && !lit) return rect(k).left; const tb = textBox(k); const first = k.firstElementChild; return tb ? tb.rect.left : first && visible(first) ? rect(first).left : rect(k).left }
          // a bare child (no element, no text, no image, not a replaced element: a handle drawing a pill in ::before) has no edge to share
          const bare = (k) => !k.children.length && !textNodes(k).length && !k.matches('img, input, select, textarea, svg, video, canvas, iframe') && cs(k).backgroundImage === 'none'
          const lefts = kids.filter((k) => !bare(k)).map((k) => Math.round(lead(k) * 10) / 10)
          const s = spread(lefts)
          if (s > 1 && s < 12) say('misaligned-edges', 'bad', el, { lefts }, `the content of stacked children starts at ${[...new Set(lefts)].join(', ')}px, ${s}px apart, so the rows share no left edge`)
          const fills = lit ? kids.filter(boxed).map((k) => Math.round(rect(k).left * 10) / 10) : []
          if (spread(fills) > 1 && spread(fills) < 12) say('misaligned-edges', 'bad', el, { lefts: fills }, `the fills of stacked rows start at ${[...new Set(fills)].join(', ')}px, ${spread(fills)}px apart, so the rows share no left edge`)
        }
        if (/grid/.test(c.display) && c.gridTemplateColumns.split(' ').length >= 2 && kids.length >= 3 && sameKind(kids)) {
          const ws = rs.map((k) => Math.round(k.width)), hs = rs.map((k) => Math.round(k.height))
          if (spread(hs) > 1) say('uneven-sizes', 'bad', el, { heights: [...new Set(hs)] }, `cells of one kind in a grid are ${[...new Set(hs)].join(', ')}px tall`)
          if (spread(ws) > 1 && c.gridTemplateColumns.split(' ').every((w) => w === c.gridTemplateColumns.split(' ')[0])) say('uneven-sizes', 'bad', el, { widths: [...new Set(ws)] }, `cells of one kind in an equal-column grid are ${[...new Set(ws)].join(', ')}px wide`)
        }
      }
    }
    // one bar, one treatment: the value controls on a line of a thin strip share their edge, their fill and their height
    const bars = new Map()
    for (const el of all) {
      if (!el.matches(BOXY) || el.disabled || el.ariaDisabled === 'true' || !(el.matches(CONTROL) || shownText(el)) || !el.checkVisibility({ opacityProperty: true, checkOpacity: true })) continue
      const bar = barOf(el, root)
      if (bar) bars.set(bar, [...(bars.get(bar) || []), el])
    }
    const hex = (k) => '#' + [0, 1, 2].map((i) => Math.round(k[i]).toString(16).padStart(2, '0')).join('')
    const alike = (p, q) => (!p && !q) || (!!p && !!q && !differs(p, q))
    for (const [bar, els] of bars) {
      const br = rect(bar), bc = cs(bar)
      const drawn = els.map((el) => {
        const box = boxOf(el, bar), r = rect(box)
        return { el, r, h: Math.round(r.height), ...paint(box), name: ((el.innerText || '').trim().replace(/\s+/g, ' ') || el.ariaLabel || el.placeholder || el.value || el.tagName.toLowerCase()).slice(0, 24) }
      }).filter((d) => { const y = (d.r.top + d.r.bottom) / 2, f = rect(els[0]); return y >= f.top && y <= f.bottom })
      const values = drawn.filter((d) => isValue(d.el))
      if (values.length >= 2 && (values.some((d) => !alike(d.edge, values[0].edge) || !alike(d.fill, values[0].fill)) || spread(values.map((d) => d.h)) > 1)) {
        const told = (d) => `"${d.name}" ${d.edge ? `edge ${hex(d.edge)}` : 'no edge'}, ${d.fill ? `fill ${hex(d.fill)}` : 'no fill'}, ${d.h}px`
        say('mixed-controls', 'bad', bar, { controls: values.map((d) => ({ name: d.name, edge: d.edge && hex(d.edge), fill: d.fill && hex(d.fill), height: d.h })) }, `the controls of one bar differ: ${values.map(told).join('; ')}; one bar takes one edge, one fill and one height`)
      }
      // a boxed control too tall for its bar: neither flush with the bar's line nor clear of it
      const lined = (side) => {
        if (px(side ? bc.borderBottomWidth : bc.borderTopWidth) > 0 || differs(bgOf(bar), bgOf(bar.parentElement || bar))) return true
        const sib = side ? bar.nextElementSibling : bar.previousElementSibling
        return !!sib && visible(sib) && (px(side ? cs(sib).borderTopWidth : cs(sib).borderBottomWidth) > 0 || differs(bgOf(sib), bgOf(bar)))
      }
      const tight = drawn.filter((d) => d.edge || d.fill).map((d) => ({ ...d, top: d.r.top - br.top - px(bc.borderTopWidth), bottom: br.bottom - px(bc.borderBottomWidth) - d.r.bottom })).find((d) => d.r.height + 2 * ROOM > br.height - px(bc.borderTopWidth) - px(bc.borderBottomWidth) && ((lined(0) && d.top > 0.5 && d.top < ROOM) || (lined(1) && d.bottom > 0.5 && d.bottom < ROOM)))
      if (tight) say('cramped', 'bad', bar, { control: tight.name, height: tight.h, bar: Math.round(br.height), top: Math.round(tight.top * 10) / 10, bottom: Math.round(tight.bottom * 10) / 10 }, `"${tight.name}", ${tight.h}px tall, sits ${Math.round(tight.top * 10) / 10}px under the top and ${Math.round(tight.bottom * 10) / 10}px over the bottom of its ${Math.round(br.height)}px bar; a boxed control keeps ${ROOM}px from the bar's line, or sits flush on it`)
    }
    // a run of joined boxes ends as it starts: a rounded first end and a square last end is a group that lost a corner
    const RUNS = [[[0, 3], [1, 2], 'right'], [[1, 2], [0, 3], 'left'], [[0, 1], [3, 2], 'bottom'], [[3, 2], [0, 1], 'top']]
    const dimmed = new Set()
    const edgeOn = (x, ks, round) => ks.every((k) => (px(x.c[CORNERS[k]]) >= 2) === round)
    for (const a of cards) for (const [start, end, side] of RUNS) {
      if (!edgeOn(a, start, true) || !edgeOn(a, end, false)) continue
      const across = side === 'right' || side === 'left', back = { right: 'left', left: 'right', bottom: 'top', top: 'bottom' }[side]
      const next = (x) => painted.find((n) => n !== x && Math.abs(n.r[back] - x.r[side]) <= 1 && (across ? Math.abs(n.r.top - x.r.top) <= 1 && Math.abs(n.r.bottom - x.r.bottom) <= 1 : Math.abs(n.r.left - x.r.left) <= 1 && Math.abs(n.r.right - x.r.right) <= 1) && !x.el.contains(n.el) && !n.el.contains(x.el))
      let last = a, n = 0
      for (let x = next(a); x && n < painted.length; x = next(x)) { last = x; n++ }
      const faint = n && [a, last].map((x) => +x.c.opacity)
      if (n && faint[0] !== faint[1] && !(dimmed.has(a.el) && dimmed.has(last.el)) && dimmed.add(a.el).add(last.el)) say('joined-strength', 'bad', last.el, { starts: path(a.el), opacity: faint }, `the parts of one joined control show at two strengths, opacity ${faint.join(' and ')}; a joined group takes one appearance, so dim it whole or not at all`)
      if (!n || !edgeOn(last, end, false) || !seen(last, bgOf(last.el.parentElement))) continue
      // a rounded ancestor that clips at that edge rounds the end for it
      let clipped = false
      for (let e = last.el.parentElement; e && e !== de && !clipped; e = e.parentElement) clipped = /hidden|clip/.test(cs(e).overflow) && px(cs(e).borderTopLeftRadius) >= 2 && Math.abs(rect(e)[side] - last.r[side]) <= 2
      if (!clipped) say('joined-end', 'bad', last.el, { starts: path(a.el), side }, `a joined group starts with a rounded end and stops square at its ${side} end; the last part takes the group's corner`)
    }
    // two rounded boxes that touch leave the ground showing at each end of the join
    for (let i = 0; i < Math.min(cards.length, 400); i++) for (let j = i + 1; j < Math.min(cards.length, 400); j++) {
      const a = cards[i], b = cards[j]
      if (a.el.contains(b.el)) continue
      const R = (x, k) => px(x.c[k]) >= 2, near = (p, q) => Math.abs(p - q) <= 1
      const [up, low] = near(a.r.bottom, b.r.top) ? [a, b] : near(b.r.bottom, a.r.top) ? [b, a] : []
      const [lft, rgt] = near(a.r.right, b.r.left) ? [a, b] : near(b.r.right, a.r.left) ? [b, a] : []
      const ends = up ? [near(up.r.left, low.r.left) && R(up, CORNERS[3]) && R(low, CORNERS[0]) && 'left', near(up.r.right, low.r.right) && R(up, CORNERS[2]) && R(low, CORNERS[1]) && 'right'] : lft ? [near(lft.r.top, rgt.r.top) && R(lft, CORNERS[1]) && R(rgt, CORNERS[0]) && 'top', near(lft.r.bottom, rgt.r.bottom) && R(lft, CORNERS[2]) && R(rgt, CORNERS[3]) && 'bottom'] : []
      if (!ends.some(Boolean)) continue
      let lca = a.el.parentElement
      while (lca && !lca.contains(b.el)) lca = lca.parentElement
      const ground = bgOf(lca || de)
      if (![a, b].some((x) => seen(x, ground))) continue
      say('notch', 'bad', b.el, { with: path(a.el), axis: up ? 'y' : 'x', ends: ends.filter(Boolean) }, `two rounded boxes touch with no gap, so the ground shows as a notch at the ${ends.filter(Boolean).join(' and ')} of the join; give them a gap, or square the corners that meet`)
    }
    const SIDES = ['Top', 'Right', 'Bottom', 'Left']
    const widths = (c) => SIDES.map((s) => (c[`border${s}Style`] === 'none' ? 0 : px(c[`border${s}Width`])))
    const drawn = (el) => { const p = paint(el); return !!(p.edge || p.fill) || widths(cs(el)).some((w) => w > 0) }
    const plain = (el) => el === de || el === document.body || el.matches(INTERACTIVE)
    // a row of a list, lit or picked, is no card
    const ROWS = 'label, li, tr, td, [role=option], [role=row], [role=treeitem], [role=listitem], [role=menuitem]'
    const shape = (k) => { const r = rect(k); return `${k.tagName} ${Math.round(r.width)} ${Math.round(r.height)}` }
    const groups = new Map()
    const litRow = (el) => {
      const p = el.parentElement
      if (!p) return false
      if (!groups.has(p)) {
        const g = new Map()
        for (const k of [...p.children].filter(inFlow)) { const s = shape(k); g.has(s) ? g.get(s).push(k) : g.set(s, [k]) }
        groups.set(p, g)
      }
      const rows = groups.get(p).get(shape(el)) || []
      return rows.length >= 2 && !rows.every(drawn)
    }
    const fields = new Set([...document.querySelectorAll(CONTROL)].map((x) => boxOf(x)))
    const cardSet = new Set(all.filter((el) => {
      const r = rect(el), c = cs(el)
      if (r.width < 120 || r.height < 32 || plain(el) || el.matches(ROWS) || fields.has(el)) return false
      const p = paint(el)
      return !!(p.edge || p.fill) && (CORNERS.some((k) => px(c[k]) >= 2) || widths(c).every((w) => w > 0)) && !litRow(el)
    }))
    for (const el of cardSet) {
      let up = el.parentElement
      while (up && !cardSet.has(up)) up = up.parentElement
      if (up) say('card-in-card', 'bad', el, { outer: path(up) }, `a card with its own edge or fill sits inside the card ${path(up)}; drop the inner edge and fill, or give it the outer card's colour`)
    }
    for (const el of all) {
      const c = cs(el), r = rect(el), w = widths(c)
      if (plain(el) || r.width < 24 || r.height < 16) continue
      const thick = Math.max(...w), thin = Math.min(...w), sides = w.filter((x) => x > 0).length
      if (r.width >= 48 && thick >= 3 && ((thin > 0 && thick >= 2 * thin) || (sides === 1 && CORNERS.some((k) => px(c[k]) >= 2) && paint(el).fill))) say('edge-bar', 'bad', el, { widths: w }, `one edge of the box is a ${thick}px bar over ${thin}px on the others; a card takes one even border, and its colour goes on the label, an icon or the fill`)
      const pad = SIDES.map((s) => px(c[`padding${s}`]))
      const framed = paint(el).fill || w.every((x) => x > 0)
      if (!el.matches(BOXY) && framed && contentBox(el) && pad[0] > 0 && pad[2] > 0 && Math.abs(pad[0] - pad[2]) > 1) say('padding-asymmetry', 'bad', el, { top: pad[0], bottom: pad[2] }, `the box pads ${pad[0]}px at the top and ${pad[2]}px at the bottom; a box pads its top and its bottom the same`)
      const kids = [...el.children].filter(inFlow), rs = kids.map(rect)
      const row = kids.length >= 2 && rs.every((k) => Math.abs((k.top + k.bottom) / 2 - (rs[0].top + rs[0].bottom) / 2) <= 2)
      const boxes = row ? kids.filter((k) => k.matches(BOXY) && drawn(k) && rect(k).height >= 16) : []
      if (boxes.length >= 2 && !boxes.every(isValue) && spread(boxes.map((k) => rect(k).height)) > 1) say('uneven-heights', 'bad', el, { heights: boxes.map((k) => Math.round(rect(k).height)) }, `boxes on one line are ${boxes.map((k) => Math.round(rect(k).height)).join(', ')}px tall; boxed elements on one line take one height`)
    }
    for (const [bar, els] of bars) {
      // the parts of a joined group are one control, read by joined-end
      const boxedActs = els.filter((el) => !isValue(el) && drawn(el)), touch = (a, b) => { const p = rect(a), q = rect(b); return Math.abs(p.right - q.left) <= 1 || Math.abs(q.right - p.left) <= 1 }
      const acts = boxedActs.filter((el) => !boxedActs.some((o) => o !== el && touch(el, o))).map((el) => ({ el, c: cs(el), ...paint(el) }))
      const rad = (x) => Math.round(radius(x.c, rect(x.el)))
      // buttons of one fill and one text colour are one variant, so their edges match; a step under 24 in every channel is the same edge to the eye
      const far = (p, q) => [0, 1, 2].some((i) => Math.abs(p[i] - q[i]) >= 24)
      const drift = acts.filter((x) => x.edge && acts.some((o) => o.edge && alike(o.fill, x.fill) && alike(rgb(o.c.color), rgb(x.c.color)) && far(o.edge, x.edge)))
      if (acts.length >= 2 && (spread(acts.map(rad)) > 1 || drift.length)) say('sibling-drift', 'bad', bar, { buttons: acts.map((x) => ({ where: path(x.el), radius: rad(x), edge: x.edge && hex(x.edge) })) }, `the buttons of one bar are drawn more than one way: corners ${[...new Set(acts.map(rad))].join(', ')}px${drift.length ? `, edges ${[...new Set(drift.map((x) => hex(x.edge)))].join(', ')} on one fill` : ''}; copy the corner and the edge of the button beside it`)
    }
    // a scroller's bar sits on the edge of its frame: the window, a dialog, a popover or the painted pane around it
    for (const s of all) {
      if (s === de || s === document.body || !/auto|scroll/.test(cs(s).overflowY) || s.clientHeight < 48 || s.scrollHeight <= s.clientHeight + 1 || paint(s).edge || paint(s).fill) continue
      const open = { top: true, right: true, bottom: true, left: true }
      let a = s, frame = null
      while (a.parentElement && a.parentElement !== de) {
        const p = a.parentElement, ar = rect(a)
        // a fixed or absolute bar beside the scroller holds that side too
        for (const k of [...p.children].filter((x) => x !== a && visible(x)).map(rect).filter((k) => k.width > 0 && k.height > 0)) {
          if (k.bottom <= ar.top + 1) open.top = false
          if (k.top >= ar.bottom - 1) open.bottom = false
          if (k.right <= ar.left + 1) open.left = false
          if (k.left >= ar.right - 1) open.right = false
        }
        a = p
        if (a === document.body || a.matches('dialog, [role=dialog], [popover]') || /auto|scroll/.test(cs(a).overflowY) || paint(a).edge || paint(a).fill) { frame = a; break }
      }
      if (!frame || (frame === document.body && rect(s).height < innerHeight / 2)) continue
      const win = frame === document.body, fr = win ? { top: 0, left: 0, right: de.clientWidth, bottom: innerHeight } : rect(frame), sr = rect(s)
      const inner = win ? [0, 0, 0, 0] : widths(cs(frame))
      const gap = { top: sr.top - fr.top - inner[0], right: fr.right - inner[1] - sr.right, bottom: fr.bottom - inner[2] - sr.bottom, left: sr.left - fr.left - inner[3] }
      const off = Object.entries(gap).filter(([k, v]) => open[k] && v > 1).map(([k, v]) => [k, Math.round(v)])
      if (off.length) say('scrollbar-inset', 'bad', s, { frame: win ? 'window' : path(frame), gaps: Object.fromEntries(off) }, `the scroller stops ${off.map(([k, v]) => `${v}px from the ${k}`).join(', ')} of its ${win ? 'window' : 'frame'}, so the bar sits short of the edge; move that padding or cap inside the scroller`)
    }
    return { url: location.href, viewport: `${innerWidth}×${innerHeight}`, coarse, dark: matchMedia('(prefers-color-scheme: dark)').matches, reduced: matchMedia('(prefers-reduced-motion: reduce)').matches, count: f.length, findings: f }
  }

  // capture the animatable longhands of every element, keyed by the element itself, then diff two captures
  const PROPS = ['background-color', 'color', 'border-top-color', 'border-right-color', 'border-bottom-color', 'border-left-color', 'border-top-width', 'border-top-left-radius', 'border-top-right-radius', 'border-bottom-right-radius', 'border-bottom-left-radius', 'width', 'height', 'min-height', 'max-height', 'opacity', 'translate', 'transform', 'scale', 'rotate', 'box-shadow', 'outline-color', 'outline-width', 'text-decoration-color', 'top', 'right', 'bottom', 'left', 'padding-top', 'padding-right', 'padding-bottom', 'padding-left', 'margin-top', 'margin-left', 'gap', 'font-size', 'flex-basis', 'display', 'visibility', 'overlay']
  const DISCRETE = ['display', 'visibility', 'overlay']
  const SIZE = ['width', 'height', 'min-height', 'max-height']
  const PLACE = /^(margin-|top$|right$|bottom$|left$)/
  const AT_ONCE = ['outline-width', 'outline-color']
  const INHERITED = ['color', 'font-size', 'visibility']
  const ids = new WeakMap()
  let nextId = 1
  const idOf = (el) => { if (!ids.has(el)) ids.set(el, nextId++); return ids.get(el) }
  const captures = {}
  look.capture = (name, root) => {
    const base = typeof root === 'string' ? document.querySelector(root) : root || document.body
    settle()
    const map = {}
    for (const el of [base, ...base.querySelectorAll('*')]) {
      const c = cs(el), s = { _el: el, _path: path(el) }, typed = el.computedStyleMap?.()
      // a margin or an inset compares its computed value: Chrome reports an auto margin as a used 0px after some unrelated style changes
      for (const p of PROPS) s[p] = typed && PLACE.test(p) ? String(typed.get(p)) : c.getPropertyValue(p)
      // a colour on a border or an outline of no width cannot be seen, nor can a size while hidden
      for (const side of ['Top', 'Right', 'Bottom', 'Left']) if (px(c[`border${side}Width`]) === 0 || c[`border${side}Style`] === 'none') s[`border-${side.toLowerCase()}-color`] = ''
      if (px(c.outlineWidth) === 0 || c.outlineStyle === 'none') s['outline-color'] = ''
      if (c.textDecorationLine === 'none') s['text-decoration-color'] = ''
      // an underline in currentColor moves with the colour's own transition
      s._dcColor = c.textDecorationColor === c.color
      if (c.display === 'none' || !el.checkVisibility()) for (const p of PROPS) if (p !== 'display') s[p] = ''
      s._tp = c.transitionProperty
      s._td = c.transitionDuration
      s._tb = c.transitionBehavior
      s._bc = borderContrast(el)
      map[idOf(el)] = s
    }
    const up = base.parentElement
    const outer = up && { _id: idOf(up), ...Object.fromEntries(INHERITED.map((p) => [p, cs(up).getPropertyValue(p)])) }
    captures[name] = { map, outer, dark: matchMedia('(prefers-color-scheme: dark)').matches, at: performance.now() }
    return Object.keys(map).length
  }
  const COVER = {
    background: /^background-color$/, 'border-color': /^border-.*-color$/, 'border-width': /^border-.*-width$/, 'border-radius': /radius$/, border: /^border-.*-(color|width)$/,
    'border-top': /^border-top-(color|width)$/, 'border-right': /^border-right-(color|width)$/, 'border-bottom': /^border-bottom-(color|width)$/, 'border-left': /^border-left-(color|width)$/,
    inset: /^(top|right|bottom|left)$/, 'inset-inline': /^(left|right)$/, 'inset-block': /^(top|bottom)$/, padding: /^padding-/, 'padding-inline': /^padding-(left|right)$/, 'padding-block': /^padding-(top|bottom)$/,
    margin: /^margin-/, 'margin-inline': /^margin-(left|right)$/, 'margin-block': /^margin-(top|bottom)$/, outline: /^outline-/, 'text-decoration': /^text-decoration-color$/, 'row-gap': /^gap$/, 'column-gap': /^gap$/, flex: /^flex-basis$/, font: /^font-size$/,
  }
  const covers = (prop, tp, td) => tp.split(/,\s*/).some((t, i) => {
    const durs = td.split(/,\s*/)
    if (px(durs[i] ?? durs[0]) <= 0) return false
    return t === 'all' || t === prop || (COVER[t] ? COVER[t].test(prop) : false)
  })
  look.diff = (a, b) => {
    const A = captures[a], B = captures[b], out = []
    if (!A || !B) return [{ kind: 'error', severity: 'broken', say: `no capture named ${!A ? a : b}` }]
    const scheme = A.dark !== B.dark
    // a view transition painted between the captures covers their changes; the frames read those
    const vt = (watching?.vtAt ?? []).some((t) => t > Math.min(A.at, B.at) && t < Math.max(A.at, B.at))
    const changedOf = {}
    for (const [id, sa] of Object.entries(A.map)) {
      const sb = B.map[id]
      if (!sb) continue
      const changed = PROPS.filter((k) => sa[k] !== sb[k] && sa[k] !== '' && sb[k] !== '')
      if (changed.length) changedOf[id] = changed
    }
    const entering = Object.keys(B.map).filter((id) => !A.map[id])
    for (const [id, changed] of Object.entries(changedOf)) {
      const sa = A.map[id], sb = B.map[id], el = sb._el
      // a size that follows a changed or an entering descendant is that descendant's own motion, whatever else the box changed
      const follows = Object.keys(changedOf).some((o) => o !== id && el.contains(B.map[o]._el)) || entering.some((o) => el.contains(B.map[o]._el))
      // an inherited value equal to the parent's in both captures moves with the parent, which is judged on its own
      const up = (C) => { const id = ids.get(el.parentElement); return C.map[id] ?? (C.outer?._id === id ? C.outer : undefined) }
      const pa = up(A), pb = up(B)
      const own = (follows ? changed.filter((k) => !SIZE.includes(k)) : changed).filter((k) => !(INHERITED.includes(k) && pa && pb && pa[k] === sa[k] && pb[k] === sb[k]))
      if (!own.length) continue
      const followsColor = (k) => k === 'text-decoration-color' && sa._dcColor && sb._dcColor && (!own.includes('color') || covers('color', sb._tp, sb._td) || covers('color', sa._tp, sa._td))
      const missing = scheme ? [] : own.filter((k) => !AT_ONCE.includes(k) && !DISCRETE.includes(k) && !followsColor(k) && !covers(k, sb._tp, sb._td) && !covers(k, sa._tp, sa._td))
      const discrete = scheme ? [] : own.filter((k) => DISCRETE.includes(k) && !/allow-discrete/.test(sb._tb) && !/allow-discrete/.test(sa._tb))
      if (missing.length || discrete.length) out.push({ kind: 'no-transition', severity: vt ? 'note' : 'bad', where: sb._path, changed, missing, discrete, say: [missing.length ? `${missing.join(', ')} change${missing.length > 1 ? '' : 's'} between ${a} and ${b} with no transition` : '', discrete.length ? `${discrete.join(', ')} change${discrete.length > 1 ? '' : 's'} with no allow-discrete, so the entrance or the exit cannot animate` : ''].filter(Boolean).join('; ') + (vt ? '; a view transition ran meanwhile, so the frames read it' : '') })
      const [lt, dk, ln, dn] = A.dark ? [sb, sa, b, a] : [sa, sb, a, b]
      if (scheme && lt._bc && dk._bc && dk._bc > lt._bc + 0.5) out.push({ kind: 'border-contrast', severity: 'bad', where: sb._path, [a]: sa._bc, [b]: sb._bc, say: `the border reads ${dk._bc}:1 against its surface in ${dn} and ${lt._bc}:1 in ${ln}; a border in dark stays at or under its light contrast` })
    }
    for (const id of entering) out.push({ kind: 'entering', severity: 'note', where: B.map[id]._path, say: `mounted between ${a} and ${b}; its entrance is read by the frames, not by this diff` })
    return out
  }
  // the box of every painted element each animation frame: await look.watch(ms, root), the state change in its own eval, then look.motion()
  const OVER = ':popover-open, dialog[open], [role=menu], [role=listbox]'
  let watching = null
  // path and ancestors at first sight: an element removed during the watch has neither by the time motion() reads it
  const meta = new Map()
  const know = (id, el) => {
    if (!meta.has(id)) { const up = []; for (let e = el.parentElement; e; e = e.parentElement) up.push(e); meta.set(id, { where: path(el), up }) }
  }
  look.watch = (ms = 1500, root) => {
    const base = typeof root === 'string' ? document.querySelector(root) : root || document.body
    if (!base) throw new Error(`look.watch: no element matches ${root}`)
    let ready
    const w = (watching = { frames: [], stop: false, vtAt: [] })
    const primed = new Promise((r) => (ready = r))
    const t0 = performance.now()
    const tick = () => {
      if (w.stop) return
      const alpha = new Map(), moving = new Map()
      const movingOf = (el) => {
        if (!el || el === base.parentElement) return false
        if (!moving.has(el)) moving.set(el, el.getAnimations().length > 0 || movingOf(el.parentElement))
        return moving.get(el)
      }
      const alphaOf = (el) => {
        if (!el || el === document.documentElement) return 1
        if (!alpha.has(el)) alpha.set(el, +cs(el).opacity * alphaOf(el.parentElement))
        return alpha.get(el)
      }
      // [x, y, follows]: the scroll of every scroller that carries the box, the window's through the root's own
      const carry = new Map()
      const inside = (el) => { if (!el) return [0, 0, false]; const [x, y, st] = carryOf(el); return [x + el.scrollLeft, y + el.scrollTop, st] }
      let names
      const named = (n) => {
        if (!names) { names = new Map(); for (const e of document.querySelectorAll('*')) for (const a of (cs(e).anchorName ?? '').split(', ')) if (a.startsWith('--')) names.set(a, e) }
        return names.get(n)
      }
      // the implicit anchor is the invoker; one given only to showPopover({ source }) is not in the DOM to find
      const anchorOf = (el, c) => {
        const n = c.positionAnchor ?? ''
        if (n.startsWith('--')) return named(n)
        if (!el.id || !(n === 'auto' || (n === 'normal' && c.positionArea !== 'none'))) return null
        const id = CSS.escape(el.id)
        return document.querySelector(`[popovertarget="${id}"], [commandfor="${id}"], [interestfor="${id}"]`)
      }
      const carryOf = (el) => {
        if (!carry.has(el)) {
          carry.set(el, [0, 0, false])
          const c = cs(el), p = c.position
          // an absolute or a fixed box scrolls with its anchor, else its containing block, which offsetParent names; a fixed one with neither stays in the window
          const anchor = (p === 'absolute' || p === 'fixed') && anchorOf(el, c)
          const by = p === 'absolute' || p === 'fixed' ? el.offsetParent : el.parentElement
          const [x, y, st] = anchor ? carryOf(anchor) : p === 'fixed' && !by ? [0, 0, false] : inside(by)
          carry.set(el, [x, y, st || p === 'sticky' || !!anchor])
        }
        return carry.get(el)
      }
      const items = new Map()
      for (const el of [base, ...base.querySelectorAll('*')]) {
        const r = rect(el)
        if (r.width * r.height < 16) continue
        const c = cs(el)
        if (c.visibility === 'hidden') continue
        const paints = !/^(transparent|rgba\(0, 0, 0, 0\))$/.test(c.backgroundColor) || c.backgroundImage !== 'none' || c.boxShadow !== 'none' || px(c.borderTopWidth) + px(c.borderRightWidth) + px(c.borderBottomWidth) + px(c.borderLeftWidth) > 0
        const shows = paints || textNodes(el).length > 0 || el.matches('img, svg, video, canvas, input, textarea, select')
        const a = alphaOf(el)
        if (a <= 0.02) continue
        const id = idOf(el)
        know(id, el)
        // content coordinates, so a scroll of the window or of a pane moves no box
        const [sx, sy, follows] = carryOf(el)
        items.set(id, { el, x: r.left + sx, y: r.top + sy, w: r.width, h: r.height, a, shows, anim: movingOf(el), over: el.matches(OVER), follows, sx, sy })
      }
      const vt = document.getAnimations().some((a) => a.effect?.pseudoElement?.startsWith('::view-transition'))
      if (vt) w.vtAt.push(performance.now())
      w.frames.push({ t: performance.now() - t0, items, vt })
      if (w.frames.length === 3) ready('watching')
      if (performance.now() - t0 < ms) requestAnimationFrame(tick)
    }
    requestAnimationFrame(tick)
    // resolves once the frames a snap or a vanish is judged against are recorded; await it before the change
    return primed
  }
  look.motion = () => {
    if (!watching) return [{ kind: 'error', severity: 'broken', say: 'look.motion() needs a look.watch() before the state change' }]
    watching.stop = true
    const F = watching.frames, out = [], seen = new Set()
    const dts = F.slice(1).map((f, i) => f.t - F[i].t).sort((a, b) => a - b)
    const frameMs = dts[dts.length >> 1] || 16.7
    // a late frame carries several frames of glide at once, so it cannot tell a snap from a glide
    const late = (f) => f > 0 && F[f].t - F[f - 1].t > frameMs * 1.6
    const ms = (f) => Math.round(F[f].t)
    // under a view transition the page paints its snapshots, not these boxes: the frames read that change
    const under = (f) => F[f]?.vt || F[f - 1]?.vt
    const vtFrames = F.map((fr, i) => (fr.vt ? i : -1)).filter((i) => i >= 0)
    if (vtFrames.length) out.push({ kind: 'view-transition', severity: 'note', ms: ms(vtFrames[0]), say: `a view transition ran from +${ms(vtFrames[0])}ms to +${ms(vtFrames[vtFrames.length - 1])}ms; the changes under it are read by the frames` })
    const report = (kind, id, el, detail, line) => {
      const key = `${kind} ${id} ${detail.axis ?? ''}`
      if (!seen.has(key)) { seen.add(key); out.push({ kind, severity: 'bad', where: meta.get(id)?.where ?? path(el), ...detail, say: line }) }
    }
    const snaps = []
    for (let f = 2; f < F.length - 1; f++) {
      if (late(f - 1) || late(f) || late(f + 1) || under(f)) continue
      for (const [id, it] of F[f].items) {
        const a = F[f - 2].items.get(id), b = F[f - 1].items.get(id), c = F[f + 1].items.get(id)
        if (!it.shows || !a || !b || !c) continue
        for (const k of ['x', 'y', 'w', 'h']) {
          // a sticky box, and an anchored one whose box Chrome reports a frame behind the scroll, are not judged on an axis that scrolls them
          if (it.follows && ((k === 'x' && it.sx !== b.sx) || (k === 'y' && it.sy !== b.sy))) continue
          const d = it[k] - b[k]
          if (Math.abs(d) > 2 && Math.abs(d) > 3 * Math.max(Math.abs(b[k] - a[k]), Math.abs(c[k] - it[k]), 0.4)) snaps.push({ f, id, el: it.el, k, d })
        }
      }
    }
    // a parent's snap carries its children: the outermost only, and boxes jumping together in one frame as one line
    const groups = new Map()
    for (const s of snaps) {
      if (snaps.some((o) => o !== s && o.f === s.f && o.k === s.k && Math.abs(o.d - s.d) < 0.6 && meta.get(s.id).up.includes(o.el))) continue
      const g = `${s.f} ${s.k} ${Math.round(s.d * 2)}`
      if (groups.has(g)) groups.get(g).with++
      else groups.set(g, { ...s, with: 0 })
    }
    for (const s of groups.values()) {
      const more = s.with ? ` with ${s.with} more box${s.with > 1 ? 'es' : ''} moving the same` : ''
      report('snap', s.id, s.el, { axis: s.k, px: +s.d.toFixed(1), ms: ms(s.f), with: s.with }, `${s.k} moves ${s.d > 0 ? '+' : ''}${s.d.toFixed(1)}px in one frame at +${ms(s.f)}ms${more}, still the frame before and after: a jump inside the motion`)
    }
    // a pop: whole and opaque on its first or last frame, with no ancestor popping with it
    const same = (p, q) => q && ['x', 'y', 'w', 'h'].every((k) => Math.abs(p[k] - q[k]) <= 2)
    for (let f = 1; f < F.length; f++) {
      if (under(f)) continue
      for (const [dir, from, to, near] of [['appears', F[f - 1].items, F[f].items, F[f + 2]?.items], ['vanishes', F[f].items, F[f - 1].items, F[f - 3]?.items]]) {
        const popped = [...to].filter(([id, it]) => it.shows && !from.has(id) && it.a >= 0.9 && same(it, near?.get(id))).map(([id, it]) => [id, it.el])
        for (const [id, el] of popped) {
          if (popped.some(([o, p]) => o !== id && meta.get(id).up.includes(p))) continue
          report('pop', id, el, { ms: ms(f) }, `${dir} whole and opaque in one frame at +${ms(f)}ms; an entrance or an exit transitions opacity or translate, or the element stays mounted until its exit ends`)
        }
      }
    }
    // an open surface holds the edge it opened from; its top and its bottom moving as its height changes reads as a re-centre
    const drift = new Map()
    for (let f = 1; f < F.length; f++) {
      for (const [id, it] of F[f].items) {
        const p = F[f - 1].items.get(id)
        if (!it.over || it.anim || !p || p.anim || Math.abs(it.h - p.h) < 0.3) continue
        const dt = it.y - p.y, db = it.y + it.h - (p.y + p.h)
        if (Math.abs(dt) < 0.3 || Math.abs(db) < 0.3) continue
        const d = drift.get(id) ?? { el: it.el, f, top: 0, h: 0 }
        d.top += dt
        d.h += it.h - p.h
        drift.set(id, d)
      }
    }
    for (const [id, d] of drift) if (Math.abs(d.top) >= 1) report('anchor-drift', id, d.el, { top: +d.top.toFixed(1), height: +d.h.toFixed(1), ms: ms(d.f) }, `its top moves ${d.top.toFixed(1)}px while its height changes ${d.h.toFixed(1)}px, from +${ms(d.f)}ms; an open popover, menu or list holds the edge it opened from and grows away from it`)
    return out
  }
  // rewrites the page's data text in place, so look() reads the layout under real-world values; a reload undoes it
  // a control's label and text with no letter (an amount, a date, a code) stay, since their extremes come from the mock
  const STRESS = {
    long: (t) => `${t} ${t} ${t} ${t}`,
    unbroken: (t) => `${t} ${'Rechtsschutzversicherungsgesellschaften'.repeat(3)}`,
    intl: (t) => `${t} Nguyễn Thị Phương Thảo 東京都渋谷区神南一丁目 👩🏽‍💻🇻🇳`,
  }
  const COPY = 'button, [role=button], label, th, summary, option, [role=tab], [role=menuitem], [role=option], script, style, noscript, textarea'
  look.stress = (kind = 'unbroken', root = document.body) => {
    const grow = Object.hasOwn(STRESS, kind) && STRESS[kind]
    if (!grow) throw new Error(`look.stress: kind is one of ${Object.keys(STRESS).join(', ')}`)
    const w = document.createTreeWalker(typeof root === 'string' ? document.querySelector(root) : root, NodeFilter.SHOW_TEXT)
    const hits = []
    for (let n = w.nextNode(); n; n = w.nextNode()) if (/\p{L}/u.test(n.textContent) && !n.parentElement.closest(COPY) && visible(n.parentElement)) hits.push(n)
    for (const n of hits) n.textContent = n.textContent.replace(/\S(.*\S)?/s, grow)
    return hits.length
  }
  window.look = look
  return 'look ready'
})()

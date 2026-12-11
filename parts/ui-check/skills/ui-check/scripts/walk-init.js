// walk.py's recorder, registered before any page script: each failure is stored as it happens, in sessionStorage so a
// navigation keeps it, and every DOM change stamps the time, so the walk reads a page only once it has gone quiet
;(() => {
  const KEY = '__walk'
  const read = () => { try { return JSON.parse(sessionStorage.getItem(KEY)) || [] } catch { return window[KEY] || [] } }
  const push = (entry) => { const all = [...read(), entry]; window[KEY] = all; try { sessionStorage.setItem(KEY, JSON.stringify(all)) } catch {} }
  window.__walkTake = () => { const all = read(); window[KEY] = []; try { sessionStorage.removeItem(KEY) } catch {} return all }
  window.__walkQuiet = performance.now()
  new MutationObserver(() => { window.__walkQuiet = performance.now() }).observe(document, { subtree: true, childList: true, attributes: true, characterData: true })
  addEventListener('error', (e) => push(['page-error', String(e.error ?? e.message).split('\n')[0]]))
  addEventListener('unhandledrejection', (e) => push(['page-error', `unhandled rejection: ${String(e.reason).split('\n')[0]}`]))
  const consoleError = console.error
  console.error = (...args) => { push(['console-error', args.map(String).join(' ').slice(0, 200)]); consoleError(...args) }
})()

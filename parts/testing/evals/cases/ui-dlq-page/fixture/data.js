// The mock API of the parked messages page. Each call answers as the API does.
(() => {
  const now = Date.now()
  const h = (n) => new Date(now - n * 3600e3).toISOString()
  const rows = []
  const add = (service, handlerName, n, status, errorCode, errorMessage, hours, extra = {}) => {
    for (let i = 0; i < n; i++)
      rows.push({
        id: `${handlerName}-${rows.length}`,
        service,
        handlerName,
        status,
        source: `${handlerName}.events:${i % 3}`,
        position: 55000 + rows.length,
        parkReason: status === 'PENDING_REVIEW' ? 'retriesUsed' : 'transient',
        attempts: status === 'PENDING_REVIEW' ? 8 : 2,
        maxAttempts: 8,
        parkedAt: h(hours - i * 0.1),
        dueAt: h(hours - 1),
        errorCode,
        errorMessage,
        ordered: false,
        history: [{ at: h(hours), event: 'parked' }],
        payload: { eventId: `evt-${rows.length}`, kind: handlerName },
        ...extra,
      })
  }
  add('billing', 'paymentBusinessEvent', 40, 'PENDING_REVIEW', 'ECONNREFUSED', 'connect ECONNREFUSED 10.0.3.12:5432', 9)
  add('billing', 'paymentBusinessEvent', 4, 'RETRYING', 'ECONNREFUSED', 'connect ECONNREFUSED 10.0.3.12:5432', 2)
  add('policy', 'policyBusinessEvent', 3, 'PENDING_REVIEW', 'ValidationError', 'The product configuration has no flow mapping for event PolicyUpdatedEvent', 72, { ordered: true })
  add('policy', 'policyBusinessEvent', 2, 'SKIPPED', 'ValidationError', 'The product configuration has no flow mapping for event PolicyUpdatedEvent', 80)
  add('crm', 'contactChanged', 3, 'RESOLVED', 'ETIMEDOUT', 'request timed out after 30000 ms', 5)

  const open = (r) => r.status !== 'SKIPPED' && r.status !== 'RESOLVED'
  const pick = (body) => rows.filter((r) => (body.rows ? body.rows.includes(r.id) : r.handlerName === body.filter.handlerName))
  const act = (body, to) => {
    if (!body.reviewReason) throw new Error('reviewReason is required')
    let updated = 0
    let notPending = 0
    for (const r of pick(body)) {
      if (r.status !== 'PENDING_REVIEW') notPending++
      else {
        r.status = to
        r.history.push({ at: new Date().toISOString(), event: to === 'SKIPPED' ? 'skipped' : 'replayed', reason: body.reviewReason })
        if (body.purge) r.payload = null
        updated++
      }
    }
    return { updated, notPending }
  }

  window.MOCK = {
    stats() {
      const groups = new Map()
      for (const r of rows) {
        const k = `${r.service}#${r.handlerName}`
        const g = groups.get(k) || { service: r.service, handlerName: r.handlerName, counts: {}, openCount: 0, oldestParkedAt: null }
        g.counts[r.status] = (g.counts[r.status] || 0) + 1
        if (open(r)) {
          g.openCount++
          if (!g.oldestParkedAt || r.parkedAt < g.oldestParkedAt) g.oldestParkedAt = r.parkedAt
        }
        groups.set(k, g)
      }
      return { services: [...new Set(rows.map((r) => r.service))], groups: [...groups.values()].sort((a, b) => a.service.localeCompare(b.service)) }
    },
    list({ handlerName, statuses }) {
      return { rows: rows.filter((r) => r.handlerName === handlerName && (!statuses || statuses.includes(r.status))) }
    },
    replay: (body) => act(body, 'APPROVED_FOR_RETRY'),
    skip: (body) => act(body, 'SKIPPED'),
  }
})()

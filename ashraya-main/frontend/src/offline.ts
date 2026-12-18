import { api } from './api'
const open = () => new Promise<IDBDatabase>((res, rej) => { const r = indexedDB.open('ashraya', 1)
  r.onupgradeneeded = () => { r.result.createObjectStore('requests', { keyPath: 'request_uid' }); r.result.createObjectStore('synclog', { keyPath: 'id', autoIncrement: true }) }
  r.onsuccess = () => res(r.result); r.onerror = () => rej(r.error) })
const tx = async (store: string, mode: IDBTransactionMode, fn: (s: IDBObjectStore) => IDBRequest) => { const d = await open(); return new Promise<any>((res, rej) => { const q = fn(d.transaction(store, mode).objectStore(store)); q.onsuccess = () => res(q.result); q.onerror = () => rej(q.error) }) }
export const listLocal = () => tx('requests', 'readonly', s => s.getAll())
export const putLocal = (r: any) => tx('requests', 'readwrite', s => s.put(r))
export const listLog = () => tx('synclog', 'readonly', s => s.getAll())
const log = (e: any) => tx('synclog', 'readwrite', s => s.add({ ...e, at: new Date().toISOString() }))
export const newUid = () => 'REQ-' + crypto.randomUUID().replace(/-/g, '').slice(0, 10).toUpperCase()

/** Submit: server if reachable, otherwise IndexedDB with honest "not yet sent" state. */
export async function submitRequest(payload: any) {
  const rec = { ...payload, sync: 'pending', saved_at: new Date().toISOString() }
  await putLocal(rec)                                   // always keep a local copy first
  if (navigator.onLine) { try { const ack = await api('/requests', { method: 'POST', body: payload }); await putLocal({ ...rec, sync: 'synced', server_id: ack.id, ack_at: new Date().toISOString() }); await log({ uid: payload.request_uid, result: 'acknowledged by server' }); return { sent: true, ack } } catch { /* fall through to offline */ } }
  ;(await navigator.serviceWorker?.ready)?.sync?.register('sync-requests').catch(() => {})
  return { sent: false }
}
export async function syncAll() {
  const pend = (await listLocal()).filter((r: any) => r.sync !== 'synced'); if (!pend.length || !navigator.onLine) return 0
  try {
    const { acks } = await api('/sync/requests', { method: 'POST', body: { items: pend.map((r: any) => ({ idem_key: r.request_uid, payload: Object.fromEntries(Object.entries(r).filter(([k]) => !['sync', 'saved_at', 'server_id', 'ack_at'].includes(k))) })) } })
    for (const a of acks) { const r = pend.find((p: any) => p.request_uid === a.idem_key); await putLocal({ ...r, sync: 'synced', server_id: a.server_request_id, ack_at: a.ack_at }); await log({ uid: a.idem_key, result: a.status }) }
    localStorage.setItem('ashraya_last_sync', new Date().toISOString()); return acks.length
  } catch (e: any) { await log({ uid: '-', result: 'failed: ' + e.message }); return 0 }
}

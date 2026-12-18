import { useEffect, useState } from 'react'
import { listLocal, listLog, syncAll } from '../offline'
import { api } from '../api'
import { useOnline } from '../App'
export default function SyncCentre() {
  const [reqs, setR] = useState<any[]>([]); const [log, setL] = useState<any[]>([]); const [srv, setS] = useState<any>(null); const on = useOnline(); const [msg, setM] = useState('')
  const load = async () => { setR(await listLocal()); setL((await listLog()).reverse()); api('/sync/status').then(setS).catch(() => setS(null)) }
  useEffect(() => { load() }, [on])
  const retry = async () => { const n = await syncAll(); setM(n ? `${n} request(s) acknowledged by server` : 'Nothing synced (offline, empty queue or server error)'); load() }
  const pend = reqs.filter(r => r.sync !== 'synced')
  return <div className="space-y-4"><h1 className="text-2xl font-bold text-navy-900">Offline & Synchronisation Centre</h1>
    <div className="grid gap-3 md:grid-cols-3"><div className="card"><p className="text-xs text-slate-500">Network</p><p className="text-xl font-bold">{on ? 'Online' : 'Offline'}</p></div><div className="card"><p className="text-xs text-slate-500">Pending (saved locally, not sent)</p><p className="text-xl font-bold text-orange-600">{pend.length}</p></div>
      <div className="card"><p className="text-xs text-slate-500">Last successful sync</p><p className="text-sm font-bold">{localStorage.getItem('ashraya_last_sync') ? new Date(localStorage.getItem('ashraya_last_sync')!).toLocaleString() : 'Never'}</p><p className="text-xs">Server: {srv ? `${srv.synced_total} synced total` : 'unreachable'}</p></div></div>
    <button className="btn" onClick={retry}>Retry now</button> {msg && <span className="text-sm">{msg}</span>}
    <p className="text-xs text-slate-500">SMS fallback is not enabled: it needs a real SMS gateway or a device SMS workflow configured by your team.</p>
    <div className="card overflow-x-auto"><h3 className="mb-2 font-bold">Local request queue (IndexedDB)</h3><table className="w-full"><thead><tr>{['Request ID', 'Village', 'Category', 'Saved', 'State'].map(h => <th key={h} className="th">{h}</th>)}</tr></thead><tbody>{reqs.map(r => <tr key={r.request_uid}><td className="td">{r.request_uid}</td><td className="td">{r.village_text}</td><td className="td">{r.category}</td><td className="td text-xs">{new Date(r.saved_at).toLocaleString()}</td>
      <td className={`td font-semibold ${r.sync === 'synced' ? 'text-green-600' : 'text-orange-600'}`}>{r.sync === 'synced' ? 'Server acknowledged' : 'Saved Locally — Not Yet Sent'}</td></tr>)}</tbody></table></div>
    <div className="card"><h3 className="mb-2 font-bold">Synchronisation history</h3>{log.length ? <ul className="text-sm">{log.map((l, i) => <li key={i}>{new Date(l.at).toLocaleString()} · {l.uid} · {l.result}</li>)}</ul> : <p className="text-sm text-slate-500">No sync activity yet.</p>}</div></div>
}

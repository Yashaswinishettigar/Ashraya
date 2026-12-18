import { useEffect, useState, useCallback } from 'react'
import { MapContainer, TileLayer, CircleMarker, Popup } from 'react-leaflet'
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, PieChart, Pie, Cell, LineChart, Line, Legend } from 'recharts'
import { api } from '../api'
import { useAuth } from '../App'
export const useData = (path: string) => { const [d, setD] = useState<any>(null); const [e, setE] = useState(''); const load = useCallback(() => api(path).then(setD).catch(x => setE(x.message)), [path]); useEffect(() => { load() }, [load]); return { d, e, load } }
const COL = ['#10223f', '#22c55e', '#f97316', '#dc2626', '#3b82f6', '#a855f7']
const Card = ({ t, v, c = '' }: any) => <div className="card"><p className="text-xs text-slate-500">{t}</p><p className={`text-2xl font-extrabold ${c}`}>{v}</p></div>
const Box = ({ t, children }: any) => <div className="card"><h3 className="mb-2 text-sm font-bold">{t}</h3><div className="h-56">{children}</div></div>

export function Dashboard() {
  const { d, e } = useData('/dashboard'); const { d: map } = useData('/map'); const { d: reqs, load } = useData('/requests'); const { user } = useAuth()
  const [q, setQ] = useState(''); const [cat, setCat] = useState(''); const [urg, setUrg] = useState(''); const [sort, setSort] = useState('id')
  const verify = async (id: number) => { try { await api(`/requests/${id}/verify`, { method: 'POST', body: {} }); load() } catch (x: any) { alert(x.message) } }
  if (e) return <p className="text-red-600">{e}</p>; if (!d) return <p>Loading…</p>
  const c = d.cards; const rows = (reqs || []).filter((r: any) => (!cat || r.category === cat) && (!urg || r.urgency === urg) && (JSON.stringify(r).toLowerCase().includes(q.toLowerCase()))).sort((a: any, b: any) => (b[sort] > a[sort] ? 1 : -1))
  return <div className="space-y-4"><h1 className="text-2xl font-bold text-navy-900">Operations Dashboard</h1><p className="rounded-lg bg-orange-50 p-2 text-xs text-orange-700">{d.demo_data_notice}</p>
    <div className="grid grid-cols-2 gap-3 md:grid-cols-4"><Card t="Disaster events" v={c.events} /><Card t="Emergency requests" v={c.requests} /><Card t="Verified" v={c.verified} c="text-green-600" /><Card t="Critical" v={c.critical} c="text-red-600" />
      <Card t="Available supplies" v={c.available_supply} /><Card t="Outstanding needs" v={c.outstanding_needs} c="text-orange-600" /><Card t="Pending deliveries" v={c.pending_deliveries} /><Card t="Villages needing follow-up" v={c.villages_followup} c="text-orange-600" /></div>
    <div className="card h-80 overflow-hidden p-0">{map && <MapContainer center={[12.3, 76.65]} zoom={11} className="h-full w-full"><TileLayer attribution="© OpenStreetMap contributors" url="https://tile.openstreetmap.org/{z}/{x}/{y}.png" />
      {map.villages.map((v: any) => <CircleMarker key={'v' + v.id} center={[v.lat, v.lng]} radius={10} pathOptions={{ color: v.blocked ? '#dc2626' : v.remaining > 0 ? '#f97316' : '#22c55e' }}><Popup><b>{v.name}</b><br />Remaining need: {v.remaining}<br />{v.blocked ? 'Road blocked' : ''}</Popup></CircleMarker>)}
      {map.centres.map((v: any) => <CircleMarker key={'c' + v.id} center={[v.lat, v.lng]} radius={7} pathOptions={{ color: '#10223f', fillOpacity: 1 }}><Popup>Relief centre: {v.name}</Popup></CircleMarker>)}</MapContainer>}</div>
    <p className="text-xs text-slate-500">Map: orange = unmet need, green = met, red = road blocked, navy = relief centre.</p>
    <div className="grid gap-3 md:grid-cols-2">
      <Box t="Requests by category"><ResponsiveContainer><BarChart data={d.by_category}><XAxis dataKey="name" /><YAxis allowDecimals={false} /><Tooltip /><Bar dataKey="value" fill="#10223f" /></BarChart></ResponsiveContainer></Box>
      <Box t="Urgency distribution"><ResponsiveContainer><PieChart><Pie data={d.by_urgency} dataKey="value" nameKey="name" label>{d.by_urgency.map((_: any, i: number) => <Cell key={i} fill={COL[i % 6]} />)}</Pie><Tooltip /><Legend /></PieChart></ResponsiveContainer></Box>
      <Box t="Village-wise outstanding needs"><ResponsiveContainer><BarChart data={d.outstanding_by_village}><XAxis dataKey="name" /><YAxis /><Tooltip /><Legend /><Bar dataKey="confirmed" stackId="a" fill="#22c55e" /><Bar dataKey="remaining" stackId="a" fill="#f97316" /></BarChart></ResponsiveContainer></Box>
      <Box t="Supply availability"><ResponsiveContainer><BarChart data={d.supply}><XAxis dataKey="name" /><YAxis /><Tooltip /><Legend /><Bar dataKey="available" fill="#22c55e" /><Bar dataKey="reserved" fill="#3b82f6" /></BarChart></ResponsiveContainer></Box>
      <Box t="Delivery completion"><ResponsiveContainer><BarChart data={d.delivery_status}><XAxis dataKey="name" /><YAxis allowDecimals={false} /><Tooltip /><Bar dataKey="value" fill="#3b82f6" /></BarChart></ResponsiveContainer></Box>
      <Box t="Unresolved need trend"><ResponsiveContainer><LineChart data={d.need_trend}><XAxis dataKey="at" hide /><YAxis /><Tooltip /><Line dataKey="remaining" stroke="#dc2626" /></LineChart></ResponsiveContainer></Box></div>
    <div className="card"><div className="mb-2 flex flex-wrap gap-2"><input className="inp max-w-xs" placeholder="Search…" value={q} onChange={e => setQ(e.target.value)} />
      <select className="inp max-w-[10rem]" value={cat} onChange={e => setCat(e.target.value)}><option value="">All categories</option>{['water', 'food', 'medicine', 'rescue', 'shelter', 'medical', 'other'].map(x => <option key={x}>{x}</option>)}</select>
      <select className="inp max-w-[10rem]" value={urg} onChange={e => setUrg(e.target.value)}><option value="">All urgency</option>{['low', 'medium', 'high', 'critical'].map(x => <option key={x}>{x}</option>)}</select>
      <select className="inp max-w-[10rem]" value={sort} onChange={e => setSort(e.target.value)}><option value="id">Newest</option><option value="urgency">Urgency</option><option value="status">Status</option></select></div>
      <div className="overflow-x-auto"><table className="w-full"><thead><tr>{['ID', 'Village', 'Category', 'Urgency', 'People', 'Status', ''].map(h => <th key={h} className="th">{h}</th>)}</tr></thead><tbody>{rows.map((r: any) => <tr key={r.id}><td className="td">{r.request_uid}</td><td className="td">{r.village}</td><td className="td">{r.category}</td>
        <td className={`td font-semibold ${r.urgency === 'critical' ? 'text-red-600' : ''}`}>{r.urgency}{r.life_threat ? ' ⚠' : ''}</td><td className="td">{r.people}</td><td className="td">{r.status}</td>
        <td className="td">{!r.verified && r.status !== 'Duplicate' && ['field_worker', 'coordinator', 'admin'].includes(user.role) && <button className="btn2" onClick={() => verify(r.id)}>Verify</button>}</td></tr>)}</tbody></table></div></div></div>
}

export function Inventory() {
  const { d, load } = useData('/inventory'); const { d: low } = useData('/inventory/low-stock'); const { user } = useAuth(); const can = ['inventory', 'admin'].includes(user.role)
  const [f, setF] = useState<any>({ resource: 'water', name: '', category: '', available: 0, unit: 'units', reorder_level: 20, centre_id: 1 }); const [err, setErr] = useState('')
  const act = async (fn: any) => { setErr(''); try { await fn(); load() } catch (e: any) { setErr(e.message) } }
  return <div className="space-y-4"><h1 className="text-2xl font-bold text-navy-900">Inventory</h1>{err && <p className="text-sm text-red-600">{err}</p>}
    {low?.length > 0 && <div className="rounded-xl bg-orange-50 p-3 text-sm text-orange-800">Low stock: {low.map((i: any) => `${i.name} @ ${i.centre} (${i.available - i.reserved} free)`).join('; ')}</div>}
    <div className="card overflow-x-auto"><table className="w-full"><thead><tr>{['ID', 'Resource', 'Category', 'Available', 'Reserved', 'Unit', 'Centre', 'Updated', ''].map(h => <th key={h} className="th">{h}</th>)}</tr></thead><tbody>{(d || []).map((i: any) => <tr key={i.id}>
      <td className="td">{i.resource.toUpperCase()}-{i.id}</td><td className="td">{i.name}</td><td className="td">{i.category}</td><td className="td font-semibold">{i.available}</td><td className="td">{i.reserved}</td><td className="td">{i.unit}</td><td className="td">{i.centre}</td><td className="td text-xs">{new Date(i.updated_at).toLocaleString()}</td>
      <td className="td whitespace-nowrap">{can && <><button className="btn2" onClick={() => { const n = prompt('Incoming quantity'); n && act(() => api('/inventory/' + i.id, { method: 'PUT', body: { delta: +n } })) }}>+ In</button> <button className="btn2" onClick={() => { const n = prompt('Outgoing quantity'); n && act(() => api('/inventory/' + i.id, { method: 'PUT', body: { delta: -n } })) }}>− Out</button> {user.role === 'admin' && <button className="btn2" onClick={() => confirm('Delete record?') && act(() => api('/inventory/' + i.id, { method: 'DELETE' }))}>Delete</button>}</>}</td></tr>)}</tbody></table></div>
    {can && <div className="card grid gap-2 md:grid-cols-4"><h3 className="font-bold md:col-span-4">Add supply</h3>
      {[['resource', 'Resource code (water, food…)'], ['name', 'Name'], ['category', 'Category'], ['unit', 'Unit']].map(([k, l]) => <div key={k}><label className="lbl">{l}</label><input className="inp" value={f[k]} onChange={e => setF({ ...f, [k]: e.target.value })} /></div>)}
      {[['available', 'Quantity'], ['reorder_level', 'Low-stock level'], ['centre_id', 'Centre ID']].map(([k, l]) => <div key={k}><label className="lbl">{l}</label><input type="number" className="inp" value={f[k]} onChange={e => setF({ ...f, [k]: +e.target.value })} /></div>)}
      <button className="btn self-end" onClick={() => act(() => api('/inventory', { method: 'POST', body: f }))}>Add</button></div>}</div>
}

export function Deliveries() {
  const { d, load } = useData('/deliveries'); const [err, setErr] = useState('')
  const act = async (fn: any) => { setErr(''); try { await fn(); load() } catch (e: any) { setErr(e.message) } }
  const st = (id: number, status: string) => act(() => api(`/deliveries/${id}/status`, { method: 'POST', body: { status } }))
  const confirmD = (x: any) => { const n = prompt(`Quantity actually received (dispatched ${x.qty})`, String(x.qty)); n !== null && act(() => api(`/deliveries/${x.id}/confirm`, { method: 'POST', body: { delivered_qty: +n } })) }
  return <div className="space-y-4"><h1 className="text-2xl font-bold text-navy-900">Delivery Tracking</h1><p className="text-sm text-slate-500">Needs only fall when a delivery is <b>confirmed</b>, never when it is merely dispatched.</p>{err && <p className="text-red-600">{err}</p>}
    <div className="card overflow-x-auto"><table className="w-full"><thead><tr>{['#', 'Village', 'From', 'Resource', 'Qty', 'Received', 'Status', 'Actions'].map(h => <th key={h} className="th">{h}</th>)}</tr></thead><tbody>{(d || []).map((x: any) => <tr key={x.id}><td className="td">{x.id}</td><td className="td">{x.village}</td><td className="td">{x.centre}</td><td className="td">{x.resource}</td><td className="td">{x.qty}</td><td className="td">{x.delivered_qty}</td>
      <td className={`td font-semibold ${x.status === 'Failed' ? 'text-red-600' : x.status === 'Confirmed' ? 'text-green-600' : ''}`}>{x.status}</td><td className="td whitespace-nowrap space-x-1">
        {['Approved', 'Pending'].includes(x.status) && <button className="btn2" onClick={() => st(x.id, 'Dispatched')}>Dispatch</button>}{x.status === 'Dispatched' && <button className="btn2" onClick={() => st(x.id, 'In Transit')}>In transit</button>}
        {['Dispatched', 'In Transit'].includes(x.status) && <><button className="btn2" onClick={() => confirmD(x)}>Confirm receipt</button><button className="btn2" onClick={() => st(x.id, 'Failed')}>Failed</button></>}</td></tr>)}</tbody></table></div></div>
}

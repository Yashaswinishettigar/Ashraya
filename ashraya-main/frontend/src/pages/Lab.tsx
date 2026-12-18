import { useState } from 'react'
import { BarChart, Bar, XAxis, YAxis, Tooltip, Legend, ResponsiveContainer, LineChart, Line } from 'recharts'
import { api } from '../api'
import { useAuth } from '../App'
import { useData } from './Ops'

const TABS = ['A. Continuity Ledger', 'B. Conflict Impact', 'C. Silent Villages', 'D. Decision Regret', 'E. Allocation Comparison']
const Note = ({ children }: any) => <p className="rounded-lg bg-blue-50 p-2 text-xs text-blue-800">{children}</p>

function Ledger() {
  const { d: needs } = useData('/continuity/needs'); const { d: hist } = useData('/continuity/history')
  const chart: any[] = []; (hist || []).forEach((h: any) => { let row = chart.find(r => r.at === h.at.slice(0, 13)); if (!row) chart.push(row = { at: h.at.slice(0, 13) }); row[h.village] = h.remaining })
  const villages = [...new Set((hist || []).map((h: any) => h.village))] as string[]
  return <div className="space-y-4"><Note>Remaining Need = max(0, verified requirement − confirmed assistance). Dispatched-but-unconfirmed deliveries are not counted. History is append-only.</Note>
    <div className="card overflow-x-auto"><h3 className="mb-2 font-bold">Outstanding needs ranking</h3><table className="w-full"><thead><tr>{['#', 'Village', 'Resource', 'Requirement', 'Confirmed', 'Remaining', 'Waiting (h)', 'Flag'].map(h => <th key={h} className="th">{h}</th>)}</tr></thead><tbody>{(needs || []).map((n: any) => <tr key={n.location_id + n.resource}><td className="td">{n.rank}</td><td className="td">{n.village}</td><td className="td">{n.resource}</td><td className="td">{n.requirement}</td><td className="td text-green-600">{n.confirmed}</td><td className="td font-bold text-orange-600">{n.remaining}</td><td className="td">{n.wait_hours}</td><td className="td text-xs text-red-600">{n.repeatedly_underserved ? 'Repeatedly underserved' : ''}</td></tr>)}</tbody></table></div>
    <div className="card h-64"><h3 className="mb-2 font-bold">Historical shortage (remaining units over time)</h3><ResponsiveContainer><LineChart data={chart}><XAxis dataKey="at" /><YAxis /><Tooltip /><Legend />{villages.map((v, i) => <Line key={v} dataKey={v} connectNulls stroke={['#dc2626', '#f97316', '#3b82f6'][i % 3]} />)}</LineChart></ResponsiveContainer></div>
    <div className="card overflow-x-auto"><h3 className="mb-2 font-bold">Change history / delivery history</h3><table className="w-full"><thead><tr>{['When', 'Village', 'Req.', 'Confirmed', 'Remaining', 'Reason'].map(h => <th key={h} className="th">{h}</th>)}</tr></thead><tbody>{(hist || []).slice().reverse().map((h: any) => <tr key={h.id}><td className="td text-xs">{new Date(h.at).toLocaleString()}</td><td className="td">{h.village}</td><td className="td">{h.requirement}</td><td className="td">{h.confirmed}</td><td className="td">{h.remaining}</td><td className="td">{h.reason}</td></tr>)}</tbody></table></div></div>
}

function Conflicts() {
  const { d } = useData('/conflicts')
  return <div className="space-y-4"><Note>ASHRAYA never decides which report is correct. It shows which decisions depend on the disputed number so a human can verify the right thing first.</Note>
    {d && !d.length && <p>No conflicting reports.</p>}
    {(d || []).map((c: any) => <div key={c.centre_id} className="card space-y-2 border-l-4 border-l-orange-500"><div className="flex justify-between"><b>Centre #{c.centre_id} · {c.resource} · difference {c.difference} units</b><span className={`rounded-full px-2 text-xs font-bold ${c.priority === 'HIGH' ? 'bg-red-100 text-red-700' : 'bg-slate-100'}`}>Verification priority: {c.priority}</span></div>
      <table className="w-full"><thead><tr>{['Quantity', 'Reporter', 'Source', 'Time', 'Verified'].map(h => <th key={h} className="th">{h}</th>)}</tr></thead><tbody>{c.reports.map((r: any) => <tr key={r.id}><td className="td font-bold">{r.qty}</td><td className="td">{r.reporter}</td><td className="td">{r.source}</td><td className="td text-xs">{new Date(r.at).toLocaleString()}</td><td className="td">{r.verified ? 'Yes' : 'No'}</td></tr>)}</tbody></table>
      <p className="text-xs text-slate-500">Recorded stock: {c.recorded_stock}</p>
      <div className="grid gap-2 md:grid-cols-2">{[['If lower figure is true', c.allocation_if_low], ['If higher figure is true', c.allocation_if_high]].map(([t, p]: any) => <div key={t} className="rounded-xl bg-slate-50 p-2 text-sm"><b>{t}</b> (supply {p.supply}, unmet {p.unmet})<ul>{p.rows.map((r: any) => <li key={r.loc}>{r.name}: {r.alloc}/{r.need}</li>)}</ul></div>)}</div>
      <p className="text-sm"><b>Recommendation:</b> {c.recommendation}</p></div>)}</div>
}

function Silent() {
  const [h, setH] = useState(6); const { d, load } = useData(`/follow-ups?hours=${h}`); const { user } = useAuth(); const can = user.role === 'coordinator' || user.role === 'admin'
  const act = async (fn: any) => { try { await fn(); load() } catch (e: any) { alert(e.message) } }
  return <div className="space-y-4"><Note>Silence is not proof of an emergency and never marks a village safe or redirects supplies. Every alert shows its reason.</Note>
    <div className="flex items-center gap-2"><label className="lbl m-0">Silence threshold (hours)</label><input type="number" min={1} className="inp w-24" value={h} onChange={e => setH(+e.target.value || 1)} /></div>
    <div className="card"><h3 className="mb-2 font-bold">Flagged for reassessment</h3>{d && !d.silent.length && <p className="text-sm">None at this threshold.</p>}{(d?.silent || []).map((s: any) => <div key={s.location_id} className="mb-2 flex flex-wrap items-center justify-between gap-2 border-t pt-2"><div><b>{s.village}</b><p className="text-sm text-slate-600">{s.reason}</p></div>
      {can && <button className="btn2" onClick={() => act(() => api('/follow-ups', { method: 'POST', body: { location_id: s.location_id, reason: s.reason } }))}>Create follow-up</button>}</div>)}</div>
    <div className="card overflow-x-auto"><h3 className="mb-2 font-bold">Follow-up list</h3><table className="w-full"><thead><tr><th className="th">Village</th><th className="th">Status</th><th className="th">Notes</th><th className="th"></th></tr></thead><tbody>{(d?.records || []).map((f: any) => <tr key={f.id}><td className="td">{f.village}</td><td className="td">{f.status}</td><td className="td">{f.notes}</td><td className="td">
      <select className="inp" value={f.status} onChange={e => act(() => api('/follow-ups/' + f.id, { method: 'PUT', body: { status: e.target.value } }))}>{['Needs reassessment', 'Field worker assigned', 'Follow-up pending', 'Updated information received'].map(s => <option key={s}>{s}</option>)}</select></td></tr>)}</tbody></table></div></div>
}

function Regret() {
  const { d: locs } = useData('/continuity/locations'); const { d: inv } = useData('/inventory'); const [f, setF] = useState<any>({ type: 'supply_cut', strategy: 'balanced', pct: 20, location_id: 1, centre_id: 1, qty: 70 }); const [r, setR] = useState<any>(null); const [err, setErr] = useState('')
  const run = async () => { setErr(''); try { setR(await api('/simulation/run', { method: 'POST', body: f })) } catch (e: any) { setErr(e.message) } }
  const T = [['supply_cut', 'Reduce available supply'], ['demand_up', 'Increase demand in a village'], ['road_block', 'Mark a road as blocked'], ['capacity_cut', 'Reduce delivery capacity'], ['delay', 'Delayed delivery'], ['disputed_qty', 'Change disputed inventory quantity']]
  const Plan = ({ t, p }: any) => <div className="card flex-1"><b>{t}</b> <span className="text-xs text-slate-500">supply {p.supply} · unmet {p.unmet}</span><table className="w-full"><tbody>{p.rows.map((x: any) => <tr key={x.loc}><td className="td">{x.name}</td><td className="td">{x.alloc}/{x.need}</td><td className="td text-xs text-red-600">{x.note}</td></tr>)}</tbody></table></div>
  return <div className="space-y-4"><Note>Results are SIMULATIONS built on unverified assumptions, not real disaster outcomes. Nothing here changes inventory or dispatches supplies.</Note>
    <div className="card grid gap-2 md:grid-cols-4"><div><label className="lbl">Scenario</label><select className="inp" value={f.type} onChange={e => setF({ ...f, type: e.target.value })}>{T.map(t => <option key={t[0]} value={t[0]}>{t[1]}</option>)}</select></div>
      <div><label className="lbl">Strategy</label><select className="inp" value={f.strategy} onChange={e => setF({ ...f, strategy: e.target.value })}><option value="urgency">Urgency-first</option><option value="min_coverage">Minimum-coverage</option><option value="balanced">Balanced</option></select></div>
      {['supply_cut', 'demand_up', 'capacity_cut'].includes(f.type) && <div><label className="lbl">Percent</label><input type="number" className="inp" value={f.pct} onChange={e => setF({ ...f, pct: +e.target.value })} /></div>}
      {['demand_up', 'road_block', 'delay'].includes(f.type) && <div><label className="lbl">Village</label><select className="inp" value={f.location_id} onChange={e => setF({ ...f, location_id: +e.target.value })}>{(locs || []).map((l: any) => <option key={l.id} value={l.id}>{l.name}</option>)}</select></div>}
      {f.type === 'disputed_qty' && <><div><label className="lbl">Centre</label><select className="inp" value={f.centre_id} onChange={e => setF({ ...f, centre_id: +e.target.value })}>{[...new Set((inv || []).map((i: any) => i.centre_id))].map((c: any) => <option key={c}>{c}</option>)}</select></div><div><label className="lbl">Assumed stock</label><input type="number" className="inp" value={f.qty} onChange={e => setF({ ...f, qty: +e.target.value })} /></div></>}
      <button className="btn self-end justify-center" onClick={run}>Run simulation</button></div>{err && <p className="text-red-600">{err}</p>}
    {r && <><p className="text-xs font-bold text-orange-600">{r.label}</p><div className="flex flex-col gap-3 md:flex-row"><Plan t="Original plan" p={r.original} /><Plan t="Modified plan" p={r.modified} /></div>
      <div className="card"><b>Why the plan changed</b><p className="text-sm">{r.explanation}</p>{r.critical_unmet.length > 0 && <p className="mt-1 text-sm text-red-600">Critical unmet: {r.critical_unmet.map((c: any) => `${c.name} (${c.left} short)`).join(', ')}</p>}</div></>}</div>
}

function Compare() {
  const { user } = useAuth(); const [r, setR] = useState<any>(null); const [msg, setMsg] = useState(''); const can = user.role === 'coordinator' || user.role === 'admin'
  const run = async () => { setMsg(''); try { setR(await api('/allocations/simulate', { method: 'POST', body: { resource: 'water' } })) } catch (e: any) { setMsg(e.message) } }
  const approve = async (p: any) => { if (!confirm(`Approve the ${p.label} plan? This reserves real stock and creates deliveries.`)) return; try { const a = await api(`/allocations/${p.plan_id}/approve`, { method: 'POST' }); setMsg(`Approved. ${a.deliveries_created} deliveries created. ${a.note}`); setR(null) } catch (e: any) { setMsg(e.message) } }
  return <div className="space-y-4"><Note>Compares three strategies on current verified needs and unreserved stock. Life-threatening needs are protected from being displaced merely by longer waiting. Approval needs explicit human confirmation.</Note>
    <button className="btn" onClick={run}>Compare strategies (water)</button>{msg && <p className="text-sm font-semibold">{msg}</p>}
    {r && <><div className="card overflow-x-auto"><table className="w-full"><thead><tr>{['Strategy', 'Allocated', 'Remaining stock', 'Locations served', 'Critical addressed', 'Unmet verified demand', ''].map(h => <th key={h} className="th">{h}</th>)}</tr></thead><tbody>{r.plans.map((p: any) => <tr key={p.plan_id}><td className="td font-bold">{p.label}</td><td className="td">{p.allocated}</td><td className="td">{p.supply_left}</td><td className="td">{p.locations_served}</td><td className="td">{p.critical_addressed}/{p.critical_total}</td><td className="td">{p.unmet}</td><td className="td">{can && <button className="btn2" onClick={() => approve(p)}>Approve</button>}</td></tr>)}</tbody></table></div>
      <div className="card h-64"><ResponsiveContainer><BarChart data={r.plans.map((p: any) => ({ name: p.label, allocated: p.allocated, unmet: p.unmet, served: p.locations_served }))}><XAxis dataKey="name" /><YAxis /><Tooltip /><Legend /><Bar dataKey="allocated" fill="#22c55e" /><Bar dataKey="unmet" fill="#f97316" /><Bar dataKey="served" fill="#3b82f6" /></BarChart></ResponsiveContainer></div>
      <div className="grid gap-3 md:grid-cols-3">{r.plans.map((p: any) => <div key={p.plan_id} className="card"><b>{p.label}</b><p className="text-sm text-slate-600">{p.tradeoff}</p><ul className="mt-1 text-sm">{p.rows.map((x: any) => <li key={x.loc}>{x.name}: {x.alloc}/{x.need}{x.life ? ' ⚠ life-threatening' : ''}</li>)}</ul></div>)}</div></>}</div>
}

export default function Lab() {
  const [t, setT] = useState(0); const V = [Ledger, Conflicts, Silent, Regret, Compare][t]
  return <div className="space-y-4"><div><h1 className="text-2xl font-extrabold text-navy-900">ASHRAYA Relief Continuity Intelligence Lab</h1><p className="text-sm text-slate-500">Collect → Verify → Track gaps → Simulate → Approve → Confirm → Recalculate</p></div>
    <div className="flex flex-wrap gap-2">{TABS.map((n, i) => <button key={n} onClick={() => setT(i)} className={`rounded-xl px-3 py-2 text-sm font-semibold ${i === t ? 'bg-navy-800 text-white' : 'bg-white border'}`}>{n}</button>)}</div><V key={t} /></div>
}

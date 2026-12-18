import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Siren, Search, Droplets, Phone, MapPin } from 'lucide-react'
import { Logo, Online, useAuth } from '../App'
import { api } from '../api'
import { submitRequest, newUid } from '../offline'

const STEPS = ['Collect needs', 'Verify information', 'Track unresolved gaps', 'Simulate decisions', 'Approve allocations', 'Confirm deliveries', 'Recalculate remaining needs']
export function Home() {
  const [uid, setUid] = useState(''); const [st, setSt] = useState<any>(null); const [err, setErr] = useState('')
  const track = async () => { setErr(''); setSt(null); try { setSt(await api('/requests/' + uid.trim())) } catch (e: any) { setErr(e.message) } }
  return <div>
    <header className="flex flex-wrap items-center justify-between gap-2 bg-navy-900 px-6 py-4 text-white"><Logo dark />
      <nav className="flex flex-wrap items-center gap-4 text-sm"><a href="#about">About</a><a href="#how">How it works</a><a href="#safety">Safety</a><a href="#contact">Contact</a><Online /><Link to="/login" className="rounded-lg border border-white/30 px-3 py-1">Login</Link><Link to="/register" className="rounded-lg bg-green-500 px-3 py-1 font-semibold text-navy-900">Register</Link></nav></header>
    <section className="bg-gradient-to-b from-navy-900 to-navy-800 px-6 py-16 text-center text-white">
      <h1 className="text-4xl font-extrabold tracking-wide md:text-6xl">ASHRAYA</h1><p className="mt-3 text-xl text-green-400">Make Every Relief Decision Count.</p>
      <p className="mx-auto mt-4 max-w-2xl text-slate-300">Disaster-relief coordination and decision support: unresolved needs are remembered, conflicting information is flagged and allocation plans are compared before supplies move.</p>
      <Link to="/emergency" className="mt-8 inline-flex items-center gap-2 rounded-2xl bg-red-600 px-8 py-4 text-lg font-bold hover:bg-red-700"><Siren /> Report an Emergency</Link>
      <div className="mx-auto mt-8 max-w-md rounded-2xl bg-white p-4 text-left text-slate-800"><label className="lbl">Check Request Status</label><div className="flex gap-2"><input className="inp" placeholder="Request ID e.g. REQ-AB12CD34EF" value={uid} onChange={e => setUid(e.target.value)} /><button className="btn" onClick={track}><Search size={16} />Check</button></div>
        {st && <p className="mt-2 text-sm">Status: <b>{st.status}</b> · {st.category} · {st.urgency}</p>}{err && <p className="mt-2 text-sm text-red-600">{err} (A request saved only on your device will not be found here until it syncs.)</p>}</div></section>
    <section className="mx-auto grid max-w-5xl gap-4 p-6 md:grid-cols-3" id="safety">
      <div className="card border-l-4 border-l-orange-500"><b>Alert (simulated)</b><p className="text-sm">Fictional riverbank flood scenario for demonstration. No real disaster data is shown.</p></div>
      <div className="card"><b>Safety information</b><p className="text-sm">Move to higher ground, avoid floodwater, boil or treat drinking water, keep emergency numbers handy.</p></div>
      <div className="card"><b>Languages</b><p className="text-sm">Interface currently in English. Language packs (Kannada, Hindi, Tamil, Telugu) are planned; not yet translated.</p></div></section>
    <section id="about" className="mx-auto max-w-5xl p-6"><h2 className="text-2xl font-bold text-navy-900">About ASHRAYA</h2><p className="mt-2 text-slate-600">ASHRAYA addresses five gaps: needs left unresolved across days, conflicting information, villages that go silent, allocation decisions that break when conditions change, and poor connectivity. Its Relief Continuity Intelligence combines a persistent needs ledger, impact-aware conflict checks and side-by-side allocation plans. These ideas are established individually; the contribution is the integrated workflow.</p></section>
    <section id="how" className="mx-auto max-w-5xl p-6"><h2 className="mb-3 text-2xl font-bold text-navy-900">How it works</h2><ol className="grid gap-3 md:grid-cols-4">{STEPS.map((s, i) => <li key={s} className="card"><span className="text-xs font-bold text-green-600">STEP {i + 1}</span><p className="font-semibold">{s}</p></li>)}</ol></section>
    <footer id="contact" className="bg-navy-900 p-6 text-center text-sm text-slate-300">ASHRAYA — Make Every Relief Decision Count. · Contact: set your team email here · University ideathon prototype</footer></div>
}

const CATS = [['water', 'Drinking water'], ['food', 'Food'], ['medicine', 'Medicines'], ['rescue', 'Rescue assistance'], ['shelter', 'Temporary shelter'], ['medical', 'Medical assistance'], ['other', 'Other essential requirements']]
export function RequestPage({ embedded = false }: any) {
  const [f, setF] = useState<any>({ requester_name: '', phone: '', village_text: '', category: 'water', people: 1, quantity: 0, urgency: 'medium', description: '', life_threat: false })
  const [res, setRes] = useState<any>(null); const [err, setErr] = useState(''); const set = (k: string, v: any) => setF({ ...f, [k]: v })
  const gps = () => navigator.geolocation?.getCurrentPosition(p => setF({ ...f, lat: +p.coords.latitude.toFixed(5), lng: +p.coords.longitude.toFixed(5) }), () => setErr('GPS permission denied; type your village instead.'))
  const submit = async (e: any) => { e.preventDefault(); setErr(''); if (f.requester_name.trim().length < 2 || !f.village_text.trim() || f.people < 1) return setErr('Name, village and number of people are required.')
    const payload = { ...f, people: +f.people, quantity: +f.quantity, request_uid: newUid() }; const r = await submitRequest(payload); setRes({ ...r, uid: payload.request_uid }) }
  const body = <div className="mx-auto max-w-2xl">
    <h1 className="mb-1 text-2xl font-bold text-navy-900">Report an Emergency</h1><p className="mb-4 text-sm text-slate-500">If life is in immediate danger, call your local emergency number first.</p>
    {res ? <div className={`card border-l-4 ${res.sent ? 'border-l-green-500' : 'border-l-orange-500'}`}>
      <p className="text-lg font-bold">{res.sent ? 'Submitted — received by the relief team server' : 'Saved Locally — Not Yet Sent'}</p>
      <p className="mt-1 text-sm">Request ID: <b>{res.uid}</b></p>
      <p className="mt-1 text-sm text-slate-600">{res.sent ? 'Status: Received. Use "Check Request Status" on the home page with this ID.' : 'Your request is stored on this device only. It has NOT reached the relief team. It will be sent automatically when internet returns (or use the Offline & Sync page / retry).'}</p>
      <button className="btn mt-3" onClick={() => setRes(null)}>Submit another</button></div> :
    <form onSubmit={submit} className="card grid gap-3 md:grid-cols-2">
      <div><label className="lbl">Your name *</label><input className="inp" value={f.requester_name} onChange={e => set('requester_name', e.target.value)} /></div>
      <div><label className="lbl">Contact number</label><input className="inp" inputMode="tel" value={f.phone} onChange={e => set('phone', e.target.value)} /></div>
      <div><label className="lbl">Village / location *</label><input className="inp" value={f.village_text} onChange={e => set('village_text', e.target.value)} /></div>
      <div><label className="lbl">GPS</label><button type="button" className="btn2" onClick={gps}><MapPin size={14} />{f.lat ? `${f.lat}, ${f.lng}` : 'Use my location'}</button></div>
      <div><label className="lbl">Category *</label><select className="inp" value={f.category} onChange={e => set('category', e.target.value)}>{CATS.map(c => <option key={c[0]} value={c[0]}>{c[1]}</option>)}</select></div>
      <div><label className="lbl">People affected *</label><input type="number" min={1} className="inp" value={f.people} onChange={e => set('people', e.target.value)} /></div>
      <div><label className="lbl">Quantity needed (units)</label><input type="number" min={0} className="inp" value={f.quantity} onChange={e => set('quantity', e.target.value)} /></div>
      <div><label className="lbl">Urgency *</label><select className="inp" value={f.urgency} onChange={e => set('urgency', e.target.value)}>{['low', 'medium', 'high', 'critical'].map(u => <option key={u}>{u}</option>)}</select></div>
      <label className="flex items-center gap-2 text-sm md:col-span-2"><input type="checkbox" checked={f.life_threat} onChange={e => set('life_threat', e.target.checked)} /> Someone's life is in immediate danger</label>
      <div className="md:col-span-2"><label className="lbl">Description</label><textarea className="inp" rows={3} value={f.description} onChange={e => set('description', e.target.value)} /></div>
      {err && <p className="text-sm text-red-600 md:col-span-2">{err}</p>}<button className="btn md:col-span-2 justify-center">Submit request</button></form>}</div>
  return embedded ? body : <div className="p-4"><Link to="/" className="mb-4 block"><Logo /></Link>{body}</div>
}

export function Auth({ login, register = false }: any) {
  const [f, setF] = useState<any>({ email: '', password: '', name: '' }); const [err, setErr] = useState('')
  const go = async (e: any) => { e.preventDefault(); setErr(''); try { if (register) await api('/auth/register', { method: 'POST', body: f }); const r = await api('/auth/login', { method: 'POST', body: { email: f.email, password: f.password } }); login(r.token, r.user) } catch (x: any) { setErr(x.message) } }
  return <div className="mx-auto mt-10 max-w-sm p-4"><Link to="/"><Logo /></Link><form onSubmit={go} className="card mt-4 space-y-3"><h1 className="text-lg font-bold">{register ? 'Create account' : 'Login'}</h1>
    {register && <div><label className="lbl">Name</label><input className="inp" value={f.name} onChange={e => setF({ ...f, name: e.target.value })} /></div>}
    <div><label className="lbl">Email</label><input className="inp" type="email" value={f.email} onChange={e => setF({ ...f, email: e.target.value })} /></div>
    <div><label className="lbl">Password (min 8)</label><input className="inp" type="password" value={f.password} onChange={e => setF({ ...f, password: e.target.value })} /></div>
    {register && <p className="text-sm text-slate-600">Create an account to report and track relief requests.</p>}
    {err && <p className="text-sm text-red-600">{err}</p>}<button className="btn w-full justify-center">{register ? 'Register' : 'Login'}</button>
    <p className="text-center text-xs">{register ? <Link to="/login">Have an account? Login</Link> : <Link to="/register">New here? Register</Link>}</p></form></div>
}

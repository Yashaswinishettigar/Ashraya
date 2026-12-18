import { useEffect, useState, createContext, useContext } from 'react'
import { Routes, Route, Link, NavLink, Navigate, useNavigate } from 'react-router-dom'
import { Shield, Menu, Wifi, WifiOff, LogOut } from 'lucide-react'
import { api, tok } from './api'
import { syncAll } from './offline'
import { Home, RequestPage, Auth } from './pages/Public'
import { Dashboard, Inventory, Deliveries } from './pages/Ops'
import Lab from './pages/Lab'
import SyncCentre from './pages/Sync'

export const Ctx = createContext<any>(null); export const useAuth = () => useContext(Ctx)
export const Logo = ({ dark = false }) => <span className="flex items-center gap-2"><Shield className="h-7 w-7 text-green-500" /><span className={`text-xl font-extrabold tracking-widest ${dark ? 'text-white' : 'text-navy-900'}`}>ASHRAYA</span></span>
export function useOnline() { const [o, s] = useState(navigator.onLine); useEffect(() => { const a = () => s(true), b = () => s(false); addEventListener('online', a); addEventListener('offline', b); return () => { removeEventListener('online', a); removeEventListener('offline', b) } }, []); return o }
export const Online = () => { const o = useOnline(); return <span className={`inline-flex items-center gap-1 rounded-full px-2 py-1 text-xs font-semibold ${o ? 'bg-green-100 text-green-700' : 'bg-orange-100 text-orange-700'}`}>{o ? <Wifi size={14} /> : <WifiOff size={14} />}{o ? 'Online' : 'Offline'}</span> }

const NAV: [string, string, string[]][] = [['/dashboard', 'Dashboard', ['field_worker', 'coordinator', 'inventory', 'admin']], ['/inventory', 'Inventory', ['inventory', 'coordinator', 'admin', 'field_worker']],
  ['/lab', 'RCI Lab', ['coordinator', 'field_worker', 'inventory', 'admin']], ['/deliveries', 'Deliveries', ['coordinator', 'inventory', 'field_worker', 'admin']], ['/sync', 'Offline & Sync', ['affected', 'field_worker', 'coordinator', 'inventory', 'admin']], ['/request', 'Report Emergency', ['affected', 'field_worker', 'coordinator', 'inventory', 'admin']]]

function Shell({ children }: any) {
  const { user, logout } = useAuth(); const [open, setOpen] = useState(false)
  return <div className="min-h-screen md:flex">
    <aside className={`${open ? 'block' : 'hidden'} md:block w-full md:w-60 shrink-0 bg-navy-900 p-4 text-slate-200 md:min-h-screen`}>
      <Link to="/"><Logo dark /></Link><p className="mt-1 text-[11px] text-slate-400">Make Every Relief Decision Count.</p>
      <nav className="mt-6 space-y-1">{NAV.filter(n => n[2].includes(user.role)).map(n => <NavLink key={n[0]} to={n[0]} onClick={() => setOpen(false)} className={({ isActive }) => `block rounded-lg px-3 py-2 text-sm ${isActive ? 'bg-navy-700 text-white' : 'hover:bg-navy-800'}`}>{n[1]}</NavLink>)}</nav>
      <button onClick={logout} className="mt-8 flex items-center gap-2 text-sm text-slate-400 hover:text-white"><LogOut size={16} /> Log out ({user.role})</button>
    </aside>
    <main className="flex-1 p-4 md:p-6"><div className="mb-4 flex items-center justify-between"><button className="md:hidden" onClick={() => setOpen(!open)}><Menu /></button><span className="text-sm text-slate-500">{user.name}</span><Online /></div>{children}</main></div>
}
function Guard({ roles, children }: any) { const { user } = useAuth(); if (!user) return <Navigate to="/login" />; if (roles && !roles.includes(user.role) && user.role !== 'admin') return <div className="p-8">Your role cannot open this page.</div>; return <Shell>{children}</Shell> }

export default function App() {
  const [user, setUser] = useState<any>(null); const [ready, setReady] = useState(false); const nav = useNavigate()
  useEffect(() => { (tok() ? api('/auth/me').then(setUser).catch(() => localStorage.removeItem('ashraya_token')) : Promise.resolve()).finally(() => setReady(true)) }, [])
  useEffect(() => { const f = () => syncAll(); addEventListener('online', f); navigator.serviceWorker?.addEventListener('message', f); f(); return () => removeEventListener('online', f) }, [])
  const login = (t: string, u: any) => { localStorage.setItem('ashraya_token', t); setUser(u); nav(u.role === 'affected' ? '/request' : '/dashboard') }
  const logout = async () => { await api('/auth/logout', { method: 'POST' }).catch(() => {}); localStorage.removeItem('ashraya_token'); setUser(null); nav('/') }
  if (!ready) return null
  const G = (roles: any, el: any) => <Guard roles={roles}>{el}</Guard>
  return <Ctx.Provider value={{ user, login, logout }}><Routes>
    <Route path="/" element={<Home />} /><Route path="/login" element={<Auth login={login} />} /><Route path="/register" element={<Auth login={login} register />} />
    <Route path="/emergency" element={<RequestPage />} />
    <Route path="/request" element={G(null, <RequestPage embedded />)} /><Route path="/dashboard" element={G(['field_worker', 'coordinator', 'inventory'], <Dashboard />)} />
    <Route path="/inventory" element={G(['inventory', 'coordinator', 'field_worker'], <Inventory />)} /><Route path="/lab" element={G(['coordinator', 'field_worker', 'inventory'], <Lab />)} />
    <Route path="/deliveries" element={G(['coordinator', 'inventory', 'field_worker'], <Deliveries />)} /><Route path="/sync" element={G(null, <SyncCentre />)} />
  </Routes></Ctx.Provider>
}

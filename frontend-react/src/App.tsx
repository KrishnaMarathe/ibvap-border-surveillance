import { Activity, Bell, Camera, CheckCheck, ChevronRight, CircleMinus, ClipboardList, FileCheck2, FileText, HeartPulse, LayoutDashboard, Map, Moon, Radio, Settings, Shield, ShieldCheck, Sun, Users, CarFront, X } from "lucide-react";
import { BrowserRouter, Link, Navigate, NavLink, Outlet, Route, Routes, useLocation, useNavigate } from "react-router-dom";
import { useEffect, useMemo, useState, type ReactNode } from "react";
import { api, session } from "./lib/api";
import { AutomaticRiskAlarm } from "./components/AutomaticRiskAlarm";
import { Announcements } from "./pages/Announcements"; import { Alerts } from "./pages/Alerts"; import { BorderMap } from "./pages/BorderMap"; import { CameraSetup } from "./pages/CameraSetup"; import { CommandActivity } from "./pages/CommandActivity"; import { ForceHQOverview } from "./pages/ForceHQOverview"; import { Incidents } from "./pages/Incidents"; import { LiveCameras } from "./pages/LiveCameras"; import { ProfessionalLogin } from "./pages/ProfessionalLogin"; import { Registration } from "./pages/Registration"; import { Reports } from "./pages/Reports"; import { RoleManagement } from "./pages/RoleManagement"; import { Tracking } from "./pages/Tracking"; import { CameraHealth, DispatchCentre, EvidenceTrust, Intelligence, SecurityOversight } from "./pages/OperationalModules";
import { BopWorkspace } from "./pages/BopWorkspace";
import { AiPolicy } from "./pages/AiPolicy";
import { PrototypeLanding, PrototypePreview } from "./pages/PrototypeLanding";

const nav = [["/dashboard","Command Centre",LayoutDashboard],["/cameras","Live Video Analytics",Camera],["/alerts","Security Alerts",Bell],["/incidents","Incident Command",FileText],["/dispatch","Response & Dispatch",Radio],["/intelligence","Vehicle, ANPR & Person",CarFront],["/map","Border Intelligence Map",Map],["/health","Camera Health",HeartPulse],["/evidence","Evidence & Trust",FileCheck2],["/tracking","Object Tracking",Radio],["/activity","Command Activity",ClipboardList],["/setup","CCTV & AI Configuration",Settings],["/administration","Personnel & Governance",Users],["/announcements","Command Announcements",Bell],["/security","Cybersecurity & Integrations",ShieldCheck],["/ai-policy","AI Policy & Alert Rules",Settings],["/reports","Intelligence Reports",Activity]] as const;
const operationalPages = nav.filter(([path]) => path !== "/administration").map(([path]) => path);
type Role = "force-hq" | "frontier-hq" | "state-command" | "bop";
const rolePages: Record<Role, readonly string[]> = {
  "force-hq": ["/dashboard", "/dispatch", "/map", "/health", "/evidence", "/activity", "/administration", "/announcements", "/security", "/ai-policy", "/reports"],
  "frontier-hq": ["/dashboard", "/alerts", "/incidents", "/dispatch", "/map", "/health", "/evidence", "/activity", "/announcements", "/reports"],
  "state-command": operationalPages.filter(path => path !== "/administration" && path !== "/security" && path !== "/ai-policy"),
  "bop": ["/dashboard", "/cameras", "/setup", "/alerts", "/incidents", "/dispatch", "/intelligence", "/map", "/health", "/evidence", "/activity", "/announcements", "/reports"],
};
const pagesFor = (role?: string) => rolePages[role as Role] || rolePages.bop;
const roleNavLabels: Partial<Record<Role, Record<string, string>>> = {
  "frontier-hq": { "/dashboard":"Frontier Command Centre", "/alerts":"Escalated Alerts", "/incidents":"Frontier Incidents", "/dispatch":"Response Coordination", "/map":"Frontier Intelligence Map", "/health":"State & BOP Readiness", "/evidence":"Evidence Review", "/activity":"Frontier Command Activity", "/announcements":"Frontier Announcements", "/reports":"Frontier Intelligence Reports" },
  "state-command": { "/dashboard":"State Operations Centre", "/cameras":"BOP Live Monitoring", "/alerts":"State Security Alerts", "/incidents":"State Incident Command", "/dispatch":"Response & Dispatch", "/intelligence":"Vehicle & ANPR Intelligence", "/map":"State BOP Map", "/health":"BOP & Camera Health", "/evidence":"Evidence Review", "/tracking":"Cross-BOP Tracking", "/activity":"State Command Activity", "/setup":"Camera Configuration Review", "/announcements":"State Announcements", "/reports":"State Intelligence Reports" },
};
const labelFor = (role: string | undefined, path: string, fallback: string) => roleNavLabels[role as Role]?.[path] || fallback;
function ScrollToTop() { const { pathname } = useLocation(); useEffect(() => { window.scrollTo({ top: 0, left: 0, behavior: "auto" }); }, [pathname]); return null; }
const roleWorkspace: Record<Role, { eyebrow:string; title:string; description:string; focus:string }> = {
  "force-hq": { eyebrow:"NATIONAL INTELLIGENCE", title:"National Border Command Centre", description:"Review escalated threats, frontier readiness and national response intelligence without monitoring every routine camera feed.", focus:"Escalated critical incidents only" },
  "frontier-hq": { eyebrow:"FRONTIER OPERATIONS", title:"Frontier Operations Centre", description:"Coordinate high-risk activity across your assigned states, support State Command, and escalate serious threats to Force HQ.", focus:"Frontier-wide threat coordination" },
  "state-command": { eyebrow:"STATE SURVEILLANCE", title:"State Surveillance Command", description:"Manage state camera readiness, assign BOP response, and investigate active border incidents in your operational area.", focus:"State response and camera health" },
  "bop": { eyebrow:"BOP FIELD SURVEILLANCE", title:"BOP Field Surveillance", description:"Monitor assigned cameras, respond to local fence alerts, and record verified field action for your border post.", focus:"Local response and evidence" },
};
type RecordData = Record<string, unknown>;
const ids = (key:string) => new Set<string>(JSON.parse(localStorage.getItem(key) || "[]"));
const store = (key:string, values:Set<string>) => localStorage.setItem(key, JSON.stringify([...values]));
function Guard(){ return session() ? <><AutomaticRiskAlarm/><Outlet/></> : <Navigate to="/login" replace/>; }
function CommandHeader({ trailing }: { trailing?: ReactNode }) {
  const [light, setLight] = useState(() => localStorage.getItem("ssb-theme") !== "dark");
  const chooseTheme = (nextLight: boolean) => {
    setLight(nextLight);
    localStorage.setItem("ssb-theme", nextLight ? "light" : "dark");
    document.body.classList.toggle("light-theme", nextLight);
  };
  return <header className="command-topbar sticky top-0 z-30 w-full">
    <div className="command-topbar-inner mx-auto flex max-w-[1600px] items-center justify-between gap-4 px-4 py-3 sm:px-7">
      <Link to="/" className="command-brand min-w-0"><b>ABHEDYA</b><small>INTELLIGENT BORDER VIDEO ANALYTICS PLATFORM</small></Link>
      <div className="flex shrink-0 items-center gap-2 sm:gap-3">
        <span className="command-online hidden items-center gap-2 text-[10px] font-bold tracking-[.08em] sm:flex"><i className="h-2 w-2 rounded-full bg-teal"/>SYSTEM ONLINE</span>
        <div className="command-theme-switch" aria-label="Theme selection">
          <span aria-hidden="true" className={`command-theme-indicator ${light ? "is-light" : "is-dark"}`}/>
          <button type="button" onClick={() => chooseTheme(false)} aria-pressed={!light} className="command-theme-choice"><Moon size={13}/>DARK</button>
          <button type="button" onClick={() => chooseTheme(true)} aria-pressed={light} className="command-theme-choice"><Sun size={13}/>LIGHT</button>
        </div>
        {trailing}
      </div>
    </div>
  </header>;
}
function PublicPage({ children }: { children: ReactNode }) { return <><CommandHeader/>{children}</>; }
function RoleRoute({ path, children }: { path: string; children: ReactNode }) {
  return pagesFor(session()?.role).includes(path) ? <>{children}</> : <Navigate to="/dashboard" replace/>;
}

function Shell() {
  const go = useNavigate(), user = session();
  const [open, setOpen] = useState(false), [alerts, setAlerts] = useState<RecordData[]>([]);
  const [read, setRead] = useState(() => ids("ssbReadAlerts")), [dismissed, setDismissed] = useState(() => ids("ssbDismissedAlerts"));
  useEffect(() => { const load = () => api<RecordData[]>("/api/alerts?limit=100").then(rows => setAlerts(rows.filter(a => ["HIGH","CRITICAL"].includes(String(a.severity).toUpperCase()) && String(a.status).toUpperCase() !== "RESOLVED"))).catch(() => {}); load(); const timer = window.setInterval(load, 10000); return () => window.clearInterval(timer); }, []);
  const visibleNav = nav.filter(([path]) => pagesFor(user?.role).includes(path));
  const visible = alerts.filter(a => !dismissed.has(String(a.alert_id))), unread = visible.filter(a => !read.has(String(a.alert_id)));
  const markAll = () => { const next = new Set(read); visible.forEach(a => next.add(String(a.alert_id))); setRead(next); store("ssbReadAlerts", next); };
  const clearAll = () => { const next = new Set(dismissed); visible.forEach(a => next.add(String(a.alert_id))); setDismissed(next); store("ssbDismissedAlerts", next); };
  const openAlert = (id:string) => { const next = new Set(read); next.add(id); setRead(next); store("ssbReadAlerts", next); setOpen(false); };
  return <div className="app-shell">
    <CommandHeader trailing={<><div className="relative"><button onClick={() => setOpen(v => !v)} aria-label="Open notifications" className="relative grid h-10 w-10 place-items-center rounded-xl border border-white/15 bg-white/[.04] hover:border-alert"><Bell size={18}/>{unread.length > 0 && <span className="absolute -right-1 -top-1 grid h-5 min-w-5 place-items-center rounded-full bg-alert px-1 text-[10px] font-black text-white">{unread.length > 9 ? "9+" : unread.length}</span>}</button>{open && <div className="surface absolute right-0 top-12 z-50 w-[min(25rem,calc(100vw-2rem))] rounded-2xl p-3"><div className="flex items-center gap-2 border-b border-white/10 px-2 pb-3"><div className="min-w-0 flex-1"><b>Priority notifications</b><small className="ml-2 text-xs text-slate-400">{unread.length} unread</small></div><button title="Mark all as read" onClick={markAll} disabled={!visible.length} className="grid h-8 w-8 place-items-center rounded-full border border-teal/40 text-teal disabled:opacity-35"><CheckCheck size={16}/></button><button title="Clear all notifications" onClick={clearAll} disabled={!visible.length} className="grid h-8 w-8 place-items-center rounded-full border border-alert/40 text-alert disabled:opacity-35"><CircleMinus size={16}/></button><button onClick={() => setOpen(false)} aria-label="Close notifications" className="grid h-8 w-8 place-items-center rounded-full border border-white/15"><X size={15}/></button></div><div className="mt-2 max-h-80 overflow-y-auto">{visible.map((a,index) => <Link onClick={() => openAlert(String(a.alert_id || index))} key={String(a.alert_id || index)} to={`/alerts?selected=${encodeURIComponent(String(a.alert_id || ""))}`} className={`block rounded-xl p-3 hover:bg-alert/10 ${read.has(String(a.alert_id)) ? "opacity-60" : "bg-violet/10"}`}><div className="flex items-start justify-between gap-3"><span><b className="block text-sm">{String(a.event_type || "Security alert").replaceAll("-"," ")}</b><small className="text-slate-400">{String(a.camera_id || "Authorised camera")} · {String(a.severity || "HIGH")}</small></span><Bell className="shrink-0 text-alert" size={16}/></div></Link>)}{!visible.length && <p className="p-6 text-center text-sm text-slate-400">No priority notifications.</p>}</div></div>}</div><button onClick={async() => { await api("/api/auth/logout",{method:"POST"}); sessionStorage.removeItem("ssbCommandSession"); go("/"); }} className="rounded-xl border border-white/15 bg-white/[.04] px-3 py-2 text-xs font-bold hover:border-violet/70">Log out</button></>} />
    <div className="layout-wrap mx-auto flex max-w-[1600px] gap-5 px-4 py-5 sm:px-7"><aside className="app-sidebar w-60 shrink-0 rounded-3xl p-3"><p className="px-3 pb-3 pt-2 text-[10px] font-black tracking-[.2em] text-slate-500">{user?.roleName || "OPERATIONS"}</p><nav className="space-y-1">{visibleNav.map(([to,label,Icon]) => <NavLink key={to} to={to} className={({isActive}) => `flex items-center gap-3 rounded-2xl px-3 py-3 text-sm font-bold ${isActive ? "nav-active" : "nav-idle"}`}><Icon size={18}/>{labelFor(user?.role, to, label)}</NavLink>)}</nav></aside><main className="app-content min-w-0 flex-1"><Outlet/></main></div>
  </div>;
}

function Dashboard() {
  const user = session();
  if(user?.role === "force-hq") return <ForceHQOverview/>;
  if(user?.role === "bop") return <BopWorkspace/>;
  const workspace = roleWorkspace[(user?.role as Role) || "bop"];
  const [cameras, setCameras] = useState<RecordData[]>([]), [alerts, setAlerts] = useState<RecordData[]>([]), [incidents, setIncidents] = useState<RecordData[]>([]);
  useEffect(() => { Promise.all([api<RecordData[]>("/api/cameras"), api<RecordData[]>("/api/alerts?limit=1000"), api<RecordData[]>("/api/incidents?limit=1000")]).then(([c,a,i]) => { setCameras(c); setAlerts(a); setIncidents(i); }).catch(() => {}); }, []);
  const metrics = useMemo(() => [{label:"Configured cameras",value:cameras.length,icon:Camera,tone:"text-sky"},{label:"Open alerts",value:alerts.filter(a=>a.status!=="RESOLVED").length,icon:Bell,tone:"text-alert"},{label:"Active incidents",value:incidents.filter(i=>i.status!=="RESOLVED").length,icon:Shield,tone:"text-violet"},{label:"Vehicle events",value:alerts.filter(a=>a.object_type==="vehicle"||a.event_type==="vehicle").length,icon:CarFront,tone:"text-teal"}], [cameras,alerts,incidents]);
  const roleRoutes = nav.filter(([path]) => pagesFor(user?.role).includes(path)).slice(1,5);
  const primaryPath = user?.role === "force-hq" ? "/alerts" : "/cameras";
  const primaryLabel = user?.role === "force-hq" ? "Review escalations" : "Open authorised cameras";
  return <div className="space-y-5"><section className="surface violet-glow rounded-3xl p-7 sm:p-9"><p className="text-xs font-black tracking-[.22em] text-teal">{workspace.eyebrow}</p><h1 className="mt-3 max-w-3xl text-4xl font-black leading-tight sm:text-5xl">{workspace.title}</h1><p className="mt-4 max-w-2xl text-slate-300">{workspace.description}</p><div className="mt-6 flex flex-wrap items-center gap-3"><Link to={primaryPath} className="rounded-xl bg-teal px-4 py-3 text-sm font-black text-ink">{primaryLabel}</Link><Link to="/alerts" className="rounded-xl border border-white/15 px-4 py-3 text-sm font-black">Review alerts</Link><span className="rounded-xl border border-violet/45 bg-violet/10 px-3 py-2 text-xs font-bold text-violet">{workspace.focus}</span></div></section><section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">{metrics.map(({label,value,icon:Icon,tone}) => <article key={label} className="surface metric-card rounded-3xl p-5"><Icon className={tone} size={22}/><p className="mt-7 text-sm text-slate-400">{label}</p><b className="mt-1 block text-4xl">{value}</b></article>)}</section><section className="surface rounded-3xl p-5"><div className="flex items-center justify-between"><div><p className="text-xs font-black tracking-[.18em] text-violet">COMMAND ROUTES</p><h2 className="mt-2 text-2xl font-black">Continue your operation</h2></div><Users className="text-violet"/></div><div className="mt-5 grid gap-3 sm:grid-cols-2 xl:grid-cols-4">{roleRoutes.map(([to,label,Icon]) => <Link key={to} to={to} className="group rounded-2xl border border-white/10 bg-black/15 p-4 hover:border-teal/70"><Icon className="text-teal" size={20}/><div className="mt-6 flex items-center justify-between"><b>{labelFor(user?.role, to, label)}</b><ChevronRight className="text-slate-500" size={18}/></div></Link>)}</div></section>{(user?.role === "frontier-hq" || user?.role === "state-command") && <BorderMap compact/>}</div>;
}
export default function App(){return <BrowserRouter><ScrollToTop/><Routes><Route path="/" element={<PublicPage><PrototypeLanding/></PublicPage>}/><Route path="/preview" element={<PublicPage><PrototypePreview/></PublicPage>}/><Route path="/login" element={<PublicPage><ProfessionalLogin/></PublicPage>}/><Route path="/register" element={<PublicPage><Registration/></PublicPage>}/><Route element={<Guard/>}><Route element={<Shell/>}><Route path="/dashboard" element={<Dashboard/>}/><Route path="/cameras" element={<RoleRoute path="/cameras"><LiveCameras/></RoleRoute>}/><Route path="/alerts" element={<RoleRoute path="/alerts"><Alerts/></RoleRoute>}/><Route path="/incidents" element={<RoleRoute path="/incidents"><Incidents/></RoleRoute>}/><Route path="/dispatch" element={<RoleRoute path="/dispatch"><DispatchCentre/></RoleRoute>}/><Route path="/intelligence" element={<RoleRoute path="/intelligence"><Intelligence/></RoleRoute>}/><Route path="/health" element={<RoleRoute path="/health"><CameraHealth/></RoleRoute>}/><Route path="/evidence" element={<RoleRoute path="/evidence"><EvidenceTrust/></RoleRoute>}/><Route path="/tracking" element={<RoleRoute path="/tracking"><Tracking/></RoleRoute>}/><Route path="/map" element={<RoleRoute path="/map"><BorderMap/></RoleRoute>}/><Route path="/map/bop/:bopId" element={<RoleRoute path="/map"><BorderMap/></RoleRoute>}/><Route path="/activity" element={<RoleRoute path="/activity"><CommandActivity/></RoleRoute>}/><Route path="/reports" element={<RoleRoute path="/reports"><Reports/></RoleRoute>}/><Route path="/setup" element={<RoleRoute path="/setup"><CameraSetup/></RoleRoute>}/><Route path="/administration" element={<RoleRoute path="/administration"><RoleManagement/></RoleRoute>}/><Route path="/announcements" element={<RoleRoute path="/announcements"><Announcements/></RoleRoute>}/><Route path="/security" element={<RoleRoute path="/security"><SecurityOversight/></RoleRoute>}/><Route path="/ai-policy" element={<RoleRoute path="/ai-policy"><AiPolicy/></RoleRoute>}/></Route></Route><Route path="*" element={<Navigate to="/" replace/>}/></Routes></BrowserRouter>}

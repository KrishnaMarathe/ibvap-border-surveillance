import { ArrowRight, Building2, ChevronDown, CirclePlay, Shield, UsersRound } from "lucide-react";
import { Link, useNavigate } from "react-router-dom";
import { useState } from "react";
import hero from "../assets/hero.png";
import { api } from "../lib/api";

const roles = [
  ["bop", "BOP Operations", "Assigned cameras, virtual fences, field alerts and evidence."],
  ["state-command", "State Command", "BOP readiness, active incidents and response coordination."],
  ["frontier-hq", "Frontier HQ", "Frontier risk, State Command coordination and escalations."],
  ["force-hq", "Force HQ", "National governance, reports, users and strategic oversight."],
] as const;
const videoUrl = import.meta.env.VITE_PLATFORM_VIDEO_URL as string | undefined;

export function PrototypeLanding() {
  const navigate = useNavigate();
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  async function open(selected: string) {
    setBusy(true); setNotice(`Opening ${roles.find(([id]) => id === selected)?.[1] || "workspace"}…`);
    try {
      const user = await api<{ officer_id: string; role: string; bop_id?: string; district?: string; state?: string; frontier?: string }>(`/api/preview/${selected}`, { method: "POST" });
      sessionStorage.setItem("ssbCommandSession", JSON.stringify({ officerId: user.officer_id, role: user.role, roleName: user.role.replaceAll("-", " ").toUpperCase(), scopeName: user.bop_id || user.district || user.state || user.frontier || "National command", preview: true }));
      navigate("/dashboard");
    } catch { setNotice("The secure service is starting. Please wait a moment, then open the workspace again."); } finally { setBusy(false); }
  }
  const explore = () => document.getElementById("workspaces")?.scrollIntoView({ behavior: "smooth", block: "start" });
  return <main className="prototype-landing min-h-screen p-4 sm:p-8"><div className="mx-auto max-w-6xl">
    <header className="mb-6 flex items-center justify-between"><Link to="/" className="flex items-center gap-3"><span className="grid h-11 w-11 place-items-center rounded-2xl bg-teal text-ink"><Shield size={22}/></span><span><b className="block">IBVAP</b><small className="font-bold tracking-[.15em] text-teal">SSB BORDER SURVEILLANCE COMMAND</small></span></Link><Link to="/login" className="rounded-xl border border-white/20 px-4 py-2 text-sm font-black hover:border-teal">Officer sign in</Link></header>
    <section className="landing-main-card relative overflow-hidden rounded-[32px] border border-white/10 shadow-2xl md:grid md:grid-cols-[1fr_1.05fr]"><div className="landing-copy p-7 sm:p-10"><p className="text-xs font-black tracking-[.22em] text-teal">SSB BORDER SURVEILLANCE COMMAND</p><h1 className="mt-5 text-4xl font-black leading-tight sm:text-5xl">Intelligent surveillance for every protected border.</h1><p className="mt-5 max-w-md leading-7 text-slate-300">AI-powered human, vehicle, face, plate and intrusion intelligence for SSB, Ministry of Home Affairs.</p><div className="mt-8 grid grid-cols-3 gap-2">{["Live intelligence", "Evidence ready", "Alert response"].map(item => <div key={item} className="rounded-2xl border border-white/10 bg-white/5 p-3 text-xs font-bold">{item}</div>)}</div><div className="mt-8 flex items-center gap-2 text-xs text-slate-500"><span className="h-2 w-2 rounded-full bg-teal"/>Smart India Hackathon · PS 26187</div></div><div className="landing-video flex flex-col p-5 sm:p-7"><p className="text-xs font-black tracking-[.18em] text-violet">PLATFORM OVERVIEW</p><div className="relative mt-4 flex min-h-[280px] flex-1 overflow-hidden rounded-2xl border border-white/10 bg-black">{videoUrl ? <iframe className="absolute inset-0 h-full w-full" src={videoUrl} title="IBVAP platform overview" allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture" allowFullScreen/> : <><img src={hero} className="h-full w-full object-cover opacity-75" alt="IBVAP platform overview"/><div className="absolute inset-0 grid place-items-center bg-ink/30"><span className="grid h-16 w-16 place-items-center rounded-full border border-white/40 bg-black/50 text-white"><CirclePlay size={32}/></span></div></>}</div><p className="mt-4 text-sm leading-6 text-slate-400">See how camera intelligence, evidence, alerts and command response work together.</p></div><button onClick={explore} className="landing-scroll-cue" aria-label="Explore operational workspaces"><span>Explore workspaces</span><ChevronDown size={18}/></button></section>
    <section id="workspaces" className="mt-6 scroll-mt-5 rounded-[28px] border border-violet/25 bg-gradient-to-br from-violet/15 via-sky/10 to-teal/10 p-5 sm:p-7"><div><p className="text-xs font-black tracking-[.2em] text-teal">PROTOTYPE WORKSPACES</p><h2 className="mt-2 text-2xl font-black sm:text-3xl">Choose an operational account</h2><p className="mt-2 text-sm text-slate-300">Open any workspace without entering a password.</p></div>{notice && <p role="status" className="mt-4 rounded-xl border border-sky/30 bg-sky/10 px-4 py-3 text-sm font-bold text-sky">{notice}</p>}<div className="mt-6 grid gap-3 md:grid-cols-2">{roles.map(([id, title, text], index) => <button disabled={busy} key={id} onClick={() => open(id)} className="landing-role group text-left disabled:cursor-wait disabled:opacity-65"><span className="grid h-10 w-10 place-items-center rounded-xl border border-teal/30 text-sm font-black text-teal">0{index + 1}</span><span className="min-w-0 flex-1"><b className="block">{title}</b><small>{text}</small></span><ArrowRight className="text-violet group-hover:translate-x-1" size={19}/></button>)}</div></section>
    <section className="mt-6 grid gap-4 sm:grid-cols-3"><article className="landing-card rounded-2xl p-5"><Building2 className="text-sky"/><b className="mt-4 block">Multi-BOP coverage</b><small className="mt-1 block text-slate-400">Configured locations, camera health and operational status.</small></article><article className="landing-card rounded-2xl p-5"><UsersRound className="text-teal"/><b className="mt-4 block">Role-specific access</b><small className="mt-1 block text-slate-400">Each command level sees its authorised responsibility.</small></article><article className="landing-card rounded-2xl p-5"><Shield className="text-violet"/><b className="mt-4 block">Connected response</b><small className="mt-1 block text-slate-400">Alerts, incidents and evidence remain connected across command levels.</small></article></section>
  </div></main>;
}
export function PrototypePreview() { return <PrototypeLanding/>; }

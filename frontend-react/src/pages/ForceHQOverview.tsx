import { ClipboardList, FileCheck2, FileText, HeartPulse, MapPinned, Megaphone, ShieldAlert, ShieldCheck, Users } from "lucide-react";
import { Link } from "react-router-dom";

const routes=[
  {to:"/dispatch",label:"Response & dispatch",description:"Review and update authorised field-response stages.",icon:ShieldAlert,tone:"violet"},
  {to:"/map",label:"Border intelligence map",description:"Inspect Frontier HQ, State and BOP readiness by operational area.",icon:MapPinned,tone:"sky"},
  {to:"/activity",label:"Command activity",description:"Review accountable actions across the authorised command hierarchy.",icon:ClipboardList,tone:"violet"},
  {to:"/health",label:"Camera health",description:"Review authorised network readiness and camera diagnostics.",icon:HeartPulse,tone:"teal"},
  {to:"/evidence",label:"Evidence & trust",description:"Inspect retained snapshots and clips linked to cases.",icon:FileCheck2,tone:"sky"},
  {to:"/administration",label:"Personnel & governance",description:"Approve accounts, search personnel and manage command roles.",icon:Users,tone:"teal"},
  {to:"/announcements",label:"Command announcements",description:"Send official instructions to Frontier HQ and State Command.",icon:Megaphone,tone:"violet"},
  {to:"/security",label:"Cybersecurity & integrations",description:"Review security audit signals and approved integration status.",icon:ShieldCheck,tone:"alert"},
  {to:"/reports",label:"Intelligence reports",description:"View operational reporting, system health and CSV exports.",icon:FileText,tone:"sky"},
] as const;

export function ForceHQOverview(){return <div className="space-y-5 force-hq-page"><section className="force-hero surface overflow-hidden rounded-[2rem] p-7 sm:p-10"><div className="relative z-10 max-w-3xl"><p className="text-xs font-black tracking-[.24em] text-teal">FORCE HQ · NATIONAL COMMAND</p><h1 className="mt-3 text-4xl font-black sm:text-5xl">National Border Command Centre</h1><p className="mt-4 text-base leading-7 text-slate-300">Use this command space to enter the required national module. Operational data, charts, activity queues and management controls remain in their dedicated sections.</p><div className="mt-6 inline-flex items-center gap-2 rounded-full border border-teal/30 bg-teal/10 px-3 py-2 text-xs font-black text-teal"><span className="live-dot h-2 w-2 rounded-full bg-teal"/>AUTHORISED FORCE HQ WORKSPACE</div></div></section><section className="surface rounded-[2rem] p-5 sm:p-7"><div><p className="text-xs font-black tracking-[.2em] text-violet">COMMAND SHORTCUTS</p><h2 className="mt-2 text-2xl font-black">Open a command module</h2><p className="mt-2 text-sm text-slate-400">Each module opens its own information and controls, keeping this dashboard clear and focused.</p></div><div className="mt-6 grid gap-3 md:grid-cols-2 xl:grid-cols-3">{routes.map(({to,label,description,icon:Icon,tone})=><Link key={to} to={to} className="group flex items-start gap-4 rounded-2xl border border-white/10 bg-black/15 p-4 hover:border-violet/60"><span className={`grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-${tone}/15 text-${tone}`}><Icon size={19}/></span><span><b className="block">{label}</b><small className="mt-1 block leading-5 text-slate-400">{description}</small><span className="mt-3 block text-xs font-black text-teal">Open module →</span></span></Link>)}</div></section></div>}




import { SlidersHorizontal, ShieldAlert } from "lucide-react";
import { useEffect, useState } from "react";
import { Page } from "../components/Page";
import { api } from "../lib/api";

type Policy = { model_input_size:number; detect_every_n_frames:number; thresholds:{class:string;confidence:number;policy:string}[]; alert_policy:{severity:string;rule:string;response:string}[] };
export function AiPolicy(){
  const [policy,setPolicy]=useState<Policy|null>(null);
  useEffect(()=>{api<Policy>("/api/ai-policy").then(setPolicy).catch(()=>setPolicy(null))},[]);
  return <Page eyebrow="AI GOVERNANCE" title="AI policy & alert rules">
    <section className="surface rounded-3xl p-5">
      <div className="flex gap-3"><SlidersHorizontal className="text-teal"/><div><h2 className="font-black">Detection governance baseline</h2><p className="mt-1 text-sm text-slate-400">Force HQ reviews the active confidence baselines and escalation behaviour. Camera operation and fence drawing remain with authorised local command levels.</p></div></div>
      {!policy?<p className="mt-6 text-sm text-slate-400">Loading authorised policy…</p>:<><div className="mt-5 grid gap-3 sm:grid-cols-2"><div className="rounded-2xl border border-white/10 bg-black/15 p-4"><small className="text-[10px] font-black tracking-widest text-slate-400">MODEL INPUT</small><b className="mt-2 block text-2xl text-teal">{policy.model_input_size} px</b></div><div className="rounded-2xl border border-white/10 bg-black/15 p-4"><small className="text-[10px] font-black tracking-widest text-slate-400">ANALYSIS INTERVAL</small><b className="mt-2 block text-2xl text-teal">Every {policy.detect_every_n_frames} frames</b></div></div><div className="mt-5 overflow-x-auto"><table className="w-full min-w-[680px] text-left text-sm"><thead className="text-[10px] tracking-widest text-slate-400"><tr><th className="p-3">DETECTION</th><th>MINIMUM CONFIDENCE</th><th>CONFIRMATION POLICY</th></tr></thead><tbody>{policy.thresholds.map(item=><tr key={item.class} className="border-t border-white/10"><td className="p-3 font-bold">{item.class}</td><td className="text-teal">{Math.round(item.confidence*100)}%</td><td className="text-slate-400">{item.policy}</td></tr>)}</tbody></table></div></>}
    </section>
    <section className="surface mt-5 rounded-3xl p-5"><div className="flex gap-3"><ShieldAlert className="text-alert"/><div><h2 className="font-black">Alert routing policy</h2><p className="mt-1 text-sm text-slate-400">Severity decides how prominently the system informs officers and whether an incident review is required.</p></div></div><div className="mt-5 grid gap-3 lg:grid-cols-2">{policy?.alert_policy.map(item=><article key={item.severity} className="rounded-2xl border border-white/10 bg-black/15 p-4"><b className="text-teal">{item.severity}</b><p className="mt-2 text-sm">{item.rule}</p><small className="mt-2 block text-slate-400">{item.response}</small></article>)}</div></section>
  </Page>
}

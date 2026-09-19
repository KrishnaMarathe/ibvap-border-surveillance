import { AlertTriangle, Check, ExternalLink, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../lib/api";

type Alert = { alert_id: string; severity?: string; status?: string; event_type?: string; camera_id?: string; bop?: string; event_time?: string; confidence?: number; track_id?: string };
let audio: AudioContext | undefined;
function unlock() { const Audio = window.AudioContext || (window as Window & { webkitAudioContext?: typeof AudioContext }).webkitAudioContext; if (!Audio || audio) return; audio = new Audio(); audio.resume().catch(() => {}); }
function ring() { unlock(); if (!audio) return; [0, .28, .56].forEach((delay) => { const oscillator = audio!.createOscillator(), gain = audio!.createGain(); oscillator.type = "square"; oscillator.frequency.value = 920; gain.gain.setValueAtTime(.09, audio!.currentTime + delay); gain.gain.exponentialRampToValueAtTime(.001, audio!.currentTime + delay + .19); oscillator.connect(gain).connect(audio!.destination); oscillator.start(audio!.currentTime + delay); oscillator.stop(audio!.currentTime + delay + .2); }); }

/** Arms the audible critical-risk signal after the operator's first interaction. */
export function AutomaticRiskAlarm() {
  const known = useRef<Set<string> | null>(null);
  const pending = useRef(false);
  const [active, setActive] = useState<Alert | null>(null);
  const [acknowledging, setAcknowledging] = useState(false);
  const navigate = useNavigate();

  useEffect(() => {
    window.addEventListener("pointerdown", unlock, { once: true });
    window.addEventListener("keydown", unlock, { once: true });
    const poll = async () => {
      if (pending.current) return;
      pending.current = true;
      try {
        const rows = await api<Alert[]>("/api/alerts?limit=100");
        const priority = rows.filter((alert) => ["HIGH", "CRITICAL"].includes(String(alert.severity).toUpperCase()) && !["RESOLVED", "FALSE_POSITIVE"].includes(String(alert.status).toUpperCase()));
        if (!known.current) { known.current = new Set(priority.map((alert) => alert.alert_id)); return; }
        const fresh = priority.find((alert) => !known.current?.has(alert.alert_id));
        known.current = new Set(priority.map((alert) => alert.alert_id));
        if (fresh) { if (String(fresh.severity).toUpperCase() === "CRITICAL") ring(); setActive(fresh); }
      } catch { /* The next fast poll reconnects after a temporary network error. */ }
      finally { pending.current = false; }
    };
    void poll();
    const timer = window.setInterval(() => void poll(), 750);
    return () => window.clearInterval(timer);
  }, []);

  const acknowledge = async () => {
    if (!active) return;
    setAcknowledging(true);
    try { await api(`/api/alerts/${encodeURIComponent(active.alert_id)}`, { method: "PATCH", body: JSON.stringify({ status: "ACKNOWLEDGED" }) }); setActive(null); }
    finally { setAcknowledging(false); }
  };
  if (!active) return null;
  const critical = String(active.severity).toUpperCase() === "CRITICAL";
  return <div className="fixed inset-0 z-[80] grid place-items-end bg-black/30 p-4 sm:place-items-center"><section role="alertdialog" aria-modal="true" aria-labelledby="live-alert-title" className={`risk-popup w-full max-w-lg rounded-3xl p-5 ${critical ? "risk-popup-critical" : "risk-popup-high"}`}><div className="flex items-start gap-3"><span className="grid h-11 w-11 shrink-0 place-items-center rounded-2xl bg-alert/20 text-alert"><AlertTriangle/></span><div className="min-w-0 flex-1"><p className={`text-[10px] font-black tracking-[.18em] ${critical ? "text-alert" : "text-violet"}`}>{critical ? "IMMEDIATE ACTION REQUIRED" : "HIGH-RISK ALERT"}</p><h2 id="live-alert-title" className="mt-1 text-xl font-black">{String(active.event_type || "Security alert").replaceAll("-", " ")}</h2><p className="mt-1 text-sm text-slate-300">{active.camera_id || "Authorised camera"} · {active.bop || "Authorised BOP"}</p></div><button onClick={() => setActive(null)} aria-label="Dismiss alert popup" className="rounded-lg p-2 text-slate-400 hover:bg-white/10"><X size={18}/></button></div><div className="mt-5 grid grid-cols-3 gap-2 rounded-2xl bg-black/20 p-3 text-xs"><span><small className="block text-slate-500">SEVERITY</small><b>{active.severity}</b></span><span><small className="block text-slate-500">TIME</small><b>{active.event_time ? new Date(active.event_time).toLocaleTimeString() : "Now"}</b></span><span><small className="block text-slate-500">TRACK</small><b>{active.track_id || "—"}</b></span></div><div className="mt-4 flex gap-2"><button onClick={() => { setActive(null); navigate(`/alerts?selected=${encodeURIComponent(active.alert_id)}`); }} className="flex flex-1 items-center justify-center gap-2 rounded-xl bg-teal px-3 py-3 text-sm font-black text-ink"><ExternalLink size={16}/>Review alert</button><button disabled={acknowledging} onClick={() => void acknowledge()} className="flex flex-1 items-center justify-center gap-2 rounded-xl border border-white/20 px-3 py-3 text-sm font-black disabled:opacity-60"><Check size={16}/>{acknowledging ? "Acknowledging…" : "Acknowledge"}</button></div></section></div>;
}

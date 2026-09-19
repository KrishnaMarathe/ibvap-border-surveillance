import { MousePointer2, RotateCcw, Save, ShieldAlert, SquareDashed } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { api } from "../lib/api";

type Point = { x: number; y: number };
type Mode = "border" | "zone";
type Rules = { border?: Record<string, number>; zone?: Record<string, number>; [key: string]: unknown };
const clamp = (value: number) => Math.max(0, Math.min(1, value));

export function FenceEditor({ cameraId, src, onClose }: { cameraId: string; src: string; onClose: () => void }) {
  const [rules, setRules] = useState<Rules>({});
  const [mode, setMode] = useState<Mode | null>(null);
  const [start, setStart] = useState<Point | null>(null);
  const [draft, setDraft] = useState<Point | null>(null);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState("Loading existing rules…");
  const stage = useRef<HTMLDivElement>(null);
  const startRef = useRef<Point | null>(null);

  useEffect(() => {
    api<Rules>(`/api/cameras/${encodeURIComponent(cameraId)}/rules`)
      .then((current) => { setRules(current || {}); setMessage("Choose a rule type, draw on the live image, then save."); })
      .catch(() => setMessage("Unable to load current rules."));
  }, [cameraId]);

  const point = (event: React.PointerEvent): Point => {
    const rect = stage.current!.getBoundingClientRect();
    return { x: clamp((event.clientX - rect.left) / rect.width), y: clamp((event.clientY - rect.top) / rect.height) };
  };
  const finish = (event: React.PointerEvent) => {
    const origin = startRef.current;
    if (!origin || !mode) return;
    const end = point(event);
    if (Math.hypot(end.x - origin.x, end.y - origin.y) < .015) { startRef.current=null; setStart(null); setDraft(null); return; }
    if (mode === "border") setRules((current) => ({ ...current, border: { x1: origin.x, y1: origin.y, x2: end.x, y2: end.y } }));
    else setRules((current) => ({ ...current, zone: { x: Math.min(origin.x, end.x), y: Math.min(origin.y, end.y), w: Math.abs(end.x - origin.x), h: Math.abs(end.y - origin.y) } }));
    startRef.current=null; setStart(null); setDraft(null); setMessage("Rule drawn. Select Save fence to activate it.");
  };
  const save = async (next = rules) => {
    if (!mode) { setMessage("Select Border crossing or Restricted area before saving."); return; }
    setSaving(true);
    try {
      await api(`/api/cameras/${encodeURIComponent(cameraId)}/rules`, { method: "PUT", body: JSON.stringify(next) });
      setRules(next);
      setMessage(next[mode] ? "Fence saved. Intrusion monitoring is active." : `${mode === "zone" ? "Restricted area" : "Border"} removed from the camera.`);
    } catch { setMessage("Could not save the fence. Please try again."); }
    finally { setSaving(false); }
  };
  const clear = () => {
    if (!mode) { setMessage("Select Border crossing or Restricted area before clearing."); return; }
    const next = { ...rules }; delete next[mode]; startRef.current=null; setStart(null); setDraft(null); void save(next);
  };
  const border = rules.border, zone = rules.zone;
  const previewLine = mode === "border" && start && draft ? { x1: start.x, y1: start.y, x2: draft.x, y2: draft.y } : null;
  const previewZone = mode === "zone" && start && draft ? { x: Math.min(start.x, draft.x), y: Math.min(start.y, draft.y), w: Math.abs(draft.x - start.x), h: Math.abs(draft.y - start.y) } : null;
  const instructions = mode === "border" ? "Drag a red line. A crossing creates an intrusion alert." : mode === "zone" ? "Drag an orange rectangle. Entry creates a critical restricted-area alert." : "Select a rule type to begin drawing.";

  return <section className="border-t border-white/10 bg-black/15 p-4">
    <div className="mb-3 flex flex-wrap items-center justify-between gap-2"><div><b className="text-sm">Virtual fence editor</b><p className="text-xs text-slate-400">{message}</p></div><button onClick={onClose} className="rounded-lg border border-white/15 px-3 py-2 text-xs">Close editor</button></div>
    <div className="mb-3 flex flex-wrap gap-2">
      <button onClick={() => setMode("border")} aria-pressed={mode === "border"} className="rounded-lg px-3 py-2 text-xs font-bold"><MousePointer2 className="mr-1 inline" size={14}/>Border crossing</button>
      <button onClick={() => setMode("zone")} aria-pressed={mode === "zone"} className="rounded-lg px-3 py-2 text-xs font-bold"><SquareDashed className="mr-1 inline" size={14}/>Restricted area</button>
      <button onClick={clear} className="rounded-lg border border-white/15 px-3 py-2 text-xs"><RotateCcw className="mr-1 inline" size={14}/>Clear current</button>
      <button onClick={() => void save()} disabled={saving} className="rounded-lg bg-teal px-3 py-2 text-xs font-black text-ink disabled:opacity-50"><Save className="mr-1 inline" size={14}/>{saving ? "Saving…" : "Save fence"}</button>
    </div>
    <p className="mb-3 flex items-center gap-2 text-xs text-slate-300"><ShieldAlert size={16} className="text-alert"/>{instructions}</p>
    <div ref={stage} onPointerDown={(event) => { if (!mode) { setMessage("Select Border crossing or Restricted area before drawing."); return; } event.preventDefault(); event.currentTarget.setPointerCapture(event.pointerId); const next = point(event); startRef.current=next; setStart(next); setDraft(next); }} onPointerMove={(event) => { if (startRef.current) setDraft(point(event)); }} onPointerUp={finish} onPointerCancel={finish} className="relative aspect-video w-full touch-none select-none overflow-hidden rounded-xl border border-white/15 bg-black cursor-crosshair">
      <img src={src} className="h-full w-full object-contain pointer-events-none" alt="Fence drawing preview"/>
      <svg viewBox="0 0 1 1" preserveAspectRatio="none" className="pointer-events-none absolute inset-0 h-full w-full">{border && <line x1={border.x1} y1={border.y1} x2={border.x2} y2={border.y2} stroke="#fb687b" strokeWidth=".012"/>}{previewLine && <line {...previewLine} stroke="#fb687b" strokeWidth=".012" strokeDasharray=".025 .015"/>}{zone && <rect {...zone} fill="rgba(251,146,60,.16)" stroke="#fb923c" strokeWidth=".012"/>}{previewZone && <rect {...previewZone} fill="rgba(251,146,60,.16)" stroke="#fb923c" strokeWidth=".012" strokeDasharray=".025 .015"/>}</svg>
    </div>
  </section>;
}

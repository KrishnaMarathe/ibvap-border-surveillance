import "leaflet/dist/leaflet.css";
import L from "leaflet";
import { CircleMarker, MapContainer, Marker, Polyline, TileLayer, Tooltip, useMap } from "react-leaflet";
import type { FeatureCollection } from "geojson";
import type { PathOptions } from "leaflet";
import { Layers, X } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { api, session } from "../lib/api";

type Camera = { id: string; name?: string; state?: string; district?: string; bopId?: string; latitude?: number; longitude?: number; type?: string; note?: string };
type Incident = { state?: string; status?: string };
type Health = { camera?: Camera; status?: { feed?: string; ai?: string; issue?: string; last_check?: string } };
type BopGroup = { id: string; cameras: Camera[]; center: [number, number] };
export type FrontierStatus = { name: string; states: string[]; cameras: number; bops: number; state_commands: number; active_incidents: number; critical_alerts: number; offline_cameras: number; status: string };

const frontierStates = new Set(["Uttarakhand", "Uttar Pradesh", "Bihar", "West Bengal", "Sikkim", "Assam", "Arunachal Pradesh"]);
const details: Record<string, { neighbour: string; sector: string; frontier: string }> = { Uttarakhand: { neighbour: "Nepal", sector: "275 km", frontier: "Ranikhet" }, "Uttar Pradesh": { neighbour: "Nepal", sector: "551 km", frontier: "Lucknow" }, Bihar: { neighbour: "Nepal", sector: "729 km", frontier: "Patna" }, "West Bengal": { neighbour: "Bangladesh & Bhutan", sector: "1,116 km", frontier: "Siliguri" }, Sikkim: { neighbour: "Nepal, Bhutan & China", sector: "220 km", frontier: "Siliguri" }, Assam: { neighbour: "Bhutan & Bangladesh", sector: "267 km", frontier: "Guwahati" }, "Arunachal Pradesh": { neighbour: "Bhutan, China & Myanmar", sector: "1,080 km", frontier: "Tezpur" } };
const hasCoordinates = (camera: Camera) => camera.latitude !== null && camera.latitude !== undefined && camera.longitude !== null && camera.longitude !== undefined && Number.isFinite(Number(camera.latitude)) && Number.isFinite(Number(camera.longitude));
const nationalStateStyle: PathOptions = { color: "#dffaff", weight: 1.2, opacity: .82, fillColor: "transparent", fillOpacity: 0, className: "india-state-boundary" };
const ssbStateStyle = (name: string, selected: string | null): PathOptions => ({ color: selected === name ? "#ffffff" : "#27f0b9", weight: selected === name ? 6 : 4.8, opacity: 1, fillColor: selected === name ? "#9b7cf4" : "#00ab7b", fillOpacity: selected === name ? .60 : .44, className: selected === name ? "ssb-state-boundary is-selected" : "ssb-state-boundary" });
const statusFor = (camera: Camera, health: Record<string, Health>) => { const item = health[camera.id]?.status; const feed = String(item?.feed || "").toUpperCase(); if (feed === "ONLINE") return { label: "ONLINE", color: "#22c55e", issue: item?.issue || "No active issue", ai: item?.ai || "ACTIVE" }; if (feed === "WARNING" || String(item?.issue || "").includes("MAINTENANCE")) return { label: "MAINTENANCE", color: "#eab308", issue: item?.issue || "Maintenance check", ai: item?.ai || "PAUSED" }; return { label: "OFFLINE", color: "#ef4444", issue: item?.issue || "Camera unavailable", ai: item?.ai || "STOPPED" }; };

function FitState({ state, collection }: { state: string | null; collection: FeatureCollection | null }) { const map = useMap(); useEffect(() => { if (!state || !collection) return; const feature = collection.features.find((item) => String(item.properties?.NAME_1) === state); if (feature) map.fitBounds(L.geoJSON(feature).getBounds(), { padding: [42, 42], maxZoom: 10 }); }, [state, collection, map]); return null; }
function FitBop({ center, cameras }: { center: [number, number]; cameras: Camera[] }) { const map = useMap(); useEffect(() => { const points = [L.latLng(center[0], center[1]), ...cameras.filter(hasCoordinates).map((camera) => L.latLng(Number(camera.latitude), Number(camera.longitude)))]; if (points.length > 1) map.fitBounds(L.latLngBounds(points), { padding: [64, 64], maxZoom: 16 }); else map.setView(center, 15); }, [center, cameras, map]); return null; }
function StateBoundaryLayers({ collection, selected, pinned, setHovered, setSelected }: { collection: FeatureCollection | null; selected: string | null; pinned: string | null; setHovered: React.Dispatch<React.SetStateAction<string | null>>; setSelected: React.Dispatch<React.SetStateAction<string | null>> }) {
  const map = useMap();
  useEffect(() => {
    if (!collection) return;
    const paneName = "state-boundaries";
    if (!map.getPane(paneName)) { const pane = map.createPane(paneName); pane.style.zIndex = "450"; }
    const national = L.geoJSON(collection, { pane: paneName, interactive: false, style: nationalStateStyle });
    const highlighted = L.geoJSON({ ...collection, features: collection.features.filter((feature) => frontierStates.has(String(feature.properties?.NAME_1 || ""))) } as FeatureCollection, {
      pane: paneName,
      style: (feature) => ssbStateStyle(String(feature?.properties?.NAME_1 || ""), selected),
      onEachFeature: (feature, layer) => {
        const name = String(feature.properties?.NAME_1 || "");
        layer.bindTooltip(name, { sticky: true, className: "ibvap-state-tooltip", opacity: 1, interactive: false });
        layer.on("mouseover", () => { if (!pinned) setHovered(name); });
        layer.on("click", () => { setSelected(name); setHovered(null); });
      },
    });
    national.addTo(map); highlighted.addTo(map);
    return () => { national.remove(); highlighted.remove(); };
  }, [map, collection, selected, pinned, setHovered, setSelected]);
  return null;
}
function Metric({ label, value }: { label: string; value: string }) { return <div className="rounded-xl border border-white/10 bg-black/20 p-3"><small className="block text-[10px] text-slate-400">{label}</small><b className="mt-1 block text-sm">{value}</b></div>; }

export function BorderMap({ compact = false, frontierStats = [] }: { compact?: boolean; frontierStats?: FrontierStatus[] }) {
  const role = session()?.role;
  const navigate = useNavigate();
  const { bopId: requestedBopId } = useParams<{ bopId?: string }>();
  const [states, setStates] = useState<FeatureCollection | null>(null);
  const [cameras, setCameras] = useState<Camera[]>([]);
  const [incidents, setIncidents] = useState<Incident[]>([]);
  const [health, setHealth] = useState<Health[]>([]);
  const [selected, setSelected] = useState<string | null>(null);
  const [hovered, setHovered] = useState<string | null>(null);
  const [satellite, setSatellite] = useState(true);
  const [loaded, setLoaded] = useState(false);

  useEffect(() => { Promise.all([fetch("/maps/india-states.geojson").then((result) => result.json()), api<Camera[]>("/api/cameras"), api<Incident[]>("/api/incidents?limit=500"), api<Health[]>("/api/system-health")]).then(([map, items, records, healthRows]) => { setStates(map); setCameras(items); setIncidents(records); setHealth(healthRows); }).catch(() => {}).finally(() => setLoaded(true)); }, []);

  const healthById = useMemo(() => Object.fromEntries(health.map((row) => [row.camera?.id || "", row])), [health]);
  const forceStateLabels = useMemo(() => role !== "force-hq" || !states ? [] : states.features.flatMap((feature) => {
    const name = String(feature.properties?.NAME_1 || "");
    if (!frontierStates.has(name)) return [];
    const center = L.geoJSON(feature).getBounds().getCenter();
    return Number.isFinite(center.lat) && Number.isFinite(center.lng) ? [{ name, center: [center.lat, center.lng] as [number, number] }] : [];
  }), [role, states]);
  const coordinateCameras = useMemo(() => cameras.filter((camera) => hasCoordinates(camera) && (!selected || camera.state === selected)), [cameras, selected]);
  const bops = useMemo<BopGroup[]>(() => Object.entries(coordinateCameras.reduce((result, camera) => { if (!camera.bopId) return result; (result[camera.bopId] ||= []).push(camera); return result; }, {} as Record<string, Camera[]>)).map(([id, group]) => ({ id, cameras: group, center: [group.reduce((sum, camera) => sum + Number(camera.latitude), 0) / group.length, group.reduce((sum, camera) => sum + Number(camera.longitude), 0) / group.length] })), [coordinateCameras]);
  const ownBopId = role === "bop" ? (session()?.scopeName || bops[0]?.id || null) : null;
  const activeBopId = requestedBopId || ownBopId;
  const isBopNetwork = Boolean(activeBopId);
  const bopAllCameras = useMemo(() => activeBopId ? cameras.filter((camera) => camera.bopId === activeBopId) : [], [cameras, activeBopId]);
  const bopCameras = useMemo(() => bopAllCameras.filter(hasCoordinates), [bopAllCameras]);
  const bopCenter = useMemo<[number, number] | null>(() => bopCameras.length ? [bopCameras.reduce((sum, camera) => sum + Number(camera.latitude), 0) / bopCameras.length, bopCameras.reduce((sum, camera) => sum + Number(camera.longitude), 0) / bopCameras.length] : null, [bopCameras]);
  const focusedState = selected || hovered;
  const selectedInfo = focusedState ? details[focusedState] : null;
  const frontier = selectedInfo ? frontierStats.find((item) => item.name === selectedInfo.frontier) : undefined;
  const stateCameras = useMemo(() => focusedState ? cameras.filter((camera) => camera.state === focusedState) : [], [cameras, focusedState]);
  const stateBopCount = useMemo(() => new Set(stateCameras.map((camera) => camera.bopId).filter(Boolean)).size, [stateCameras]);
  const stateOnlineCount = useMemo(() => stateCameras.filter((camera) => statusFor(camera, healthById).label === "ONLINE").length, [stateCameras, healthById]);
  const activeIncidents = focusedState ? incidents.filter((item) => item.state === focusedState && String(item.status).toUpperCase() !== "RESOLVED").length : 0;
  const stageHeight = compact ? "h-[31rem]" : "h-[min(74vh,48rem)] min-h-[38rem]";
  const unavailable = Boolean(requestedBopId) && loaded && !bopAllCameras.length;

  if (unavailable) return <section className="border-map-shell operational-map rounded-[2rem] p-6"><p className="text-xs font-black tracking-[.22em] text-teal">BOP CAMERA NETWORK</p><h1 className="mt-2 text-3xl font-black">BOP not found</h1><p className="mt-3 text-sm text-slate-300">This BOP is not available in your authorised operational scope.</p><button onClick={() => navigate("/map")} className="mt-5 rounded-xl border border-white/15 px-4 py-3 text-sm font-black">Return to Border Intelligence Map</button></section>;
  if (isBopNetwork && loaded && !bopCenter) return <section className="border-map-shell operational-map rounded-[2rem] p-6"><p className="text-xs font-black tracking-[.22em] text-teal">BOP CAMERA NETWORK</p><h1 className="mt-2 text-3xl font-black">{activeBopId} camera network</h1><p className="mt-3 text-sm text-slate-300">No mapped camera coordinates are available for this authorised BOP.</p><button onClick={() => navigate("/map")} className="mt-5 rounded-xl border border-white/15 px-4 py-3 text-sm font-black">Return to Border Intelligence Map</button></section>;

  return <section className={`border-map-shell operational-map overflow-hidden rounded-[2rem] p-4 sm:p-6 ${compact ? "min-h-[34rem]" : "min-h-[calc(100vh-10rem)]"}`}>
    <header className="mb-4 flex flex-wrap items-start justify-between gap-3"><div><p className="text-xs font-black tracking-[.22em] text-teal">{isBopNetwork ? "BOP CAMERA NETWORK" : role === "force-hq" ? "NATIONAL BORDER INTELLIGENCE" : "BORDER INTELLIGENCE MAP"}</p><h1 className="mt-1 text-3xl font-black sm:text-4xl">{isBopNetwork ? `${activeBopId} camera network` : focusedState ? `${focusedState} operational map` : "Northern border operational map"}</h1><p className="mt-2 text-sm text-slate-300">{isBopNetwork ? "Satellite imagery with authorised BOP camera network health." : "Satellite imagery with authorised state boundaries and configured BOP camera locations."}</p></div><div className="flex gap-2"><button onClick={() => setSatellite((value) => !value)} className="rounded-xl border border-teal/40 bg-teal/10 px-3 py-2 text-xs font-black text-teal"><Layers className="mr-1 inline" size={14}/>{satellite ? "Satellite" : "Map"}</button>{focusedState && !isBopNetwork && <button onClick={() => { setSelected(null); setHovered(null); }} className="rounded-xl border border-white/15 px-3 py-2 text-xs font-black"><X className="mr-1 inline" size={14}/>All states</button>}</div></header>
    <div className={`relative overflow-hidden rounded-3xl border border-sky/30 ${stageHeight}`}><MapContainer center={isBopNetwork && bopCenter ? bopCenter : [23.5, 85.5]} zoom={isBopNetwork ? 14 : 5.6} minZoom={isBopNetwork ? 12 : 5.2} maxBounds={isBopNetwork ? undefined : [[4, 65], [40, 105]]} maxBoundsViscosity={1} scrollWheelZoom className="h-full w-full"><TileLayer url={satellite ? "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}" : "https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"} attribution={satellite ? "Tiles © Esri" : "© OpenStreetMap contributors"}/>{isBopNetwork && bopCenter ? <><FitBop center={bopCenter} cameras={bopCameras}/><CircleMarker center={bopCenter} radius={13} pathOptions={{ color: "#fff", weight: 3, fillColor: "#8b5cf6", fillOpacity: 1 }}><Tooltip direction="top" offset={[0, -12]} opacity={1}><b>{activeBopId}</b><br/>Border Outpost command node<br/>Local camera coordination</Tooltip></CircleMarker>{bopCameras.map((camera) => { const condition = statusFor(camera, healthById); const point: [number, number] = [Number(camera.latitude), Number(camera.longitude)]; return <span key={camera.id}><Polyline positions={[bopCenter, point]} pathOptions={{ color: condition.color, weight: 2.5, dashArray: "7 6", opacity: .9 }}/><CircleMarker center={point} radius={9} pathOptions={{ color: "#fff", weight: 2, fillColor: condition.color, fillOpacity: 1 }}><Tooltip direction="top" offset={[0, -8]} opacity={1}><b>{camera.name || camera.id}</b><br/>{camera.id} · {camera.type || "Camera"}<br/><b style={{ color: condition.color }}>{condition.label}</b><br/>AI: {condition.ai}<br/>Issue: {condition.issue}<br/>Area: {camera.note || camera.district || "Assigned sector"}</Tooltip></CircleMarker></span>; })}</> : <><StateBoundaryLayers collection={states} selected={focusedState} pinned={selected} setHovered={setHovered} setSelected={setSelected}/>{forceStateLabels.map((state) => <Marker key={state.name} position={state.center} interactive={false} icon={L.divIcon({ className: "ibvap-state-label-marker", html: `<span>${state.name}</span>`, iconSize: [150, 28], iconAnchor: [75, 14] })}/>) }<FitState state={selected} collection={states}/>{role !== "force-hq" && bops.map((bop) => <CircleMarker key={bop.id} center={bop.center} radius={8} pathOptions={{ color: "#fff", weight: 2, fillColor: "#dc3d39", fillOpacity: 1 }} eventHandlers={{ click: () => navigate(`/map/bop/${encodeURIComponent(bop.id)}`) }}><Tooltip direction="top" offset={[0, -8]}><b>{bop.id}</b><br/>{bop.cameras.length} configured camera{bop.cameras.length === 1 ? "" : "s"}<br/>Open BOP camera network</Tooltip></CircleMarker>)}</>}</MapContainer>
      <div className="map-status-ribbon pointer-events-none absolute left-4 top-4 z-[500]">{isBopNetwork ? <><span className="mr-2 inline-block h-2 w-2 rounded-full bg-violet"/>BOP COMMAND NODE</> : <><span className="live-dot mr-2 inline-block h-2 w-2 rounded-full bg-teal"/>LIVE SATELLITE LAYER</>}</div>
      <div className="pointer-events-none absolute bottom-4 left-4 z-[500] rounded-xl border border-white/20 bg-[#06101f]/90 px-3 py-2 text-xs text-slate-200 backdrop-blur">{isBopNetwork ? <><span className="mr-2 inline-block h-2 w-2 rounded-full bg-violet"/>BOP · <span className="mx-2 inline-block h-2 w-2 rounded-full bg-green-500"/>Online · <span className="mx-2 inline-block h-2 w-2 rounded-full bg-yellow-400"/>Maintenance · <span className="mx-2 inline-block h-2 w-2 rounded-full bg-red-500"/>Offline</> : "Click an authorised BOP marker to open its camera network."}</div>
      {isBopNetwork && <aside className="map-drill-panel absolute right-4 top-4 z-[500] w-[min(21rem,calc(100%-2rem))] rounded-2xl p-4"><p className="text-[10px] font-black tracking-[.18em] text-violet">CAMERA NETWORK STATUS</p><h2 className="mt-2 text-xl font-black">{activeBopId}</h2><div className="mt-4 space-y-2">{bopAllCameras.map((camera) => { const condition = statusFor(camera, healthById); return <div key={camera.id} className="rounded-xl border border-white/10 bg-black/15 p-3"><span className="float-right mt-1 h-2.5 w-2.5 rounded-full" style={{ background: condition.color }}/><b className="block text-sm">{camera.name || camera.id}</b><small className="block text-slate-400">{camera.id} · {camera.type || "Camera"}</small><small className="mt-1 block text-slate-300">{condition.label} · {condition.ai}</small></div>; })}</div></aside>}
      {focusedState && selectedInfo && !isBopNetwork && <aside className="map-drill-panel absolute right-4 top-4 z-[500] w-[min(21rem,calc(100%-2rem))] rounded-2xl p-4"><div className="flex items-start justify-between gap-3"><div><p className="text-[10px] font-black tracking-[.18em] text-violet">STATE INTELLIGENCE</p><h2 className="mt-2 text-xl font-black">{focusedState}</h2></div><button onClick={() => { setSelected(null); setHovered(null); }} aria-label="Close state information" className="rounded-lg p-1 text-slate-400 hover:bg-white/10"><X size={17}/></button></div><p className="mt-1 text-xs leading-5 text-slate-300">{selectedInfo.neighbour} border · {selectedInfo.sector} sector · {selectedInfo.frontier} Frontier HQ</p><div className="mt-4 grid grid-cols-2 gap-2"><Metric label="Border Outposts" value={String(stateBopCount)}/><Metric label="Cameras" value={String(stateCameras.length)}/><Metric label="Open incidents" value={String(activeIncidents)}/><Metric label="Connectivity" value={stateCameras.length ? `${stateOnlineCount}/${stateCameras.length} online` : frontier?.status || "Operational"}/></div><p className="mt-3 text-[11px] leading-5 text-slate-400">{selected ? "Selected state. Click another highlighted state to inspect it." : "State preview is open. Click the state to keep it selected."}</p></aside>}
    </div>
  </section>;
}

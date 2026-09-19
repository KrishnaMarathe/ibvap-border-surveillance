from __future__ import annotations
import math, time

def inside_zone(center, zone, shape):
    if not zone: return False
    h,w=shape[:2]; x,y=center
    zx=float(zone.get("x",0))*w; zy=float(zone.get("y",0))*h; zw=float(zone.get("w",0))*w; zh=float(zone.get("h",0))*h
    return zx<=x<=zx+zw and zy<=y<=zy+zh

def line_side(center,line,shape):
    if not line:return None
    h,w=shape[:2]; x,y=center; x1=float(line.get("x1",0))*w; y1=float(line.get("y1",0))*h; x2=float(line.get("x2",1))*w; y2=float(line.get("y2",1))*h
    v=(x2-x1)*(y-y1)-(y2-y1)*(x-x1)
    dead=max(8.0,0.01*math.hypot(w,h))
    if abs(v)<dead*max(1.0,math.hypot(x2-x1,y2-y1)): return 0
    return 1 if v>0 else -1

def moved(track,seconds=2.0):
    if len(track.centers)<2:return 0
    x1,y1=track.centers[0]; x2,y2=track.centers[-1]; return math.hypot(x2-x1,y2-y1)

class RuleEngine:
    def __init__(self): self.group_events=[]; self.crowd_since=None; self.last_crowd=0; self.last_group=0
    def events(self,tracks,rules,shape,brightness):
        now=time.time(); out=[]; zone=rules.get("zone"); line=rules.get("border")
        intrusion_dir=rules.get("intrusionDirection","BOTH"); intrusion_sev=rules.get("intrusionSeverity","CRITICAL")
        loiter=float(rules.get("loiterSeconds",20) or 0); stop=float(rules.get("stopSeconds",12) or 0); crowd=int(rules.get("crowdThreshold",3) or 0)
        confirmed=[t for t in tracks if t.confirmed and t.misses<=2]
        zone_people=[]
        for tr in confirmed:
            st=tr.state; inz=inside_zone(tr.center,zone,shape)
            prev_in=st.get("inside_zone",False)
            if inz and not prev_in:
                st["zone_entered"]=now; st["loiter_alerted"]=False; st["stop_alerted"]=False
                out.append(("restricted-entry","CRITICAL",tr,{"activity":"RESTRICTED ZONE ENTRY"}))
                if tr.label=="person": self.group_events.append((now,tr.id,"zone"))
            if not inz: st.pop("zone_entered",None); st["loiter_alerted"]=False; st["stop_alerted"]=False
            st["inside_zone"]=inz
            if inz and tr.label=="person": zone_people.append(tr)
            if inz and tr.label=="person" and loiter>0 and now-st.get("zone_entered",now)>=loiter and not st.get("loiter_alerted"):
                st["loiter_alerted"]=True; out.append(("loitering","HIGH",tr,{"duration":round(now-st["zone_entered"],1)}))
            if inz and tr.label=="vehicle" and stop>0 and now-st.get("zone_entered",now)>=stop and moved(tr)<35 and not st.get("stop_alerted"):
                st["stop_alerted"]=True; out.append(("unusual-stop","HIGH",tr,{"duration":round(now-st["zone_entered"],1)}))
            side=line_side(tr.center,line,shape)
            prev=st.get("line_side")
            if side and prev and side!=prev:
                direction="A_TO_B" if prev<side else "B_TO_A"
                if now-st.get("last_cross",0)>8:
                    st["last_cross"]=now; klass="INTRUSION" if intrusion_dir in (direction,"BOTH") else "REVERSE CROSSING"
                    sev=intrusion_sev if klass=="INTRUSION" else "MEDIUM"
                    out.append(("border-crossing",sev,tr,{"direction":direction,"classification":klass}))
                    if tr.label=="person" and klass=="INTRUSION": self.group_events.append((now,tr.id,"border"))
            if side: st["line_side"]=side
            if brightness<55 and moved(tr)>45 and now-st.get("last_night",0)>30:
                st["last_night"]=now; out.append(("night-movement","HIGH",tr,{"brightness":round(brightness,1)}))
        # Crowd must persist 5 s.
        if crowd>0 and len(zone_people)>=crowd:
            self.crowd_since=self.crowd_since or now
            if now-self.crowd_since>=5 and now-self.last_crowd>15:
                self.last_crowd=now; out.append(("crowd","HIGH",zone_people[0],{"group_size":len(zone_people)}))
        else: self.crowd_since=None
        # Three unique people in 6 s => group intrusion.
        self.group_events=[x for x in self.group_events if now-x[0]<=6]
        unique={x[1] for x in self.group_events}
        if len(unique)>=3 and now-self.last_group>12:
            self.last_group=now; source=self.group_events[-1][2]
            tr=next((t for t in confirmed if t.id in unique), confirmed[0] if confirmed else None)
            if tr: out.append(("group-intrusion","CRITICAL",tr,{"group_size":len(unique),"source":source}))
            self.group_events.clear()
        return out

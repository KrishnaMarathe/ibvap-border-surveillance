from __future__ import annotations
import cv2, numpy as np, threading, time, traceback
from collections import Counter
from collections import deque
from pathlib import Path
from .config import DETECT_EVERY_N, EVIDENCE_DIR, CLIPS_DIR, ENABLE_ANPR, ENABLE_FACE_DETECTION, STREAM_JPEG_QUALITY
from .ai.detector import Detector
from .ai.tracker import ProductionByteTrack
from .ai.rules import RuleEngine
from .services.global_tracking import GlobalTracker
from . import database as db
from .supabase_storage import mirror

AUTO_INCIDENT={"border-crossing","restricted-entry","loitering","unusual-stop","crowd","group-intrusion","night-movement","gun-detected","drone-detected"}
EVENT_COOLDOWN={"human":20,"vehicle":20,"animal":20,"gun-detected":30,"drone-detected":20,"restricted-entry":15,"border-crossing":10,"loitering":60,"unusual-stop":60,"crowd":30,"group-intrusion":30,"night-movement":30}

class CameraWorker:
    def __init__(self,camera,detector:Detector):
        self.camera=camera; self.detector=detector; self.tracker=ProductionByteTrack(); self.rules=RuleEngine(); self.global_tracker=GlobalTracker()
        self.thread=None; self.stop_event=threading.Event(); self.capture=None; self.lock=threading.RLock(); self.latest_jpeg=None; self.latest_status={"running":False,"feed":"OFFLINE","ai":"STOPPED","issue":None,"persons_now":0,"vehicles_now":0,"animals_now":0,"total_persons":0,"total_vehicles":0,"total_animals":0,"person_presence_seconds":0,"vehicle_presence_seconds":0,"last_frame":None,"detector":detector.mode}
        self.prev_counts=(0,0); self.presence_start={"person":None,"vehicle":None}; self.presence_total={"person":0.0,"vehicle":0.0}; self.counted=set(); self.last_event={}; self.frame_no=0; self.last_frame_arr=None; self.last_frame_change=time.time(); self.last_health_write=0; self.last_health_issue=None; self.ring=deque(maxlen=75); self.raw_frame=None
    def source(self):
        s=str(self.camera.get("source") or "0"); typ=self.camera.get("type")
        if s.startswith("browser://"): return 0
        if typ=="browser" and s.isdigit(): return int(s)
        try: return int(s) if s.isdigit() else s
        except: return s
    def start(self):
        if self.thread and self.thread.is_alive(): return
        self.stop_event.clear(); self.thread=threading.Thread(target=self.run,daemon=True,name=f"cam-{self.camera['id']}"); self.thread.start()
    def stop(self):
        self.stop_event.set()
        if self.capture is not None: self.capture.release()
        with self.lock: self.latest_status.update({"running":False,"feed":"OFFLINE","ai":"STOPPED"})
    def refresh_camera(self,camera): self.camera=camera
    def status(self):
        with self.lock: return dict(self.latest_status)
    def jpeg(self):
        with self.lock: return self.latest_jpeg
    def save_snapshot(self,frame,event_type):
        ts=time.strftime("%Y%m%d_%H%M%S"); name=f"{self.camera['id']}_{event_type}_{ts}_{int(time.time()*1000)%1000:03d}.jpg"; path=EVIDENCE_DIR/name
        cv2.imwrite(str(path),frame); mirror(path,"evidence"); return f"/evidence/{name}"
    def save_evidence_crop(self,image,event_type):
        if image is None or image.size==0:return None
        ts=time.strftime("%Y%m%d_%H%M%S"); name=f"{self.camera['id']}_{event_type}_{ts}_{int(time.time()*1000)%1000:03d}.jpg"; path=EVIDENCE_DIR/name
        cv2.imwrite(str(path),image,[int(cv2.IMWRITE_JPEG_QUALITY),92]); mirror(path,"evidence"); return f"/evidence/{name}"
    def observe_vehicle(self,frame,track):
        x1,y1,x2,y2=map(int,track.bbox); h,w=frame.shape[:2]; x1=max(0,x1); y1=max(0,y1); x2=min(w,x2); y2=min(h,y2)
        crop=frame[y1:y2,x1:x2]
        if crop.size==0:return
        quality=float(cv2.Laplacian(cv2.cvtColor(crop,cv2.COLOR_BGR2GRAY),cv2.CV_64F).var())*max(1,crop.shape[0]*crop.shape[1])
        if quality>track.state.get("best_vehicle_quality",0):
            track.state["best_vehicle_quality"]=quality; track.state["best_vehicle_crop"]=crop.copy()
        if not ENABLE_ANPR or self.frame_no%5:return
        for plate_crop in self.detector.plate_candidates(crop):
            plate_quality=float(cv2.Laplacian(cv2.cvtColor(plate_crop,cv2.COLOR_BGR2GRAY),cv2.CV_64F).var())
            if plate_quality>track.state.get("best_plate_quality",0):
                track.state["best_plate_quality"]=plate_quality; track.state["best_plate_crop"]=plate_crop.copy()
            text=self.detector.read_plate(plate_crop)
            if text: track.state.setdefault("plate_votes",Counter())[text]+=1
        votes=track.state.get("plate_votes",Counter())
        if votes:
            plate,count=votes.most_common(1)[0]
            if count>=2: track.number_plate=plate
    def finalise_vehicle(self,track):
        vehicle_ref=self.save_evidence_crop(track.state.get("best_vehicle_crop"),"vehicle-exit")
        plate_ref=self.save_evidence_crop(track.state.get("best_plate_crop"),"number-plate")
        votes=track.state.get("plate_votes",Counter()); plate=track.number_plate or (votes.most_common(1)[0][0] if votes else None)
        if not vehicle_ref:return
        meta={"activity":"VEHICLE LEFT CAMERA VIEW","plate_snapshot_ref":plate_ref,"plate_confidence_frames":votes.get(plate,0) if plate else 0,"track_duration_seconds":round(time.time()-track.first_seen,1)}
        db.create_alert(self.camera["id"],"vehicle-exit","LOW","vehicle",f"T-{track.id}",track.global_track_id,track.vehicle_class,plate,None,vehicle_ref,meta)
    def appearance_signature(self,frame,track):
        x1,y1,x2,y2=map(int,track.bbox); h,w=frame.shape[:2]; x1=max(0,min(w-1,x1)); x2=max(x1+1,min(w,x2)); y1=max(0,min(h-1,y1)); y2=max(y1+1,min(h,y2)); crop=frame[y1:y2,x1:x2]
        if crop.size==0:return []
        hsv=cv2.cvtColor(crop,cv2.COLOR_BGR2HSV); hist=cv2.calcHist([hsv],[0,1],None,[8,8],[0,180,0,256]); hist=cv2.normalize(hist,hist).flatten()
        return [round(float(x),5) for x in hist]
    def record_clip(self,alert_id,pre_frames):
        try:
            name=f"{self.camera['id']}_{alert_id}.mp4"; path=CLIPS_DIR/name; frames=[f.copy() for f in pre_frames]
            end=time.time()+5.0; last=0.0
            while time.time()<end and not self.stop_event.is_set():
                if time.time()-last>=0.1:
                    with self.lock: fr=None if self.raw_frame is None else self.raw_frame.copy()
                    if fr is not None: frames.append(fr)
                    last=time.time()
                time.sleep(.03)
            if not frames:return
            h,w=frames[0].shape[:2]; writer=cv2.VideoWriter(str(path),cv2.VideoWriter_fourcc(*'mp4v'),10.0,(w,h))
            if not writer.isOpened(): return
            for fr in frames:
                if fr.shape[:2]!=(h,w): fr=cv2.resize(fr,(w,h))
                writer.write(fr)
            writer.release(); mirror(path,"clips"); db.attach_video_to_alert(alert_id,f"/clips/{name}")
        except Exception:
            pass
    def emit(self,event_type,severity,track,meta,frame):
        key=(event_type,track.id); now=time.time()
        if now-self.last_event.get(key,0)<EVENT_COOLDOWN.get(event_type,20): return
        self.last_event[key]=now
        snap=self.save_snapshot(frame,event_type)
        appearance=track.state.get("appearance") or self.appearance_signature(frame,track)
        gid=self.global_tracker.assign(self.camera["id"],track,appearance)
        a=db.create_alert(self.camera["id"],event_type,severity,track.label,f"T-{track.id}",gid,track.vehicle_class,track.number_plate,meta.get("direction"),snap,{**meta,"confidence":round(track.confidence,3)})
        if event_type in AUTO_INCIDENT: db.create_incident_from_alert(a)
        if event_type in AUTO_INCIDENT:
            pre=[f for ts,f in list(self.ring) if now-ts<=5]
            threading.Thread(target=self.record_clip,args=(a["alert_id"],pre),daemon=True).start()
    def annotate(self,frame,tracks,faces,rules):
        out=frame.copy(); h,w=out.shape[:2]
        for tr in tracks:
            if not tr.confirmed or tr.misses>2: continue
            x1,y1,x2,y2=map(int,tr.bbox); label=(tr.vehicle_class or tr.label).upper(); cv2.rectangle(out,(x1,y1),(x2,y2),(0,255,0),2); cv2.putText(out,f"{label} {tr.confidence:.2f} T-{tr.id}",(x1,max(18,y1-7)),cv2.FONT_HERSHEY_SIMPLEX,.55,(0,255,0),2)
        for x1,y1,x2,y2 in faces: cv2.rectangle(out,(x1,y1),(x2,y2),(255,180,0),2); cv2.putText(out,"FACE",(x1,max(18,y1-5)),cv2.FONT_HERSHEY_SIMPLEX,.5,(255,180,0),2)
        line=rules.get("border"); zone=rules.get("zone")
        if line:
            p1=(int(float(line.get('x1',0))*w),int(float(line.get('y1',0))*h)); p2=(int(float(line.get('x2',1))*w),int(float(line.get('y2',1))*h)); cv2.line(out,p1,p2,(0,0,255),3); cv2.putText(out,"VIRTUAL BORDER",p1,cv2.FONT_HERSHEY_SIMPLEX,.5,(0,0,255),2)
        if zone:
            x=int(float(zone.get('x',0))*w); y=int(float(zone.get('y',0))*h); zw=int(float(zone.get('w',0))*w); zh=int(float(zone.get('h',0))*h); cv2.rectangle(out,(x,y),(x+zw,y+zh),(0,165,255),3); cv2.putText(out,"RESTRICTED ZONE",(x,max(18,y-6)),cv2.FONT_HERSHEY_SIMPLEX,.5,(0,165,255),2)
        return out
    def enhance_low_light(self,frame):
        """Improve usable shadow detail for analytics; an IR camera is still required in complete darkness."""
        lab=cv2.cvtColor(frame,cv2.COLOR_BGR2LAB); l,a,b=cv2.split(lab)
        l=cv2.createCLAHE(clipLimit=2.4,tileGridSize=(8,8)).apply(l)
        enhanced=cv2.cvtColor(cv2.merge((l,a,b)),cv2.COLOR_LAB2BGR)
        return cv2.convertScaleAbs(enhanced,alpha=1.12,beta=5)
    def run(self):
        with self.lock:self.latest_status.update({"running":True,"feed":"CONNECTING","ai":"STARTING","issue":None})
        failures=0
        while not self.stop_event.is_set():
            if self.capture is None or not self.capture.isOpened():
                self.capture=cv2.VideoCapture(self.source())
                self.capture.set(cv2.CAP_PROP_BUFFERSIZE,1)
                if not self.capture.isOpened():
                    failures+=1; self.health("OFFLINE","STOPPED","CAMERA_OFFLINE"); time.sleep(min(5,1+failures)); continue
                failures=0
            ok,frame=self.capture.read()
            if not ok or frame is None:
                self.health("OFFLINE","STOPPED","FRAME_READ_FAILED"); self.capture.release(); time.sleep(1); continue
            self.frame_no+=1; now=time.time();
            with self.lock: self.raw_frame=frame.copy()
            if not self.ring or now-self.ring[-1][0]>=0.1: self.ring.append((now,frame.copy()))
            brightness=float(np.mean(cv2.cvtColor(frame,cv2.COLOR_BGR2GRAY)))
            camera=db.get_camera(self.camera["id"]) or self.camera; rules=(camera.get("rules") or {})
            if rules.get("nightMode") and brightness<95:
                frame=self.enhance_low_light(frame)
                brightness=float(np.mean(cv2.cvtColor(frame,cv2.COLOR_BGR2GRAY)))
            gray=cv2.resize(cv2.cvtColor(frame,cv2.COLOR_BGR2GRAY),(64,36))
            if self.last_frame_arr is not None and float(np.mean(cv2.absdiff(gray,self.last_frame_arr)))>1.0:self.last_frame_change=now
            self.last_frame_arr=gray
            issue=None
            if now-self.last_frame_change>8: issue="FROZEN_FEED"
            elif brightness<8: issue="CAMERA_OBSTRUCTED"
            blur=float(cv2.Laplacian(cv2.cvtColor(frame,cv2.COLOR_BGR2GRAY),cv2.CV_64F).var())
            if blur<18 and issue is None: issue="CAMERA_BLUR"
            try:
                if self.frame_no%DETECT_EVERY_N==0:
                    detections=self.detector.detect(frame)
                    tracks=self.tracker.update(detections)
                    expired=list(self.tracker.expired)
                    anomaly=self.detector.anomaly_score(frame)
                else:
                    tracks=list(self.tracker.tracks.values())
                    expired=[]
                    anomaly=None
                confirmed=[t for t in tracks if t.confirmed and t.misses<=2]
                for t in confirmed:
                    if t.label=="vehicle": self.observe_vehicle(frame,t)
                for t in expired:
                    if t.label=="vehicle" and t.confirmed: self.finalise_vehicle(t)
                # Count each confirmed local track once.
                for t in confirmed:
                    k=(t.label,t.id)
                    if k not in self.counted:
                        self.counted.add(k); t.state["appearance"]=self.appearance_signature(frame,t); self.global_tracker.assign(self.camera["id"],t,t.state["appearance"])
                        if t.label=="person": self.latest_status["total_persons"]+=1; self.emit("human","LOW",t,{},frame)
                        elif t.label=="vehicle": self.latest_status["total_vehicles"]+=1; self.emit("vehicle","MEDIUM",t,{},frame)
                        elif t.label=="animal": self.latest_status["total_animals"]+=1; self.emit("animal","LOW",t,{"animal_class":t.vehicle_class},frame)
                        elif t.label=="gun": self.emit("gun-detected","CRITICAL",t,{"requires":"weapon-capable custom YOLO model"},frame)
                        elif t.label=="drone": self.emit("drone-detected","HIGH",t,{"requires":"drone-capable custom YOLO model"},frame)
                        db.save_detection(self.camera["id"],{"track_id":f"T-{t.id}","global_track_id":t.global_track_id,"object_type":t.label,"vehicle_class":t.vehicle_class,"number_plate":t.number_plate,"confidence":t.confidence,"first_seen":db.now_iso(),"last_seen":db.now_iso()})
                persons=sum(1 for t in confirmed if t.label=="person"); vehicles=sum(1 for t in confirmed if t.label=="vehicle"); animals=sum(1 for t in confirmed if t.label=="animal")
                self.update_presence(persons,vehicles,now)
                for et,sev,tr,meta in self.rules.events(confirmed,rules,frame.shape,brightness): self.emit(et,sev,tr,meta,frame)
                faces=self.detector.faces(frame) if ENABLE_FACE_DETECTION and self.frame_no%12==0 else []
                annotated=self.annotate(frame,confirmed,faces,rules)
                ok2,jpg=cv2.imencode('.jpg',annotated,[int(cv2.IMWRITE_JPEG_QUALITY),STREAM_JPEG_QUALITY])
                if ok2:
                    with self.lock:
                        self.latest_jpeg=jpg.tobytes()
                        status={"running":True,"feed":"ONLINE" if not issue else "WARNING","ai":"ACTIVE","issue":issue,"persons_now":persons,"vehicles_now":vehicles,"animals_now":animals,"last_frame":db.now_iso(),"brightness":round(brightness,1),"blur_score":round(blur,1)}
                        if anomaly: status["anomaly"]={**anomaly,"mode":"research-unconfigured"}
                        self.latest_status.update(status)
                self.health("ONLINE" if not issue else "WARNING","ACTIVE",issue)
            except Exception as exc:
                with self.lock:self.latest_status.update({"ai":"ERROR","issue":"AI_ERROR","error":str(exc)[:180]})
                self.health("ONLINE","ERROR","AI_ERROR",{"error":str(exc)[:180]}); time.sleep(.2)
        if self.capture is not None:self.capture.release()
    def update_presence(self,p,v,now):
        for key,count,field in (("person",p,"person_presence_seconds"),("vehicle",v,"vehicle_presence_seconds")):
            if count>0 and self.presence_start[key] is None:
                self.presence_start[key]=now
            if count==0 and self.presence_start[key] is not None:
                self.presence_total[key]+=now-self.presence_start[key]
                self.presence_start[key]=None
            active=(now-self.presence_start[key]) if self.presence_start[key] is not None else 0.0
            self.latest_status[field]=self.presence_total[key]+active
        self.prev_counts=(p,v)
    def health(self,feed,ai,issue=None,meta=None):
        now=time.time()
        if issue != self.last_health_issue:
            if issue:
                mapping={
                    "CAMERA_OFFLINE":("camera-offline","HIGH"),
                    "FRAME_READ_FAILED":("camera-offline","HIGH"),
                    "FROZEN_FEED":("camera-frozen","HIGH"),
                    "CAMERA_OBSTRUCTED":("camera-obstructed","HIGH"),
                    "CAMERA_BLUR":("camera-blur","MEDIUM"),
                    "AI_ERROR":("ai-error","HIGH"),
                }
                if issue in mapping:
                    event_type,severity=mapping[issue]
                    snap=None
                    if issue not in {"CAMERA_OFFLINE","FRAME_READ_FAILED","AI_ERROR"}:
                        with self.lock: fr=None if self.raw_frame is None else self.raw_frame.copy()
                        if fr is not None: snap=self.save_snapshot(fr,event_type)
                    db.create_alert(self.camera["id"],event_type,severity,snapshot_ref=snap,metadata={"health_issue":issue,**(meta or {})})
            self.last_health_issue=issue
        if now-self.last_health_write>5:
            db.save_health(self.camera["id"],feed,ai,issue,meta); self.last_health_write=now


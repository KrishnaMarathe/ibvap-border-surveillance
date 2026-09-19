from __future__ import annotations
import uuid
from datetime import datetime, timezone
import numpy as np
from .. import database as db

def _parse(ts):
    try:return datetime.fromisoformat(ts.replace('Z','+00:00')).timestamp()
    except:return 0.0

def _cosine(a,b):
    try:
        x=np.asarray(a,dtype=np.float32); y=np.asarray(b,dtype=np.float32)
        n=float(np.linalg.norm(x)*np.linalg.norm(y))
        return float(np.dot(x,y)/n) if n else 0.0
    except:return 0.0

class GlobalTracker:
    """Conservative cross-camera correlation.

    Exact ANPR plate matches are strongest. A very high-threshold colour histogram may correlate
    a person/vehicle appearance across different cameras for the SIH prototype. It is not biometric
    identity recognition and should be replaced with a proper Re-ID model in production.
    """
    def assign(self,camera_id,track,appearance=None):
        # A newly read plate can upgrade a previously provisional global track to the known plate track.
        plate_match=None
        if track.number_plate:
            plate_match=db.row("SELECT global_track_id FROM global_tracks WHERE number_plate=? ORDER BY last_seen_at DESC LIMIT 1",(track.number_plate,))
        if track.global_track_id and plate_match and plate_match['global_track_id']!=track.global_track_id:
            track.global_track_id=plate_match['global_track_id']
        if track.global_track_id:
            meta={"last_camera":camera_id,"appearance":appearance or track.state.get('appearance') or [],"correlation_method":"existing-track","match_confidence":1.0}
            db.upsert_global_track(track.global_track_id,track.label,track.vehicle_class,track.number_plate,meta)
            return track.global_track_id
        gid=None; match_conf=1.0; method='new'
        if plate_match:
            gid=plate_match['global_track_id']; method='plate'; match_conf=1.0
        if not gid and appearance:
            now=datetime.now(timezone.utc).timestamp(); best=(0.0,None)
            for g in db.global_candidates(track.label,60):
                meta=g.get('metadata') or {}; last_cam=meta.get('last_camera')
                if not last_cam or last_cam==camera_id: continue
                gap=now-_parse(g.get('last_seen_at',''))
                if gap<2 or gap>120: continue
                if track.label=='vehicle' and track.vehicle_class and g.get('vehicle_class') and track.vehicle_class!=g.get('vehicle_class'): continue
                score=_cosine(appearance,meta.get('appearance') or [])
                threshold=0.975 if track.label=='person' else 0.955
                if score>=threshold and score>best[0]: best=(score,g['global_track_id'])
            if best[1]: gid=best[1]; match_conf=best[0]; method='appearance-prototype'
        if not gid: gid='MCT-'+uuid.uuid4().hex[:10].upper()
        track.global_track_id=gid; track.state['appearance']=appearance or track.state.get('appearance') or []
        meta={"last_camera":camera_id,"appearance":track.state['appearance'],"correlation_method":method,"match_confidence":round(match_conf,4)}
        db.upsert_global_track(gid,track.label,track.vehicle_class,track.number_plate,meta)
        db.add_track_observation(gid,camera_id,f"T-{track.id}",match_conf,{"vehicle_class":track.vehicle_class,"method":method,"detection_confidence":track.confidence})
        return gid

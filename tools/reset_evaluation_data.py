"""Reset locally recorded operational data and load controlled IBVAP evaluation records."""
from __future__ import annotations
import argparse, shutil, sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend import database as db
from backend.config import CLIPS_DIR, EVIDENCE_DIR
from backend.preview_feed import jpeg as preview_jpeg

CAMERAS=[
 {"id":"CAM-BOP-01","name":"North Perimeter Watch","type":"preview","source":"evaluation://north","state":"Uttarakhand","district":"Pithoragarh","frontier":"Ranikhet","bopId":"BOP-001","latitude":29.579,"longitude":80.221,"note":"North perimeter approach","rules":{"line_crossing":{"enabled":True}}},
 {"id":"CAM-BOP-02","name":"East Fence Corridor","type":"preview","source":"evaluation://east","state":"Uttarakhand","district":"Pithoragarh","frontier":"Ranikhet","bopId":"BOP-001","latitude":29.578,"longitude":80.226,"note":"East fence corridor","rules":{"line_crossing":{"enabled":True},"restricted_zones":[{"name":"East fence sector"}]}},
 {"id":"CAM-BOP-03","name":"Gate Observation","type":"preview","source":"evaluation://gate","state":"Uttarakhand","district":"Pithoragarh","frontier":"Ranikhet","bopId":"BOP-001","latitude":29.576,"longitude":80.223,"note":"BOP entry and vehicle check","rules":{}},
 {"id":"CAM-BOP-04","name":"Patrol Road View","type":"preview","source":"evaluation://patrol","state":"Uttarakhand","district":"Pithoragarh","frontier":"Ranikhet","bopId":"BOP-001","latitude":29.574,"longitude":80.219,"note":"Patrol road approach","rules":{}},
 {"id":"CAM-BOP-21","name":"Kali River Sector","type":"preview","source":"evaluation://river","state":"Uttarakhand","district":"Champawat","frontier":"Ranikhet","bopId":"BOP-021","latitude":29.338,"longitude":80.091,"note":"River-side observation","rules":{"line_crossing":{"enabled":True}}},
 {"id":"CAM-BOP-38","name":"Banbasa Transit Gate","type":"preview","source":"evaluation://transit","state":"Uttarakhand","district":"Champawat","frontier":"Ranikhet","bopId":"BOP-038","latitude":28.992,"longitude":80.079,"note":"Transit gate","rules":{}},
 {"id":"CAM-BIH-11","name":"Valmiki Forest Corridor","type":"preview","source":"evaluation://forest","state":"Bihar","district":"West Champaran","frontier":"Patna","bopId":"BOP-111","latitude":27.427,"longitude":84.159,"note":"Forest corridor","rules":{}},
 {"id":"CAM-WB-07","name":"Siliguri Border Road","type":"preview","source":"evaluation://road","state":"West Bengal","district":"Darjeeling","frontier":"Siliguri","bopId":"BOP-207","latitude":26.727,"longitude":88.395,"note":"Border road","rules":{}},
]
EXTRA_BOPS=[
 ("BOP-051","Dharchula","Uttarakhand","Pithoragarh","Ranikhet",30.294,80.599,"Mountain approach"),
 ("BOP-062","Munsiyari","Uttarakhand","Pithoragarh","Ranikhet",30.067,80.239,"High-altitude corridor"),
 ("BOP-091","Maharajganj","Uttar Pradesh","Maharajganj","Lucknow",27.143,83.561,"Border road sector"),
 ("BOP-102","Siddharthnagar","Uttar Pradesh","Siddharthnagar","Lucknow",27.274,83.123,"Transit sector"),
 ("BOP-124","Raxaul","Bihar","East Champaran","Patna",26.985,84.843,"Checkpoint sector"),
 ("BOP-231","Rangpo","Sikkim","Gangtok","Siliguri",27.176,88.534,"Hillside corridor"),
 ("BOP-301","Dhubri","Assam","Dhubri","Guwahati",26.020,89.972,"Riverine sector"),
 ("BOP-401","Kibithu","Arunachal Pradesh","Anjaw","Tezpur",28.110,97.035,"Eastern frontier sector"),
]
for bop,place,state,district,frontier,lat,lng,note in EXTRA_BOPS:
 CAMERAS.extend([
  {"id":f"CAM-{bop[4:]}-01","name":f"{place} Perimeter","type":"preview","source":f"evaluation://{bop.lower()}-perimeter","state":state,"district":district,"frontier":frontier,"bopId":bop,"latitude":lat,"longitude":lng,"note":note,"rules":{"line_crossing":{"enabled":True}}},
  {"id":f"CAM-{bop[4:]}-02","name":f"{place} Access Route","type":"preview","source":f"evaluation://{bop.lower()}-route","state":state,"district":district,"frontier":frontier,"bopId":bop,"latitude":lat+.008,"longitude":lng+.008,"note":f"{note} access route","rules":{}},
 ])
def clear():
 for table in ("announcement_reads","announcements","incident_dispatches","incident_timeline","incident_notes","incidents","alerts","track_observations","global_tracks","detections","camera_health","audit_log","cameras"): db.execute(f"DELETE FROM {table}")
 for folder in (EVIDENCE_DIR,CLIPS_DIR):
  if folder.exists():
   for item in folder.iterdir(): shutil.rmtree(item) if item.is_dir() else item.unlink()
  folder.mkdir(parents=True,exist_ok=True)
def seed():
 for item in CAMERAS: db.create_camera(item)
 states={"CAM-BOP-01":("ONLINE","ONLINE",None),"CAM-BOP-02":("ONLINE","ONLINE",None),"CAM-BOP-03":("ONLINE","ONLINE",None),"CAM-BOP-04":("WARNING","ONLINE","MAINTENANCE"),"CAM-BOP-21":("ONLINE","ONLINE",None),"CAM-BOP-38":("OFFLINE","WAITING","LINK DEGRADED"),"CAM-BIH-11":("ONLINE","ONLINE",None),"CAM-WB-07":("ONLINE","ONLINE",None)}
 for camera in CAMERAS:
  feed,ai,issue=states.get(camera["id"],("ONLINE","ONLINE",None)); db.save_health(camera["id"],feed,ai,issue,{"evaluation":True})
 events=[("CAM-BOP-02","virtual-fence-intrusion","CRITICAL","human","TRK-74021","GTRK-4021",None,None,"A_TO_B"),("CAM-BOP-03","vehicle","HIGH","vehicle","TRK-74048","GTRK-4048","car","UK08AB2741","A_TO_B"),("CAM-BOP-04","animal","LOW","animal","TRK-74056","GTRK-4056",None,None,None),("CAM-BOP-21","restricted-zone-entry","HIGH","human","TRK-74111","GTRK-4111",None,None,"B_TO_A"),("CAM-BOP-38","camera-offline","HIGH",None,None,None,None,None,None),("CAM-BIH-11","night-movement","MEDIUM","human","TRK-74175","GTRK-4175",None,None,None),("CAM-WB-07","vehicle","MEDIUM","vehicle","TRK-74203","GTRK-4203","truck","WB74K6238",None)]
 ids=[]
 for index,(camera,event,severity,obj,track,gid,vehicle,plate,direction) in enumerate(events,1):
  filename=f"evaluation-alert-{index:02d}.jpg"
  (EVIDENCE_DIR/filename).write_bytes(preview_jpeg(next(item["name"] for item in CAMERAS if item["id"]==camera),camera,index*19))
  snapshot=f"/evidence/{filename}"
  alert=db.create_alert(camera,event,severity,obj,track,gid,vehicle,plate,direction,snapshot_ref=snapshot,metadata={"evaluation":True,"confidence":.89,"plate_confidence_frames":4 if plate else 0}); ids.append(alert["alert_id"])
  if gid:
   db.upsert_global_track(gid,obj or "unknown",vehicle,plate,{"evaluation":True}); db.add_track_observation(gid,camera,track,.89,{"evaluation":True}); db.save_detection(camera,{"track_id":track,"global_track_id":gid,"object_type":obj,"vehicle_class":vehicle,"number_plate":plate,"confidence":.89,"first_seen":db.now_iso(),"last_seen":db.now_iso(),"metadata":{"evaluation":True}})
 for index in (0,1,3):
  incident=db.create_incident_from_alert(db.get_alert(ids[index])); db.add_timeline(incident["incident_id"],"Incident created","SYSTEM","Evaluation workflow")
  if index==0:
   db.acknowledge_incident(incident["incident_id"],"BOP001"); db.create_dispatch(incident["incident_id"],{"assigned_to":"Patrol Unit Alpha","resource_type":"Rapid response unit","eta_minutes":8,"notes":"Verify north perimeter fence crossing"},"BOP001")
 db.create_announcement({"title":"Sector readiness review","message":"Confirm camera health and response availability before the next watch cycle.","priority":"OPERATIONAL","target_role":None,"acknowledgement_required":True},"FHQ001")
 db.add_audit("FHQ001","evaluation_environment_prepared","system",details={"cameras":len(CAMERAS),"alerts":len(events)})
if __name__=="__main__":
 parser=argparse.ArgumentParser(); parser.add_argument("--confirm-reset",action="store_true"); args=parser.parse_args()
 if not args.confirm_reset: raise SystemExit("Refusing reset. Re-run with --confirm-reset.")
 db.init_db(); clear(); seed(); print(f"Reset complete: {len(CAMERAS)} cameras, controlled alerts, incidents and health records created.")

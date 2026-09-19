from __future__ import annotations
import threading
import cv2
from .ai.detector import Detector
from .camera_worker import CameraWorker
from . import database as db

class CameraManager:
    def __init__(self): self.detector=Detector(); self.workers={}; self.lock=threading.RLock()
    def get(self,camera_id):
        with self.lock:
            cam=db.get_camera(camera_id)
            if not cam:return None
            w=self.workers.get(camera_id)
            if not w:self.workers[camera_id]=w=CameraWorker(cam,self.detector)
            else:w.refresh_camera(cam)
            return w
    def start(self,camera_id):
        w=self.get(camera_id)
        if not w:return False
        w.start(); return True
    def stop(self,camera_id):
        with self.lock:
            w=self.workers.get(camera_id)
            if w:w.stop()
        return True
    def stop_all(self):
        for w in list(self.workers.values()):w.stop()
    def status(self,camera_id):
        w=self.get(camera_id); return w.status() if w else None
    def probe(self, source: str, source_type: str = "browser"):
        raw=0 if source_type=="browser" or str(source).startswith("browser://") else (int(source) if str(source).isdigit() else source)
        capture=cv2.VideoCapture(raw)
        try:
            if not capture.isOpened(): return {"ok":False,"message":"Camera source could not be opened"}
            ok,frame=capture.read()
            if not ok or frame is None:return {"ok":False,"message":"Camera opened but did not return a frame"}
            height,width=frame.shape[:2]
            return {"ok":True,"message":"Camera connection verified","width":width,"height":height}
        finally: capture.release()

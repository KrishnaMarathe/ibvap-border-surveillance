from __future__ import annotations
import os, re, shutil, threading
from dataclasses import dataclass
from typing import List, Tuple
import cv2, numpy as np
from ..config import CONFIDENCE, PERSON_CONFIDENCE, VEHICLE_CONFIDENCE, ANIMAL_CONFIDENCE, GUN_CONFIDENCE, DRONE_CONFIDENCE, YOLO_MODEL, PLATE_MODEL, PLATE_CONFIDENCE, YOLO_IMAGE_SIZE, ENABLE_ANPR, ENABLE_PADDLE_OCR, TESSERACT_PATH, UCSD_ANOMALY_MODEL, ENABLE_UCSD_ANOMALY_SCORING, WEAPON_MODEL, DRONE_MODEL, ENABLE_WEAPON_DETECTION, ENABLE_DRONE_DETECTION
from .anomaly import UCSDAnomalyScorer

VEHICLE_NAMES={"car","truck","bus","motorcycle","bicycle"}
ANIMAL_NAMES={"dog","cat","horse","sheep","cow","elephant","bear","zebra","giraffe"}
GUN_NAMES={"gun","weapon","firearm","rifle","pistol","handgun"}
DRONE_NAMES={"drone","uav","quadcopter"}

@dataclass
class Detection:
    label: str
    confidence: float
    bbox: Tuple[int,int,int,int]
    vehicle_class: str|None=None

class Detector:
    """YOLO when ultralytics is installed; OpenCV HOG person detector as an offline fallback."""
    def __init__(self):
        self.mode="opencv-hog"
        self.model=None
        self.plate_model=None
        self.weapon_model=None
        self.drone_model=None
        self.inference_lock=threading.Lock()
        try:
            from ultralytics import YOLO
            self.model=YOLO(YOLO_MODEL)
            self.mode="ultralytics-yolo"
            if PLATE_MODEL.is_file():
                try: self.plate_model=YOLO(str(PLATE_MODEL))
                except Exception: self.plate_model=None
            if ENABLE_WEAPON_DETECTION and WEAPON_MODEL.is_file():
                try: self.weapon_model=YOLO(str(WEAPON_MODEL))
                except Exception: self.weapon_model=None
            if ENABLE_DRONE_DETECTION and DRONE_MODEL.is_file():
                try: self.drone_model=YOLO(str(DRONE_MODEL))
                except Exception: self.drone_model=None
        except Exception:
            self.hog=cv2.HOGDescriptor(); self.hog.setSVMDetector(cv2.HOGDescriptor_getDefaultPeopleDetector())
        cascade=cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
        self.face=cv2.CascadeClassifier(cascade)
        self.tesseract_path = TESSERACT_PATH if os.path.isfile(TESSERACT_PATH) else shutil.which("tesseract")
        self.tesseract = ENABLE_ANPR and self.tesseract_path is not None
        self.paddle_ocr = None
        self.paddle_checked = not ENABLE_PADDLE_OCR
        self.paddle_lock = threading.Lock()
        # UCSD is a research anomaly model.  It may report a score when enabled,
        # but it never replaces YOLO object detections or generates alerts.
        self.anomaly_scorer = UCSDAnomalyScorer(UCSD_ANOMALY_MODEL) if ENABLE_UCSD_ANOMALY_SCORING else None

    def anomaly_score(self, frame):
        return self.anomaly_scorer.score(frame) if self.anomaly_scorer else None

    def _plate_text(self, value):
        """Extract an Indian plate-shaped string from PaddleOCR result variants."""
        if isinstance(value, str):
            text = re.sub(r"[^A-Z0-9]", "", value.upper())
            found = re.search(r"[A-Z]{2}[0-9]{1,2}[A-Z]{1,3}[0-9]{3,4}", text)
            return found.group(0) if found else None
        if isinstance(value, dict):
            for child in value.values():
                result = self._plate_text(child)
                if result: return result
        if isinstance(value, (list, tuple)):
            for child in value:
                result = self._plate_text(child)
                if result: return result
        return None

    def _read_plate_paddle(self, crop):
        if self.paddle_checked and self.paddle_ocr is None: return None
        with self.paddle_lock:
            try:
                if not self.paddle_checked:
                    from paddleocr import PaddleOCR
                    # Disable oneDNN: current Windows Paddle builds can raise a
                    # ConvertPirAttribute runtime error with it enabled.
                    self.paddle_ocr = PaddleOCR(lang="en", use_doc_orientation_classify=False, use_doc_unwarping=False, use_textline_orientation=False, enable_mkldnn=False)
                    self.paddle_checked = True
                if self.paddle_ocr is None: return None
                output = self.paddle_ocr.predict(crop) if hasattr(self.paddle_ocr, "predict") else self.paddle_ocr.ocr(crop)
                return self._plate_text(list(output) if output is not None else [])
            except Exception:
                self.paddle_checked = True
                self.paddle_ocr = None
                return None

    def detect(self, frame, image_size: int | None = None, include_specialists: bool = True)->List[Detection]:
        if self.model is not None:
            out=[]
            # One shared model serves all camera workers. Locking inference avoids competing GPU/CPU calls.
            with self.inference_lock: results=self.model.predict(frame,conf=CONFIDENCE,imgsz=image_size or YOLO_IMAGE_SIZE,verbose=False)
            for r in results:
                names=r.names
                if r.boxes is None: continue
                for b in r.boxes:
                    cls=int(b.cls[0]); name=str(names[cls]).lower(); conf=float(b.conf[0])
                    if name!="person" and name not in VEHICLE_NAMES and name not in ANIMAL_NAMES and name not in GUN_NAMES and name not in DRONE_NAMES: continue
                    x1,y1,x2,y2=[int(v) for v in b.xyxy[0].tolist()]
                    label="person" if name=="person" else ("vehicle" if name in VEHICLE_NAMES else ("animal" if name in ANIMAL_NAMES else ("gun" if name in GUN_NAMES else "drone")))
                    threshold={"person":PERSON_CONFIDENCE,"vehicle":VEHICLE_CONFIDENCE,"animal":ANIMAL_CONFIDENCE,"gun":GUN_CONFIDENCE,"drone":DRONE_CONFIDENCE}[label]
                    if conf < threshold: continue
                    # Avoid alerting on very small compression artefacts while keeping
                    # distant border activity visible to the operator.
                    if x2 <= x1 or y2 <= y1 or (x2-x1)*(y2-y1) < 160: continue
                    out.append(Detection(label,conf,(x1,y1,x2,y2),None if label=="person" else name))
            # Specialist models are run alongside the general detector.  They
            # are intentionally optional because their weight files are not
            # part of COCO and a missing model must never create fake alerts.
            for specialist, label, threshold in ((self.weapon_model, "gun", GUN_CONFIDENCE), (self.drone_model, "drone", DRONE_CONFIDENCE)) if include_specialists else ():
                if specialist is None:
                    continue
                try:
                    with self.inference_lock: specialised = specialist.predict(frame, conf=threshold, imgsz=image_size or YOLO_IMAGE_SIZE, verbose=False)
                    for result in specialised:
                        if result.boxes is None:
                            continue
                        for box in result.boxes:
                            confidence=float(box.conf[0])
                            x1,y1,x2,y2=[int(v) for v in box.xyxy[0].tolist()]
                            if confidence >= threshold and x2>x1 and y2>y1 and (x2-x1)*(y2-y1)>=80:
                                out.append(Detection(label, confidence, (x1,y1,x2,y2), label))
                except Exception:
                    continue
            return out
        # Fallback: real person detection only; vehicle detection needs a YOLO model.
        h,w=frame.shape[:2]; scale=min(1.0,720/max(w,1)); small=cv2.resize(frame,None,fx=scale,fy=scale) if scale<1 else frame
        rects,weights=self.hog.detectMultiScale(small,winStride=(8,8),padding=(8,8),scale=1.05)
        out=[]
        for (x,y,bw,bh),weight in zip(rects,weights):
            conf=min(0.99,max(0.50,float(weight)/2.0));
            if conf<CONFIDENCE: continue
            if scale<1: x,y,bw,bh=[int(v/scale) for v in (x,y,bw,bh)]
            out.append(Detection("person",conf,(x,y,x+bw,y+bh)))
        return out

    def faces(self, frame):
        gray=cv2.cvtColor(frame,cv2.COLOR_BGR2GRAY)
        faces=self.face.detectMultiScale(gray,1.15,5,minSize=(32,32))
        return [(int(x),int(y),int(x+w),int(y+h)) for x,y,w,h in faces]

    def read_plate(self, crop):
        if crop is None or crop.size==0: return None
        paddle_text = self._read_plate_paddle(crop)
        if paddle_text: return paddle_text
        if not self.tesseract: return None
        try:
            import pytesseract
            if self.tesseract_path: pytesseract.pytesseract.tesseract_cmd = self.tesseract_path
            gray=cv2.cvtColor(crop,cv2.COLOR_BGR2GRAY)
            gray=cv2.bilateralFilter(gray,9,75,75)
            gray=cv2.resize(gray,None,fx=3,fy=3,interpolation=cv2.INTER_CUBIC)
            _,threshold=cv2.threshold(gray,0,255,cv2.THRESH_BINARY+cv2.THRESH_OTSU)
            text=pytesseract.image_to_string(threshold,config="--psm 7 -c tessedit_char_whitelist=ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789")
            text=re.sub(r"[^A-Z0-9]","",text.upper())
            # Common Indian plate shape; intentionally conservative.
            m=re.search(r"[A-Z]{2}[0-9]{1,2}[A-Z]{1,3}[0-9]{3,4}",text)
            return m.group(0) if m else None
        except Exception:
            return None

    def plate_candidates(self, vehicle_crop):
        """Return likely plate crops from a vehicle image when a dedicated plate model is unavailable."""
        if vehicle_crop is None or vehicle_crop.size==0: return []
        if self.plate_model is not None:
            out=[]
            try:
                with self.inference_lock: result=self.plate_model.predict(vehicle_crop,conf=PLATE_CONFIDENCE,imgsz=YOLO_IMAGE_SIZE,verbose=False)[0]
                if result.boxes is not None:
                    h,w=vehicle_crop.shape[:2]
                    for box in result.boxes:
                        x1,y1,x2,y2=[int(v) for v in box.xyxy[0].tolist()]
                        x1=max(0,x1); y1=max(0,y1); x2=min(w,x2); y2=min(h,y2)
                        crop=vehicle_crop[y1:y2,x1:x2]
                        if crop.size: out.append(crop)
            except Exception: pass
            if out:return out
        h,w=vehicle_crop.shape[:2]
        if w<80 or h<40: return []
        gray=cv2.cvtColor(vehicle_crop,cv2.COLOR_BGR2GRAY)
        gray=cv2.bilateralFilter(gray,7,50,50)
        edges=cv2.Canny(gray,60,180)
        contours,_=cv2.findContours(edges,cv2.RETR_LIST,cv2.CHAIN_APPROX_SIMPLE)
        candidates=[]
        for contour in contours:
            x,y,cw,ch=cv2.boundingRect(contour); ratio=cw/max(ch,1); area=cw*ch
            if not (2.0<=ratio<=6.5 and area>=max(500,(w*h)*.002) and cw>=50): continue
            # Plates are normally in the lower two thirds of a front/rear vehicle view.
            if y < h*.18: continue
            pad=max(2,int(ch*.12)); x1=max(0,x-pad); y1=max(0,y-pad); x2=min(w,x+cw+pad); y2=min(h,y+ch+pad)
            candidates.append(vehicle_crop[y1:y2,x1:x2])
        candidates=sorted(candidates,key=lambda c:c.shape[0]*c.shape[1],reverse=True)[:3]
        # Fallback: OCR the central lower portion of the detected vehicle if glare or blur hides contours.
        x1=int(w*.12); x2=int(w*.88); y1=int(h*.38); y2=int(h*.90)
        fallback=vehicle_crop[y1:y2,x1:x2]
        if fallback.size and not candidates: candidates.append(fallback)
        return candidates


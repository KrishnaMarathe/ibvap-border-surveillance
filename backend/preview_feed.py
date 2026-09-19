"""Generated feed used only by the public evaluation workspace."""
from __future__ import annotations
from datetime import datetime
import cv2
import numpy as np

def jpeg(camera_name: str, camera_id: str, frame_no: int) -> bytes:
    image=np.zeros((720,1280,3),dtype=np.uint8); image[:]=[30,49,60]
    cv2.rectangle(image,(0,0),(1280,190),(68,88,101),-1)
    cv2.fillPoly(image,[np.array([[0,720],[1280,720],[810,190],[490,190]],np.int32)],(59,72,70))
    for y in range(240,721,85): cv2.line(image,(0,y),(1280,y),(83,105,99),1)
    for x in range(0,1280,140): cv2.line(image,(x,720),(640,190),(83,105,99),1)
    shift=(frame_no*7)%380; px=310+shift; py=445
    cv2.rectangle(image,(px,py),(px+118,py+88),(36,146,232),2); cv2.putText(image,"VEHICLE 0.91",(px,py-10),cv2.FONT_HERSHEY_SIMPLEX,.62,(36,146,232),2)
    hx=810-(frame_no*3)%220; hy=358
    cv2.rectangle(image,(hx,hy),(hx+48,hy+128),(85,226,153),2); cv2.putText(image,"PERSON 0.88",(hx-20,hy-10),cv2.FONT_HERSHEY_SIMPLEX,.58,(85,226,153),2)
    cv2.rectangle(image,(22,22),(390,110),(9,20,33),-1); cv2.rectangle(image,(22,22),(390,110),(117,179,157),1)
    cv2.putText(image,"EVALUATION CAMERA",(38,52),cv2.FONT_HERSHEY_SIMPLEX,.55,(117,179,157),2); cv2.putText(image,camera_name[:34],(38,82),cv2.FONT_HERSHEY_SIMPLEX,.68,(242,249,255),2)
    cv2.putText(image,f"{camera_id}  {datetime.now().strftime('%Y-%m-%d  %H:%M:%S')}",(930,685),cv2.FONT_HERSHEY_SIMPLEX,.48,(235,245,250),1)
    ok,encoded=cv2.imencode(".jpg",image,[int(cv2.IMWRITE_JPEG_QUALITY),82]); return encoded.tobytes() if ok else b""

"""
Check that this Python can use the camera.

On macOS, running this from Terminal triggers the one-time
"Terminal would like to access the camera" prompt. The request has to come
from the main thread, which is why the web server can't trigger it itself.
"""
import sys
import time

import cv2

from utils.camera_utils import open_local_camera, IS_MAC

camera_id = int(sys.argv[1]) if len(sys.argv) > 1 else 0

cap, error = open_local_camera(camera_id)
if cap is None and IS_MAC:
    # First run: macOS may still be showing the permission prompt.
    print("Waiting for camera permission (click OK on the macOS prompt if it appears)...")
    for _ in range(15):
        time.sleep(2)
        cap, error = open_local_camera(camera_id)
        if cap is not None:
            break

if cap is None:
    print(f"[CAMERA] NOT available: {error}")
    sys.exit(1)

w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
cap.release()
print(f"[CAMERA] OK: camera {camera_id} works ({w}x{h})")

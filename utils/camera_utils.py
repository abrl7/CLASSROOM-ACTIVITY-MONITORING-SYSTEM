"""
Cross-platform helpers for opening local cameras.

On macOS the Python process can only use the camera after the app that
launched it (Terminal, iTerm, VS Code, ...) has been granted Camera access in
System Settings > Privacy & Security > Camera. Without it OpenCV silently
fails to open the device, so we return a clear hint instead.
"""
import sys
import threading
from urllib.parse import urlparse

import cv2

IS_MAC = sys.platform == 'darwin'

MAC_CAMERA_HINT = (
    "macOS blocked camera access for the server. Open System Settings > "
    "Privacy & Security > Camera, turn on the app you started the server from "
    "(e.g. Terminal), then quit that app completely, reopen it and run "
    "./run_mac.sh again."
)


def open_local_camera(camera_id=0, width=640, height=480, fps=30):
    """Open a local (built-in / USB / Continuity) camera and confirm it delivers frames.

    Returns (cap, None) on success or (None, error_message) on failure.
    """
    camera_id = int(camera_id)
    # AVFoundation is the native macOS backend; let OpenCV pick elsewhere.
    cap = cv2.VideoCapture(camera_id, cv2.CAP_AVFOUNDATION) if IS_MAC else cv2.VideoCapture(camera_id)

    if not cap.isOpened():
        cap.release()
        msg = f"Failed to open camera {camera_id}."
        return None, f"{msg} {MAC_CAMERA_HINT}" if IS_MAC else msg

    cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
    cap.set(cv2.CAP_PROP_FPS, fps)
    cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)

    # The first frames from a Mac camera can be empty while it warms up.
    for _ in range(10):
        ok, frame = cap.read()
        if ok and frame is not None:
            return cap, None

    cap.release()
    msg = f"Camera {camera_id} opened but returned no frames."
    return None, f"{msg} {MAC_CAMERA_HINT}" if IS_MAC else msg


# ==================== WiFi / network cameras ====================

DEFAULT_STREAM_PORT = 8554
# Paths used by common phone camera apps and IP cameras, tried in order
# when only an IP (or IP:port) is given.
COMMON_HTTP_PATHS = ['/video', '/mjpegfeed', '/mjpeg', '/stream', '/']
COMMON_RTSP_PATHS = ['/stream', '/live', '/']
OPEN_TIMEOUT_MS = 4000
READ_TIMEOUT_MS = 4000


def candidate_stream_urls(address, default_port=DEFAULT_STREAM_PORT):
    """Turn what the user typed into the stream URLs worth trying.

    Accepts a full URL ("http://192.168.1.5:8080/video", "rtsp://..."),
    "IP:port" ("192.168.1.5:8080") or a bare IP ("192.168.1.5").
    """
    address = (address or '').strip()
    if not address:
        return []

    # A full URL: use exactly what was given.
    if '://' in address:
        return [address]

    parsed = urlparse('//' + address)  # lets urlparse split host, port and path
    host = parsed.hostname
    if not host:
        return []
    port = parsed.port or default_port
    if parsed.path and parsed.path != '/':
        return [f"http://{host}:{port}{parsed.path}", f"rtsp://{host}:{port}{parsed.path}"]

    urls = [f"http://{host}:{port}{p}" for p in COMMON_HTTP_PATHS]
    urls += [f"rtsp://{host}:{port}{p}" for p in COMMON_RTSP_PATHS]
    return urls


def _open_url(url):
    """Open a stream URL with timeouts so a wrong address can't hang the server."""
    params = [cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, OPEN_TIMEOUT_MS,
              cv2.CAP_PROP_READ_TIMEOUT_MSEC, READ_TIMEOUT_MS]
    try:
        return cv2.VideoCapture(url, cv2.CAP_FFMPEG, params)
    except TypeError:  # very old OpenCV without the params overload
        return cv2.VideoCapture(url)


def open_network_stream(address):
    """Find and open a working stream for the given address.

    Returns (capture, url, None) on success or (None, None, error_message).
    The capture always hands back the newest frame, so the live feed does not
    fall further and further behind a camera that sends faster than we process.
    """
    urls = candidate_stream_urls(address)
    if not urls:
        return None, None, "Enter the camera's IP address, IP:port, or full stream URL"

    for url in urls:
        print(f"[Camera WiFi] Trying {url} ...")
        cap = _open_url(url)
        if cap.isOpened():
            ok, frame = cap.read()
            if ok and frame is not None:
                print(f"[Camera WiFi] Connected: {url}")
                return LatestFrameCapture(cap), url, None
        cap.release()

    tried = ', '.join(urls[:3]) + (' ...' if len(urls) > 3 else '')
    return None, None, (
        f"Could not get video from '{address}' (tried {tried}). Check that the "
        "phone/camera app is streaming, that it is on the same WiFi network as "
        "this computer, and copy the exact URL the app shows (e.g. "
        "http://192.168.1.5:8080/video)."
    )


class LatestFrameCapture:
    """Wraps a cv2.VideoCapture and keeps only the newest frame.

    A background thread reads continuously; read() returns the most recent
    frame. Works as a drop-in replacement for cv2.VideoCapture (read,
    isOpened, release, get, set).
    """

    def __init__(self, cap, frame_timeout=5.0):
        self._cap = cap
        self._frame_timeout = frame_timeout
        self._lock = threading.Lock()
        self._new_frame = threading.Event()
        self._frame = None
        self._ok = True
        self._running = True
        self._thread = threading.Thread(target=self._reader, daemon=True)
        self._thread.start()

    def _reader(self):
        while self._running:
            ok, frame = self._cap.read()
            with self._lock:
                self._ok = ok
                if ok:
                    self._frame = frame
            self._new_frame.set()
            if not ok:
                break  # stream ended or dropped

    def read(self):
        # Wait for a frame we haven't returned yet.
        if not self._new_frame.wait(self._frame_timeout):
            return False, None
        with self._lock:
            self._new_frame.clear()
            if not self._ok or self._frame is None:
                return False, None
            return True, self._frame.copy()

    def isOpened(self):
        return self._running and self._ok and self._cap.isOpened()

    def release(self):
        self._running = False
        self._thread.join(timeout=2)
        self._cap.release()

    def get(self, prop):
        return self._cap.get(prop)

    def set(self, prop, value):
        return self._cap.set(prop, value)

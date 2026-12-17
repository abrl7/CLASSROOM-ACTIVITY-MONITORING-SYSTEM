"""
WiFi camera simulator - streams a video over the network as MJPEG, the same
format phone apps like "IP Webcam" (Android) or "IP Camera Lite" (iPhone) use.

Lets you test Live Feed -> Camera -> WiFi Streaming without a phone.

Usage (from the project folder, with the venv active):
    python wifi_camera_simulator.py                       # loops test_sample-01.mp4
    python wifi_camera_simulator.py data/test_samples/test_sample-05.mp4
    python wifi_camera_simulator.py --port 8080

Then in the app enter the URL it prints, e.g. http://192.168.1.20:8554/video
Press Ctrl+C to stop.
"""
import argparse
import socket
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import cv2

BOUNDARY = 'frame'


def lan_ip():
    """This computer's IP on the local network (what other devices would use)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(('10.255.255.255', 1))  # no packet is sent; just picks the LAN interface
        return s.getsockname()[0]
    except OSError:
        return '127.0.0.1'
    finally:
        s.close()


def make_handler(video_path, fps):
    class MJPEGHandler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path != '/video':
                self.send_response(404)
                self.end_headers()
                self.wfile.write(b'Stream is at /video\n')
                return

            self.send_response(200)
            self.send_header('Content-Type', f'multipart/x-mixed-replace; boundary={BOUNDARY}')
            self.send_header('Cache-Control', 'no-cache')
            self.end_headers()

            cap = cv2.VideoCapture(video_path)
            delay = 1.0 / fps
            try:
                while True:
                    ok, frame = cap.read()
                    if not ok:  # loop the video like a never-ending camera
                        cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                        continue
                    ok, jpg = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, 80])
                    if not ok:
                        continue
                    self.wfile.write(f'--{BOUNDARY}\r\n'.encode())
                    self.wfile.write(b'Content-Type: image/jpeg\r\n')
                    self.wfile.write(f'Content-Length: {len(jpg)}\r\n\r\n'.encode())
                    self.wfile.write(jpg.tobytes())
                    self.wfile.write(b'\r\n')
                    time.sleep(delay)
            except (BrokenPipeError, ConnectionResetError):
                pass  # viewer disconnected
            finally:
                cap.release()

        def log_message(self, fmt, *args):
            print(f'[simulator] {self.client_address[0]} {fmt % args}')

    return MJPEGHandler


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('video', nargs='?', default='data/test_samples/test_sample-01.mp4')
    parser.add_argument('--port', type=int, default=8554)
    parser.add_argument('--fps', type=float, default=15)
    args = parser.parse_args()

    cap = cv2.VideoCapture(args.video)
    if not cap.isOpened():
        raise SystemExit(f'Cannot open video: {args.video}')
    cap.release()

    server = ThreadingHTTPServer(('0.0.0.0', args.port), make_handler(args.video, args.fps))
    print(f'Streaming {args.video} at {args.fps:g} fps')
    print(f'  In the app (Camera -> WiFi Streaming) enter:  http://{lan_ip()}:{args.port}/video')
    print(f'  Or just the IP:                                {lan_ip()}')
    print(f'  Preview in a browser:                          http://localhost:{args.port}/video')
    print('Press Ctrl+C to stop.')
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print('\nStopped.')


if __name__ == '__main__':
    main()

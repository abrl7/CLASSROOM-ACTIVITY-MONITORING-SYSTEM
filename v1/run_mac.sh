#!/bin/bash
# Start the Classroom Monitoring System on macOS.
# Run it from Terminal:  ./run_mac.sh
set -e
cd "$(dirname "$0")"

if [ ! -d venv ]; then
  echo "No venv found. Create it first:"
  echo "  /opt/homebrew/bin/python3.11 -m venv venv && source venv/bin/activate && pip install -r requirements.txt"
  exit 1
fi
source venv/bin/activate

# Ask macOS for camera access up front (needed for Webcam / Camera live feed).
python check_camera.py || echo "Continuing without camera: pre-recorded videos still work."

echo "Starting server at http://localhost:${PORT:-5001}"
python app.py

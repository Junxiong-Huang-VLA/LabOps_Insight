#!/usr/bin/env bash

set -e

echo "========================================"
echo "  Integrated Video Analysis System"
echo "  Quick Start"
echo "========================================"
echo

if command -v python3 >/dev/null 2>&1; then
  PYTHON_CMD="python3"
elif command -v python >/dev/null 2>&1; then
  PYTHON_CMD="python"
else
  echo "ERROR: Python not found"
  exit 1
fi

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "${SCRIPT_DIR}/integrated_system"

echo "Starting integrated system..."
"${PYTHON_CMD}" app_integrated.py &
SERVER_PID=$!

sleep 3

echo "Opening web interface..."
if command -v xdg-open >/dev/null 2>&1; then
  xdg-open "http://localhost:5001/" >/dev/null 2>&1 || true
elif command -v gio >/dev/null 2>&1; then
  gio open "http://localhost:5001/" >/dev/null 2>&1 || true
fi

echo
echo "========================================"
echo "  System Started!"
echo "  Web Interface: http://localhost:5001"
echo "========================================"
echo
echo "Features:"
echo "  - Hand Detection (MediaPipe)"
echo "  - AI Analysis (Doubao AI)"
echo "  - PDF Report Generation"
echo "  - Step Sequence Check"
echo
echo "TIP: Press Enter to stop the server"
echo
read -r

kill "${SERVER_PID}" >/dev/null 2>&1 || true

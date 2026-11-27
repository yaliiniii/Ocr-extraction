#!/usr/bin/env bash
set -e

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "=========================================================="
echo " Starting Smart Document Scanner (Backend & Frontend)"
echo "=========================================================="

# Trap to kill background processes on exit
cleanup() {
    echo ""
    echo "Stopping services..."
    kill $(jobs -p) 2>/dev/null || true
    exit 0
}
trap cleanup SIGINT SIGTERM EXIT

# Start backend
"$PROJECT_ROOT/start_backend.sh" &
BACKEND_PID=$!

# Wait 2 seconds for backend to start up
sleep 2

# Start frontend
"$PROJECT_ROOT/start_frontend.sh" &
FRONTEND_PID=$!

echo ""
echo "=========================================================="
echo " Backend API:  http://localhost:8000 (Docs: /docs)"
echo " Frontend Web: http://localhost:5173"
echo " Press Ctrl+C to terminate both servers"
echo "=========================================================="
echo ""

wait

#!/usr/bin/env bash
set -e

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$PROJECT_ROOT/backend"

if [ ! -d "venv" ]; then
    echo "Creating Python 3.11 virtual environment..."
    /opt/homebrew/bin/python3.11 -m venv venv || python3.11 -m venv venv
    venv/bin/pip install --upgrade pip
    venv/bin/pip install -r requirements.txt
    venv/bin/pip install paddlepaddle
fi

export PYTHONPATH="$PROJECT_ROOT/backend:$PYTHONPATH"
export OMP_NUM_THREADS=1
export OPENBLAS_NUM_THREADS=1
export PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK=True

echo "Starting Smart Document Scanner Backend on http://localhost:8000..."
exec venv/bin/python app/main.py

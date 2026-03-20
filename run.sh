#!/usr/bin/env bash
# ===========================================================================
# run.sh — One-command setup and launch for the Win/Loss Analysis Engine
#
# What it does:
#   1. Creates a Python virtual environment (if one doesn't exist)
#   2. Installs all dependencies from requirements.txt
#   3. Generates synthetic deal data (if not already present)
#   4. Launches the Streamlit app in the default browser
#
# Usage:
#   chmod +x run.sh && ./run.sh
# ===========================================================================

set -euo pipefail

# Resolve the directory this script lives in (handles symlinks correctly)
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "============================================"
echo "  Win/Loss Analysis Engine"
echo "  Setup & Launch"
echo "============================================"
echo ""

# --- Step 1: Virtual environment ---
if [ ! -d "venv" ]; then
    echo "[1/3] Creating virtual environment..."
    python3 -m venv venv
else
    echo "[1/3] Virtual environment already exists."
fi

# Activate the virtual environment
source venv/bin/activate

# --- Step 2: Install dependencies ---
echo "[2/3] Installing dependencies..."
pip install -q -r requirements.txt

# --- Step 3: Generate synthetic data ---
if [ ! -f "data/deals.csv" ]; then
    echo "[3/3] Generating synthetic deal data (150 records)..."
    python data/generate_deals.py
else
    echo "[3/3] Deal data already exists (data/deals.csv)."
fi

echo ""
echo "============================================"
echo "  Launching Streamlit app..."
echo "  Press Ctrl+C to stop the server."
echo "============================================"
echo ""

# Launch Streamlit — opens the browser automatically
streamlit run app.py --server.headless=true

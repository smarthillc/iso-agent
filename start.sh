#!/bin/bash
# ISO Agent - one-click launcher
cd "$(dirname "$0")"

echo "================================"
echo "  ISO Agent - Deal Finder"
echo "================================"
echo ""

# Install dependencies
echo "Installing dependencies..."
pip3 install -q flask requests apscheduler 2>/dev/null

echo "Starting ISO Agent on http://localhost:3000"
echo "Press Ctrl+C to stop"
echo ""

# Open browser after a short delay
(sleep 3 && open http://localhost:3000 2>/dev/null || xdg-open http://localhost:3000 2>/dev/null) &

python3 app.py

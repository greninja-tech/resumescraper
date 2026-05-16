#!/bin/bash
# ===================================================
#  START DASHBOARD — run this to open the website
# ===================================================
# Usage:
#   chmod +x start_dashboard.sh
#   ./start_dashboard.sh
#
# On Windows, run instead:
#   python webapp/server.py

echo ""
echo "================================================"
echo "  📊 RESUME VAULT — Starting Dashboard"
echo "================================================"

# Step 1: Generate Excel if it doesn't exist yet
if [ ! -f "output/Commission_Sales_Executives.xlsx" ]; then
  echo "  ⚙️  Excel not found — generating demo data first..."
  python main.py --demo
fi

echo ""
echo "  🌐 Dashboard: http://localhost:5000"
echo "  Press Ctrl+C to stop"
echo "================================================"
echo ""

# Step 2: Start Flask server
python webapp/server.py

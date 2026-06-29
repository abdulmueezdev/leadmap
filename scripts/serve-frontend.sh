#!/bin/bash
set -e

# Navigate to frontend folder
cd "$(dirname "$0")/../frontend"

echo "================================================="
echo "   LeadMap Local Frontend Server                 "
echo "================================================="
echo "Serving frontend at: http://localhost:5500"
echo "Press Ctrl+C to stop."
echo "================================================="

# Start Python HTTP server
python3 -m http.server 5500

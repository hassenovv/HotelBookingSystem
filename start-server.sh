#!/bin/sh
cd "$(dirname "$0")"
echo "Starting GrandStay backend..."
node src/backend/server.js

@echo off
cd /d "%~dp0"
echo Starting GrandStay backend...
start "" http://localhost:3000/connection.html
node src\backend\server.js
pause

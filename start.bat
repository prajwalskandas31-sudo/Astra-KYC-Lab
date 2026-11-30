@echo off
REM Double-click or run: starts Astra Voice (backend + frontend) on http://localhost:3000
cd /d "%~dp0"
node scripts\dev.mjs %*

@echo off
REM ===================================================
REM  START DASHBOARD — Windows version
REM ===================================================
REM Double-click this file OR run from command prompt:
REM   start_dashboard.bat

echo.
echo ================================================
echo   Resume Vault -- Starting Dashboard
echo ================================================

REM Generate Excel if missing
IF NOT EXIST "output\Commission_Sales_Executives.xlsx" (
  echo   Generating demo data first...
  python main.py --demo
)

echo.
echo   Dashboard: http://localhost:5000
echo   Press Ctrl+C to stop
echo ================================================
echo.

python webapp\server.py
pause

@echo off
setlocal
cd /d "%~dp0"
title Coffee Pot Simulator

echo Coffee pot simulator
echo Leave this window open while Workbench pings the pots.
echo.

where py >nul 2>&1
if %errorlevel%==0 (
  py -3 coffee_pot_simulator.py %*
  goto done
)

where python >nul 2>&1
if %errorlevel%==0 (
  python coffee_pot_simulator.py %*
  goto done
)

echo Python 3 was not found.
echo Install Python 3 from https://www.python.org/downloads/
echo and check "Add python.exe to PATH", then double-click this file again.
pause
exit /b 1

:done
if errorlevel 1 pause
endlocal

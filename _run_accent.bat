@echo off
cd /d G:\AI\_MY_PROGRAMMING_3\VOICE-OVE-RECORDING
del /Q _dc_accent.log _dc_accent_done.txt 2>nul
venv\Scripts\python.exe -u scripts\test_accent.py > _dc_accent.log 2>&1
echo EXITCODE=%ERRORLEVEL% > _dc_accent_done.txt

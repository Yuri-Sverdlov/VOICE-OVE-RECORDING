@echo off
cd /d G:\AI\_MY_PROGRAMMING_3\VOICE-OVE-RECORDING
del /Q _dc_xtts_install.log _dc_xtts_install_done.txt 2>nul
venv\Scripts\python.exe -m pip install --upgrade pip > _dc_xtts_install.log 2>&1
venv\Scripts\python.exe -m pip install coqui-tts >> _dc_xtts_install.log 2>&1
echo EXITCODE=%ERRORLEVEL% > _dc_xtts_install_done.txt

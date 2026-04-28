@echo off
cd /d G:\AI\_MY_PROGRAMMING_3\VOICE-OVE-RECORDING
del /Q _dc_trfd.log _dc_trfd_done.txt 2>nul
venv\Scripts\python.exe -m pip install "transformers==4.49.0" > _dc_trfd.log 2>&1
echo EXITCODE=%ERRORLEVEL% > _dc_trfd_done.txt

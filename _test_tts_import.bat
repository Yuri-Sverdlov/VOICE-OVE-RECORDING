@echo off
cd /d G:\AI\_MY_PROGRAMMING_3\VOICE-OVE-RECORDING
del /Q _dc_tts_import.log _dc_tts_import_done.txt 2>nul
venv\Scripts\python.exe -c "from TTS.api import TTS; print('OK')" > _dc_tts_import.log 2>&1
echo EXITCODE=%ERRORLEVEL% > _dc_tts_import_done.txt

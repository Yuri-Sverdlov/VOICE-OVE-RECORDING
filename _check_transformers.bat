@echo off
cd /d G:\AI\_MY_PROGRAMMING_3\VOICE-OVE-RECORDING
del /Q _dc_trf.log _dc_trf_done.txt 2>nul
venv\Scripts\python.exe -c "import transformers; print(transformers.__version__)" > _dc_trf.log 2>&1
echo EXITCODE=%ERRORLEVEL% > _dc_trf_done.txt

@echo off
cd /d G:\AI\_MY_PROGRAMMING_3\VOICE-OVE-RECORDING
del /Q _dc_trf457.log _dc_trf457_done.txt 2>nul
venv\Scripts\python.exe -m pip install "transformers>=4.57,<4.58" > _dc_trf457.log 2>&1
venv\Scripts\python.exe -c "from transformers.pytorch_utils import isin_mps_friendly; print('isin_mps_friendly OK'); from TTS.api import TTS; print('TTS OK')" >> _dc_trf457.log 2>&1
echo EXITCODE=%ERRORLEVEL% > _dc_trf457_done.txt

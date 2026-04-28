@echo off
cd /d G:\AI\_MY_PROGRAMMING_3\VOICE-OVE-RECORDING
del /Q _dc_xtts.log _dc_xtts_done.txt 2>nul
echo === EUGENE === > _dc_xtts.log
venv\Scripts\python.exe -u scripts\xtts_generate.py --text text\sample_story.txt --speaker output\audition_accent\01_eugene.wav --out output\final\eugene_xtts.wav >> _dc_xtts.log 2>&1
echo === XENIA === >> _dc_xtts.log
venv\Scripts\python.exe -u scripts\xtts_generate.py --text text\sample_story.txt --speaker output\audition_accent\02_xenia.wav --out output\final\xenia_xtts.wav >> _dc_xtts.log 2>&1
echo EXITCODE=%ERRORLEVEL% > _dc_xtts_done.txt

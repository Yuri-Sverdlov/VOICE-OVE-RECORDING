@echo off
set GIT=C:\Program Files\Git\bin\git.exe
set PROJ=G:\AI\_MY_PROGRAMMING_3\VOICE-OVE-RECORDING
set REMOTE=https://github.com/Yuri-Sverdlov/VOICE-OVE-RECORDING.git

cd /d "%PROJ%"

"%GIT%" rev-parse --is-inside-work-tree >nul 2>&1
if errorlevel 1 (
    "%GIT%" init
    "%GIT%" remote add origin %REMOTE%
) else (
    "%GIT%" remote set-url origin %REMOTE%
)

(
echo venv/
echo __pycache__/
echo *.pyc
echo output/final/
echo output/audition/
echo *.log
) > .gitignore

"%GIT%" add .
"%GIT%" status
"%GIT%" commit -m "Add UI: FastAPI server, HTML frontend, voices, start.bat"
"%GIT%" push -u origin main
if errorlevel 1 "%GIT%" push -u origin master

pause

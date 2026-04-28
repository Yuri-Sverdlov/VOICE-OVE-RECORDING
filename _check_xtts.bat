@echo off
cd /d G:\AI\_MY_PROGRAMMING_3\VOICE-OVE-RECORDING
type _dc_xtts.log > _dc_xtts_copy.log
dir output\final\ > _dc_dir.txt
tasklist /FI "IMAGENAME eq python.exe" >> _dc_dir.txt

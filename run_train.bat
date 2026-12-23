@echo off
chcp 65001 > nul
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" train_sentiment.py
) else (
    python train_sentiment.py
)
pause

@echo off
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" app.py
) else (
    where uv >nul 2>&1
    if not errorlevel 1 (
        uv venv .venv
        uv pip install --python .venv\Scripts\python.exe -r requirements.txt
        ".venv\Scripts\python.exe" app.py
    ) else (
        python -m pip install -r requirements.txt
        python app.py
    )
)
pause

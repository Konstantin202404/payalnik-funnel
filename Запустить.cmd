@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Паяльник v2: http://127.0.0.1:8795   (админка /admin, пароль ADMIN_PASSWORD, по умолчанию training-admin)
echo Остановка: Ctrl+C в этом окне.
python server.py
pause

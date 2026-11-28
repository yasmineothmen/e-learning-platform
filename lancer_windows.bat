@echo off
REM Installe tout et démarre la plateforme (Windows). Double-cliquez sur ce fichier.
cd /d %~dp0
if not exist venv (python -m venv venv)
call venv\Scripts\activate
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo
echo.
echo Ouvrez http://127.0.0.1:8000 dans votre navigateur (Ctrl+C pour arreter).
python manage.py runserver

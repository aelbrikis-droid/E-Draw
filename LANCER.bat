@echo off
chcp 65001 > nul
title Traceur EMINES — Lancement

cd /d "%~dp0"

echo ================================================
echo   TRACEUR EMINES — Verification des dependances
echo ================================================
echo.

:: Verifier et installer les dependances Python
echo [1/3] Verification de fastapi...
python -c "import fastapi" 2>nul || (
    echo Installation de fastapi + uvicorn...
    pip install fastapi uvicorn[standard] --quiet
)

echo [2/3] Verification de pyserial...
python -c "import serial" 2>nul || (
    echo Installation de pyserial...
    pip install pyserial --quiet
)

echo [3/3] Verification de pydantic...
python -c "import pydantic" 2>nul || (
    echo Installation de pydantic...
    pip install pydantic --quiet
)

echo.
echo ================================================
echo   LANCEMENT DES SERVEURS
echo   CNC Server    : http://localhost:8000
echo   Air Writing   : http://localhost:8001
echo ================================================
echo.

:: Lancer les deux serveurs dans des fenetres separees
start "CNC Server (port 8000)" cmd /k "python server.py & pause"
timeout /t 2 /nobreak > nul
start "Air Writing (port 8001)" cmd /k "python server_airwriting.py & pause"

echo Serveurs lances. Ouvrez http://localhost:8000 dans votre navigateur.
echo.
echo Appuyez sur une touche pour fermer cette fenetre...
pause > nul

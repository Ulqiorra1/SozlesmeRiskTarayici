@echo off
setlocal EnableExtensions
cd /d "%~dp0"
chcp 65001 >nul
title Sozlesme Risk Tarayici - testler

if exist "venv\Scripts\python.exe" goto :calistir
echo HATA: venv bulunamadi. Once baslat.bat dosyasini calistirip kurulumun bitmesini bekleyin.
echo.
echo Press any key to exit . . .
pause >nul
exit /b 1

:calistir
"venv\Scripts\python.exe" -m pytest -v
set "KOD=%ERRORLEVEL%"
echo.
echo Testler bitti, cikis kodu: %KOD%  [0 = hepsi basarili]
echo.
echo Press any key to exit . . .
pause >nul
exit /b %KOD%

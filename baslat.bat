@echo off
setlocal EnableExtensions
cd /d "%~dp0"
chcp 65001 >nul
title Sozlesme Risk Tarayici

rem ======================================================================
rem  Sozlesme Risk Tarayici - tek tikla kurulum ve calistirma (Windows)
rem  Kullanim: cift tiklayin.  Test icin:  baslat.bat /sadece-kur
rem  (Mesajlarda Turkce karakter yok: eski konsollarda bozulmasin.)
rem ======================================================================

set "SADECEKUR="
if /i "%~1"=="/sadece-kur" set "SADECEKUR=1"
set "ADIM=Baslangic"
set "LOG=logs\kurulum.log"
set "VPY=venv\Scripts\python.exe"

rem ---------- 1) ZIP icinden calistirma kontrolu ----------
set "ADIM=ZIP kontrolu"
set "ZIPHATA="
if not exist "requirements.txt" set "ZIPHATA=1"
if not exist "app.py" set "ZIPHATA=1"
echo "%~dp0" | findstr /i /l /c:"%TEMP%" >nul && set "ZIPHATA=1"
if defined ZIPHATA goto :zip_hata

if not exist "logs" mkdir "logs"
>> "%LOG%" echo ===== %date% %time% - baslat.bat =====

rem ---------- 2) Python bulma ----------
set "ADIM=Python kontrolu"
set "PYCMD="
for %%V in (3.12 3.11 3.13 3.10) do if not defined PYCMD (py -%%V -c "import sys" >nul 2>&1 && set "PYCMD=py -%%V")
if not defined PYCMD (python -c "import sys" >nul 2>&1 && set "PYCMD=python")
if not defined PYCMD goto :python_yok

set "PYVER="
for /f "usebackq tokens=*" %%A in (`%PYCMD% -c "import sys;print(sys.version_info[0]*100+sys.version_info[1])"`) do set "PYVER=%%A"
if not defined PYVER goto :python_yok
echo Python bulundu: %PYCMD%  [surum kodu %PYVER%]
>> "%LOG%" echo Python: %PYCMD% surum kodu %PYVER%
if %PYVER% GEQ 314 goto :surum_314
if %PYVER% LSS 310 goto :surum_uyar
goto :surum_tamam

:surum_314
echo UYARI: Python 3.14 algilandi: bazi paketler kurulamayabilir, Python 3.12 onerilir.
goto :surum_sor
:surum_uyar
echo UYARI: Python surumu desteklenen 3.10 - 3.13 araliginda degil. Python 3.12 onerilir.
:surum_sor
choice /c EH /m "Yine de devam edilsin mi (E=Evet, H=Hayir)"
if errorlevel 2 goto :iptal
:surum_tamam

rem ---------- 3) Sanal ortam (venv) ----------
if not exist "venv" goto :venv_olustur
if exist "%VPY%" goto :venv_tamam
echo venv klasoru bozuk, silinip yeniden olusturuluyor...
rmdir /s /q "venv"
:venv_olustur
set "ADIM=venv olusturma"
echo Sanal ortam (venv) olusturuluyor...
%PYCMD% -m venv "venv" >> "%LOG%" 2>&1
if errorlevel 1 goto :hata
if not exist "%VPY%" goto :hata
:venv_tamam

rem ---------- 4) Paketler (requirements.txt degistiyse) ----------
set "ADIM=Paket kurulumu"
set "YENIHASH="
for /f "skip=1 tokens=* delims=" %%H in ('certutil -hashfile "requirements.txt" SHA256 2^>nul') do if not defined YENIHASH set "YENIHASH=%%H"
if not defined YENIHASH set "YENIHASH=hash-yok"
set "YENIHASH=%YENIHASH: =%"
set "ESKIHASH="
if exist "venv\.req_hash" set /p ESKIHASH=<"venv\.req_hash"
if /i "%YENIHASH%"=="%ESKIHASH%" goto :paketler_tamam
echo Paketler kuruluyor. Ilk kurulum birkac dakika surebilir, lutfen bekleyin...
powershell -NoProfile -Command "& '%VPY%' -m pip install --disable-pip-version-check -r requirements.txt 2>&1 | ForEach-Object { $_.ToString(); Add-Content -LiteralPath '%LOG%' -Value $_.ToString() -Encoding UTF8 }; exit $LASTEXITCODE"
if errorlevel 1 goto :hata
> "venv\.req_hash" echo %YENIHASH%
goto :paketler_bitti
:paketler_tamam
echo Paketler guncel, kurulum atlandi.
:paketler_bitti

rem ---------- 5) .env ----------
set "ADIM=.env dosyasi"
if not exist ".env" if exist ".env.example" (copy ".env.example" ".env" >nul & echo .env dosyasi .env.example'dan olusturuldu.)

rem ---------- 6) Ornek sozlesmeler (etiketlere dokunmaz) ----------
set "ADIM=Ornek sozlesme uretimi"
set "ORNEKVAR="
if exist "data\contracts\*.docx" set "ORNEKVAR=1"
if exist "data\contracts\*.pdf" set "ORNEKVAR=1"
if defined ORNEKVAR goto :ornek_tamam
echo Ornek sozlesmeler uretiliyor...
"%VPY%" "scripts\generate_sample_contracts.py" >> "%LOG%" 2>&1
if errorlevel 1 goto :hata
:ornek_tamam

rem ---------- 7) Istege bagli bilesenler (yoksa uyar, durma) ----------
set "ADIM=Istege bagli bilesen kontrolu"
powershell -NoProfile -Command "try { Invoke-WebRequest -UseBasicParsing -TimeoutSec 3 -Uri 'http://localhost:11434/api/tags' | Out-Null; exit 0 } catch { exit 1 }" >nul 2>&1
if errorlevel 1 (echo UYARI: Ollama bulunamadi: uygulama hazir aciklama metinleriyle calisacak.) else (echo Ollama bulundu.)

set "TESSVAR="
where tesseract >nul 2>&1 && set "TESSVAR=1"
if exist "C:\Program Files\Tesseract-OCR\tesseract.exe" set "TESSVAR=1"
if defined TESSVAR (echo Tesseract bulundu.) else (echo UYARI: Tesseract bulunamadi: taranmis PDF ve fotograflar okunamayacak.)

rem ---------- 8) Uygulamayi baslat ----------
if defined SADECEKUR goto :bitti
set "ADIM=Uygulamayi baslatma"
echo.
echo Uygulama baslatiliyor. Tarayici kendiliginden acilacak.
echo Kapatmak icin bu pencerede Ctrl+C tuslarina basin.
"%VPY%" -m streamlit run app.py --server.showEmailPrompt false
if errorlevel 1 goto :hata
goto :bitti

:bitti
echo.
echo Tamamlandi.
endlocal
exit /b 0

:zip_hata
echo.
echo Proje ZIP icinden calistiriliyor. Once ZIP'e sag tiklayip 'Tumunu ayikla' deyin, sonra cikan klasordeki baslat.bat'i calistirin.
echo.
echo Press any key to exit . . .
pause >nul
exit /b 1

:python_yok
echo.
echo HATA: Python bulunamadi.
echo Python 3.12 icin: https://www.python.org/downloads/
echo Kurulum sirasinda "Add python.exe to PATH" kutusunu isaretlemeyi unutmayin, sonra baslat.bat'i yeniden calistirin.
echo.
echo Press any key to exit . . .
pause >nul
exit /b 1

:iptal
echo Iptal edildi.
echo Press any key to exit . . .
pause >nul
exit /b 1

:hata
echo.
echo ======================================================================
echo HATA: "%ADIM%" adiminda bir sorun olustu.
echo Ayrintilar icin log dosyasi: "%~dp0logs\kurulum.log"
echo ======================================================================
echo.
echo Press any key to exit . . .
pause >nul
exit /b 1

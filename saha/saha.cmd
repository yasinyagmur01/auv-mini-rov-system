@echo off
chcp 65001 >nul
setlocal
REM ============================================================
REM  saha  -  TEK KOMUT. Sistemi baslatir, dogrular, rapor verir.
REM
REM  saha            : baslat + dogrula, sonra menu
REM  saha bekle 120  : FC icin 120 sn bekle (tup/soguk acilis)
REM  saha menu       : dogrudan menu (baslatma yapma)
REM  saha test       : tam saglik testi
REM  saha kabuk      : Jetson kabugu
REM ============================================================
set JETSON=qayra@192.168.2.135
set JIP=192.168.2.135

echo.
echo   Jetson araniyor (%JIP%) ...
ping -n 1 -w 1500 %JIP% >nul 2>&1
if errorlevel 1 goto :ulasilamadi

if /i "%1"=="menu"  goto :menu
if /i "%1"=="test"  goto :test
if /i "%1"=="kabuk" goto :kabuk
if /i "%1"=="bekle" goto :bekle
goto :baslat

:baslat
ssh -t %JETSON% "bash ~/auv/scripts/saha_giris.sh"
goto :son

:bekle
if "%2"=="" (echo   Kullanim: saha bekle 120 & goto :son)
ssh -t %JETSON% "bash ~/auv/scripts/saha_giris.sh --fc-bekle %2"
goto :son

:menu
ssh -t %JETSON% "bash ~/auv/scripts/saha_menu.sh"
goto :son

:test
ssh -t %JETSON% "bash ~/auv/scripts/health_check.sh"
goto :son

:kabuk
ssh -t %JETSON% "bash -l"
goto :son

:ulasilamadi
echo.
echo   [X] Jetson %JIP% CEVAP VERMIYOR.
echo.
echo   Sirayla kontrol et:
echo     1. Jetson beslemesi var mi? (guc LED / fan)
echo     2. Hub beslemesi var mi?
echo     3. Jetson - hub ethernet kablosu takili mi?
echo     4. Converter A (icerde) ve B (disarda) beslemeli mi, fiber takili mi?
echo     5. PC ethernet 192.168.2.1 mi?  ->  ipconfig
echo.
echo   TUZAK: converter bakir tarafi "link var" gosterse bile fiber tarafi
echo   olu olabilir. Windows'ta gercek veri akisini dogrula:
echo     Get-NetAdapterStatistics -Name Ethernet
echo   ReceivedBytes 0 ise fiber/converter sorunlu, kablo degil.
echo.
exit /b 1

:son
endlocal

@echo off
setlocal

rem =====================================================================
rem  Download Butler - aus dem Autostart entfernen
rem
rem  Entfernt den Registry-Eintrag (HKCU -> kein Admin noetig), den
rem  add_to_autostart.bat angelegt hat. Die .exe selbst wird nicht
rem  geloescht, Download Butler startet danach nur nicht mehr
rem  automatisch bei der Anmeldung.
rem
rem  Liegt im Projekt-Root unter autostart\, einfach doppelklicken.
rem =====================================================================

set "REG_KEY=HKCU\Software\Microsoft\Windows\CurrentVersion\Run"
set "REG_VALUE=DownloadButler"

reg query "%REG_KEY%" /v "%REG_VALUE%" >nul 2>&1

if %errorlevel% neq 0 (
    echo [INFO] Kein Autostart-Eintrag gefunden - nichts zu tun.
    echo.
    pause
    exit /b 0
)

reg delete "%REG_KEY%" /v "%REG_VALUE%" /f >nul

if %errorlevel% equ 0 (
    echo [OK] Download Butler wurde aus dem Autostart entfernt.
    echo.
    echo Startet ab der naechsten Anmeldung nicht mehr automatisch.
    echo Zum erneuten Hinzufuegen: add_to_autostart.bat ausfuehren.
) else (
    echo [FEHLER] Eintrag konnte nicht entfernt werden.
)

echo.
pause

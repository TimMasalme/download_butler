@echo off
setlocal

rem =====================================================================
rem  Download Butler - zum Autostart hinzufuegen
rem
rem  Traegt die .exe in den Windows-Autostart des aktuellen Benutzers
rem  ein (Registry, HKCU -> kein Admin noetig). Download Butler startet
rem  danach automatisch bei jeder Anmeldung.
rem
rem  Liegt im Projekt-Root unter autostart\ und erwartet die fertige
rem  .exe unter ..\dist\ (also einmal build.bat ausgefuehrt haben).
rem =====================================================================

rem Name der .exe hier anpassen, falls sie anders heisst:
set "EXE_NAME=DownloadButler.exe"

rem Liegt in autostart\ im Projekt-Root, die .exe liegt in ..\dist\
set "EXE_PATH=%~dp0..\dist\%EXE_NAME%"
set "REG_KEY=HKCU\Software\Microsoft\Windows\CurrentVersion\Run"
set "REG_VALUE=DownloadButler"

if not exist "%EXE_PATH%" (
    echo [FEHLER] Datei nicht gefunden:
    echo   %EXE_PATH%
    echo.
    echo Passe den Namen in EXE_NAME oben in dieser .bat-Datei an,
    echo falls deine .exe anders heisst, oder fuehre zuerst build.bat
    echo aus, damit dist\%EXE_NAME% existiert.
    echo.
    pause
    exit /b 1
)

reg add "%REG_KEY%" /v "%REG_VALUE%" /t REG_SZ /d "\"%EXE_PATH%\"" /f >nul

if %errorlevel% equ 0 (
    echo [OK] Download Butler wurde zum Autostart hinzugefuegt.
    echo.
    echo   %EXE_PATH%
    echo.
    echo Startet automatisch bei der naechsten Anmeldung. Zum
    echo Entfernen: remove_from_autostart.bat ausfuehren.
) else (
    echo [FEHLER] Eintrag konnte nicht angelegt werden.
)

echo.
pause

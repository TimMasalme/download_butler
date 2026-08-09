@echo off
REM Baut Download Butler und die Config-GUI als eigenstaendige .exe.
REM Einmal ausfuehren, danach liegen die exe-Dateien in dist\
REM
REM Erwartete Ordnerstruktur:
REM   src\config.toml
REM   src\paths.py
REM   src\core\download_butler.py
REM   src\gui\config_gui.py
REM   src\utils\run_config_gui.py
REM   src\utils\run_download_butler.py
REM   autostart\add_to_autostart.bat
REM   autostart\remove_from_autostart.bat

echo Installiere Build-Abhaengigkeiten...
py -m pip install --upgrade pyinstaller watchdog tomli keyboard

echo.
echo Baue DownloadButler.exe (laeuft unsichtbar im Hintergrund)...
py -m PyInstaller --onefile --windowed --name "DownloadButler" --paths . src\utils\run_download_butler.py

echo.
echo Baue DownloadButlerConfig.exe (Einstellungen-GUI)...
py -m PyInstaller --onefile --windowed --name "DownloadButlerConfig" --paths . src\utils\run_config_gui.py

echo.
echo Kopiere config.toml neben die fertigen exe-Dateien...
copy /Y src\config.toml dist\config.toml

echo.
echo Fertig! Im "dist"-Ordner liegen jetzt:
echo   - DownloadButler.exe
echo   - DownloadButlerConfig.exe
echo   - config.toml
echo.
echo Autostart einrichten/entfernen: siehe autostart\add_to_autostart.bat
echo bzw. autostart\remove_from_autostart.bat im Projekt-Root.
echo.
echo Diese Dateien zusammen in einen finalen Ordner legen,
echo z.B. C:\Program Files\DownloadButler\ oder C:\Tools\DownloadButler\
pause

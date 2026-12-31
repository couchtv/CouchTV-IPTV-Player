@echo off
cd /d "%~dp0"
py -m pip install python-vlc pyinstaller
py -m PyInstaller --onefile --windowed --name IPTVPlayer iptv_player.py
echo.
echo If there were no errors, your app is dist\IPTVPlayer.exe
pause

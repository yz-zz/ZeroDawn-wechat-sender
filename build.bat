@echo off
chcp 65001 >nul
py -3.12 -m pip install pyinstaller pyautogui pyperclip
if errorlevel 1 (
    python -m pip install pyinstaller pyautogui pyperclip
)

set PY=py -3.12
where py >nul 2>nul || set PY=python

%PY% -m PyInstaller --noconfirm --clean --onefile --windowed ^
  --name "ZeroDawn群发助手" ^
  --icon assets/icon.ico ^
  --add-data "assets;assets" ^
  wechat_mass_sender.py

pause

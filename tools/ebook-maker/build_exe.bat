@echo off
chcp 65001 >nul
REM 이북 제작 프로그램 실행 파일(.exe) 만들기 - 파이썬 3.9 이상이 설치되어 있어야 합니다.
cd /d "%~dp0"
python -m pip install -r requirements.txt
python -m PyInstaller --noconfirm --onefile --windowed --name EbookMaker --add-data "viewer;viewer" ebook_maker.py
echo.
echo 완료: dist\EbookMaker.exe
pause

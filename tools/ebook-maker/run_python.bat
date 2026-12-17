@echo off
chcp 65001 >nul
REM exe 없이 파이썬으로 바로 실행 (처음 한 번은 필요한 라이브러리를 설치합니다)
cd /d "%~dp0"
python -c "import pymupdf, PIL" 2>nul || python -m pip install pymupdf pillow
start "" pythonw ebook_maker.py

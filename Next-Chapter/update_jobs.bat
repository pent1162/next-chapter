@echo off
rem Next Chapter: update jobs on this PC (all sources) and upload to the website.
rem Double-click to run. Works from any folder and any Windows user name.
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
echo Next Chapter - updating jobs and uploading to the website (about 5-10 minutes)...
echo.
where py >nul 2>nul
if %errorlevel%==0 (
  py -3 "%~dp0update_and_upload.py"
) else (
  python "%~dp0update_and_upload.py"
)
echo.
echo Done. Reload Next-Chapter.html (F5). The online site updates a few minutes later.
pause

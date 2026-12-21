@echo off
chcp 65001 >nul
cd /d "%~dp0"
if exist ".venv\Scripts\pythonw.exe" if exist ".venv\installed_v3.txt" goto run
echo 필요한 프로그램을 설치하고 있어요. 처음 한 번만 2~4분 걸려요.
set PYEXE=
where py >nul 2>nul && set PYEXE=py -3
if not defined PYEXE where python >nul 2>nul && set PYEXE=python
if not defined PYEXE goto nopy
if not exist ".venv\Scripts\python.exe" %PYEXE% -m venv .venv
if not exist ".venv\Scripts\python.exe" goto nopy
".venv\Scripts\python.exe" -m pip install --upgrade pip -q
".venv\Scripts\python.exe" -m pip install -r requirements.txt -q
if errorlevel 1 goto fail
echo ok> ".venv\installed_v3.txt"
:run
start "" ".venv\Scripts\pythonw.exe" main.py
exit /b
:nopy
echo.
echo Python이 없어요. https://www.python.org/downloads/ 에서 설치한 뒤 다시 실행하세요.
echo 설치 첫 화면에서 "Add python.exe to PATH" 를 꼭 체크하세요.
pause
exit /b
:fail
echo.
echo 설치 중 문제가 생겼어요. 인터넷 연결을 확인하고 .venv 폴더를 지운 뒤 다시 실행하세요.
pause

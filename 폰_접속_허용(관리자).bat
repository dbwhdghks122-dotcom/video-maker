@echo off
chcp 65001 >nul
net session >nul 2>&1
if errorlevel 1 (
  echo 이 파일은 마우스 오른쪽 버튼 - "관리자 권한으로 실행" 으로 열어주세요.
  pause
  exit /b
)
netsh advfirewall firewall delete rule name="성장영상메이커" >nul 2>&1
netsh advfirewall firewall delete rule name="영상만들기" >nul 2>&1
netsh advfirewall firewall add rule name="영상만들기" dir=in action=allow protocol=TCP localport=8765-8777 profile=private,public
echo.
echo 완료! 이제 같은 와이파이의 폰에서 접속할 수 있어요.
pause

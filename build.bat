@echo off
REM 打包会议纪要助手为独立 exe
REM 需要先安装: pip install pyinstaller

echo ========================================
echo 开始打包 Meeting Assistant...
echo ========================================

if exist icon.ico (
    echo ✓ 找到 icon.ico，将打包进 exe
    set ICON_ARG=--icon=icon.ico
) else (
    echo - 未找到 icon.ico，使用默认图标
    set ICON_ARG=--icon=NONE
)

pyinstaller --onefile --name MeetingAssistant ^
  --hidden-import sounddevice ^
  --hidden-import opencc ^
  --hidden-import numpy ^
  --hidden-import whisper ^
  --collect-data whisper ^
  %ICON_ARG% ^
  main.py

if %ERRORLEVEL% EQU 0 (
    echo.
    echo ========================================
    echo 打包成功！可执行文件在 dist\MeetingAssistant.exe
    echo ========================================
) else (
    echo.
    echo ========================================
    echo 打包失败，请检查错误信息
    echo ========================================
)

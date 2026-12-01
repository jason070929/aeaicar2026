@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ============================================
echo   AEAI 三轮考核 - 地面站
echo   默认是演示模式，先点地图看看效果
echo ============================================
echo.
python main.py
if errorlevel 1 (
  echo.
  echo [出错了] 如果提示找不到 serial / pyqtgraph / PySide6，
  echo 先运行这一行安装：
  echo     pip install pyserial pyqtgraph PySide6 -i https://pypi.tuna.tsinghua.edu.cn/simple
  echo.
)
pause

@echo off
chcp 65001 >nul
title 启动修复后的智能交易系统

echo.
echo ================================================
echo   智能交易系统 - 修复版启动
echo ================================================
echo.
echo 修复说明:
echo   ✅ 已修复 templates/dashboard.html
echo   ✅ 统一所有页面余额显示
echo   ✅ 修复交易历史价格NaN
echo   ✅ 保证金正确显示
echo   ✅ 自动数据同步
echo.
echo 重要提示:
echo   1. 启动后请清除浏览器缓存 (Ctrl+F5)
echo   2. 访问 http://127.0.0.1:8081
echo.
echo ================================================
echo.

pause

echo 启动服务中...
python main.py

pause

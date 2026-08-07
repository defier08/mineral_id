@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ============================================
echo    MiniXception 矿物分类器 训练脚本
echo ============================================
echo.
echo   [1] 完整训练 (50 epochs, CPU ~2天)
echo   [2] 快速验证 (5 epochs, ~10小时)
echo   [3] 自定义轮数
echo   [4] 退出
echo.
set /p choice="请选择 [1-4]: "

if "%choice%"=="1" (
    python code/engine/train_supervised.py
) else if "%choice%"=="2" (
    python code/engine/train_supervised.py --quick
) else if "%choice%"=="3" (
    set /p epochs="训练轮数: "
    python code/engine/train_supervised.py --epochs=%epochs%
) else (
    exit /b
)

echo.
echo ============================================
echo   训练结束！
echo   模型: code\engine\saved\mini_xception_best.pth
echo   映射: code\engine\saved\class_mapping.json
echo ============================================
pause

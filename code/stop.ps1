# 矿物识别智能体 — 一键停止脚本
# 关闭占用 8001（后端）、5600（前端）和 8010（图片识别）端口的进程

$ErrorActionPreference = "Stop"

function Stop-Port {
    param([int]$Port)
    $processes = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue |
                 Select-Object -ExpandProperty OwningProcess -Unique
    foreach ($pid in $processes) {
        $proc = Get-Process -Id $pid -ErrorAction SilentlyContinue
        if ($proc) {
            Write-Host "[停止] 端口 $Port - PID $pid - $($proc.ProcessName)"
            Stop-Process -Id $pid -Force -ErrorAction SilentlyContinue
        }
    }
    if (-not $processes) {
        Write-Host "[跳过] 端口 $Port 未被占用"
    }
}

Write-Host "========================================"
Write-Host "  矿物识别智能体 — 停止服务"
Write-Host "========================================"

Stop-Port 8001
Stop-Port 5600
Stop-Port 8010

Write-Host "========================================"
Write-Host "  已停止"
Write-Host "========================================"
pause

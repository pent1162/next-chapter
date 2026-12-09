# 建立（或重建）每天 08:00、18:00 更新職缺並上傳到線上網站的 Windows 排程工作
# 換新電腦也能直接用：自動找這個資料夾和 Python，不用改路徑。
#
# 用法（PowerShell）：
#   powershell -ExecutionPolicy Bypass -File "$env:USERPROFILE\next-chapter-site\Next-Chapter\install_schedule.ps1" -RunNow
#   -RunNow：建好後馬上跑一次（約 10 分鐘），確認可以上傳
# 移除：Unregister-ScheduledTask -TaskName NextChapter-JobUpdate -Confirm:$false
param([switch]$RunNow)

$TaskName = "NextChapter-JobUpdate"
$Folder   = $PSScriptRoot
$Script   = Join-Path $Folder "update_and_upload.py"
if (-not (Test-Path $Script)) { Write-Error "找不到 $Script"; exit 1 }

# 找 Python：先用 py 啟動器，其次 PATH 上的 python（略過 Microsoft Store 的假 python）
$python = $null
if (Get-Command py -ErrorAction SilentlyContinue) {
    try { $python = (& py -3 -c "import sys; print(sys.executable)" | Select-Object -First 1).Trim() } catch { $python = $null }
}
if (-not $python) {
    $cmd = Get-Command python -ErrorAction SilentlyContinue | Where-Object { $_.Source -notlike "*WindowsApps*" } | Select-Object -First 1
    if ($cmd) { $python = $cmd.Source }
}
if (-not $python) { Write-Error "找不到 Python。請先安裝：winget install -e --id Python.Python.3.12"; exit 1 }
$PythonW = Join-Path (Split-Path -Parent $python) "pythonw.exe"   # 背景執行、不跳視窗
if (-not (Test-Path $PythonW)) { Write-Error "找不到 $PythonW"; exit 1 }

$action   = New-ScheduledTaskAction -Execute $PythonW -Argument "`"$Script`"" -WorkingDirectory $Folder
$triggers = @(
    (New-ScheduledTaskTrigger -Daily -At "08:00"),
    (New-ScheduledTaskTrigger -Daily -At "18:00")
)
# StartWhenAvailable：排定時間電腦沒開機，開機後會補跑
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
            -RunOnlyIfNetworkAvailable -ExecutionTimeLimit (New-TimeSpan -Minutes 60) -MultipleInstances IgnoreNew

Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $triggers -Settings $settings `
    -Description "Next Chapter 生醫轉職雷達：每天更新職缺並上傳到 GitHub (update_and_upload.py)" -Force | Out-Null

Write-Host "排程已建立：$TaskName（每天 08:00、18:00）"
Write-Host "Python：$PythonW"
Write-Host "程式：$Script"
Get-ScheduledTask -TaskName $TaskName | Get-ScheduledTaskInfo | Select-Object TaskName, NextRunTime | Format-Table -AutoSize

if ($RunNow) {
    Start-ScheduledTask -TaskName $TaskName
    Write-Host "已開始第一次更新（約 10 分鐘）。進度：$(Join-Path $Folder 'logs\update.log')"
}

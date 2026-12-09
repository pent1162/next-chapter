# 換新電腦：讓新電腦接手每天更新

線上網站、雲端更新（12:00、22:00）和程式碼都在 GitHub，換電腦不會影響。
新電腦只要接手一件事：**每天 08:00、18:00 抓藥廠／CRO／儀器公司官網，再上傳到 GitHub**（這些官網會擋雲端，只讓一般電腦抓）。

建議用常開機的 Windows 桌機（例如 9950X）。下面每個指令都在 **PowerShell** 執行，一行一個。

---

## 1. 舊電腦：先備份

收藏和投遞追蹤存在瀏覽器裡，OneDrive 不會同步。在舊電腦打開網站 →「投遞追蹤」→ **匯出**，把檔案存到 OneDrive。
本機版（Next-Chapter.html）和線上版的資料是分開的，兩邊有用的都要匯出。

## 2. 新電腦：安裝工具

```powershell
winget install -e --id Python.Python.3.12
```

```powershell
winget install -e --id Git.Git
```

```powershell
winget install -e --id GitHub.cli
```

裝完後**關掉 PowerShell 再重新打開**，新工具才找得到。

## 3. 新電腦：登入 GitHub

```powershell
gh auth login --hostname github.com --git-protocol https --web --scopes workflow
```

問「Authenticate Git with your GitHub credentials?」按 Y。畫面會給一組一次性驗證碼，按 Enter 開瀏覽器，自己登入 GitHub、貼上驗證碼、按 Authorize。

## 4. 新電腦：下載專案

```powershell
gh repo clone pent1162/next-chapter "$env:USERPROFILE\next-chapter-site"
```

## 5. 新電腦：建立排程，並馬上跑一次

```powershell
powershell -ExecutionPolicy Bypass -File "$env:USERPROFILE\next-chapter-site\Next-Chapter\install_schedule.ps1" -RunNow
```

第一次執行時，程式會自動設定上傳用的帳號（用 GitHub 的匿名信箱，不會公開私人 email）。

## 6. 新電腦：確認成功

大約 10 分鐘後：

```powershell
Get-Content "$env:USERPROFILE\next-chapter-site\Next-Chapter\logs\update.log" -Tail 5 -Encoding UTF8
```

最後一行是「已上傳到 GitHub」就完成了。打開線上網站，「資料更新於」應該是剛剛的時間。
之後要立即更新，雙擊 `OneDrive\Next-Chapter\update_jobs.bat`。

## 7. 新電腦：匯入備份

在新電腦的瀏覽器打開網站 →「投遞追蹤」→ 匯入第 1 步存的檔案。

## 8. 舊電腦：停用

新電腦確認可以上傳之後，在舊電腦執行：

```powershell
Unregister-ScheduledTask -TaskName NextChapter-JobUpdate -Confirm:$false
```

```powershell
gh auth logout --hostname github.com
```

然後再重置電腦。兩台電腦同時跑也不會壞（資料衝突時以最後上傳的為準），只是會重複抓取。

---

## Mac（例如 M4 Max）

- **看網站**：線上版直接開；本機版 `Next-Chapter.html` 會透過 OneDrive 同步過來，Windows 電腦每次更新後也會跟著更新。
- **負責更新**：Python 程式在 Mac 上可以執行（`python3 ~/next-chapter-site/Next-Chapter/update_and_upload.py`），但 `.bat`、`.ps1` 和工作排程器是 Windows 專用，Mac 要另外設定排程（launchd），目前還沒有做。Mac 筆電闔上會睡眠，排程不如桌機穩定。

## 如果出問題

- 紀錄檔：`next-chapter-site\Next-Chapter\logs\update.log`
- 「找不到 GitHub CLI」或「讀不到 GitHub 帳號」：回到第 2、3 步
- 線上網站超過 36 小時沒拿到藥廠／CRO 官網的職缺，會出現黃色提醒

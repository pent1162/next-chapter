# Next Chapter｜生醫轉職雷達

給生醫研究者的轉職職缺雷達。每天自動彙整臨床研究、法規、醫學寫作、產品／專案、資料分析、醫學事務、應用科學（FAS）職缺，台北內湖・南港・汐止優先。

網站：https://pent1162.github.io/next-chapter/

## 怎麼運作

- `Next-Chapter/fetch_jobs.py`：抓職缺、分類，產生 `Next-Chapter/jobs-data.js`（只用 Python 內建套件）
- `Next-Chapter/update_and_upload.py`：在自己的電腦執行 `fetch_jobs.py`（全部來源），再把職缺資料上傳到這個專案
- `Next-Chapter/install_schedule.ps1`、`Next-Chapter/update_jobs.bat`：在 Windows 建立每天排程／雙擊立即更新（不寫死路徑）
- 換新電腦：見 [SETUP_NEW_PC.md](SETUP_NEW_PC.md)
- `.github/workflows/update-jobs.yml`：GitHub Actions 雲端補抓，並發布到 GitHub Pages
- `index.html`：網站本體，讀取 `Next-Chapter/jobs-data.js`

| 時間（台灣） | 誰更新 | 範圍 |
|---|---|---|
| 08:00、18:00 | 電腦（Windows 工作排程器） | 全部來源 |
| 12:00、22:00 | GitHub Actions | 藥廠／CRO／儀器公司官網以外的來源 |

藥廠／CRO／儀器公司官網（Workday）會擋 GitHub 雲端的伺服器（HTTP 429），所以只能由電腦抓；雲端更新時沿用上次的結果，超過 7 天沒更新就會從網站消失。
每次有人上傳（push）到 `main`，網站會自動重新發布。

雲端立即更新：Actions → Update jobs → Run workflow。

## 職缺來源

自動彙整：台灣就業通開放資料、Yourator、醫藥品查驗中心（CDE）、藥廠／CRO 與儀器公司官網（Workday）、歐美生技公司（Greenhouse）。
104、1111、Cake、Glassdoor 有機器人驗證，不自動抓取，只在網站提供一鍵搜尋。

職缺內容以原始頁面為準。收藏與投遞追蹤只存在使用者自己的瀏覽器，不會上傳。

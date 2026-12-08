# Next Chapter｜生醫轉職雷達

給生醫研究者的轉職職缺雷達。每天自動彙整臨床研究、法規、醫學寫作、產品／專案、資料分析、醫學事務、應用科學（FAS）職缺，台北內湖・南港・汐止優先。

## 怎麼運作

- `Next-Chapter/fetch_jobs.py`：抓職缺、分類，產生 `Next-Chapter/jobs-data.js`（只用 Python 內建套件）
- `.github/workflows/update-jobs.yml`：GitHub Actions 每天台灣時間 08:00、18:00 執行，更新資料並發布到 GitHub Pages
- `index.html`：網站本體，讀取 `Next-Chapter/jobs-data.js`

立即更新：Actions → Update jobs → Run workflow。

## 職缺來源

自動彙整：台灣就業通開放資料、Yourator、醫藥品查驗中心（CDE）、藥廠／CRO 與儀器公司官網（Workday）、歐美生技公司（Greenhouse）。
104、1111、Cake、Glassdoor 有機器人驗證，不自動抓取，只在網站提供一鍵搜尋。

職缺內容以原始頁面為準。收藏與投遞追蹤只存在使用者自己的瀏覽器，不會上傳。

# -*- coding: utf-8 -*-
"""
Next Chapter｜在自己的電腦更新職缺，並上傳到線上網站
====================================================

為什麼要在電腦上跑？
  藥廠／CRO／儀器公司官網（Workday）會擋 GitHub 雲端的伺服器（HTTP 429），
  只有從一般電腦連線才抓得到。所以：
    - 電腦：每天 08:00、18:00 抓「全部」來源，再上傳到 GitHub
    - 雲端（GitHub Actions）：每天 12:00、22:00 補抓其他來源

這支程式依序做這些事：
  0. 檢查這個專案的 git 設定（換新電腦時會自動設好上傳用的帳號）
  1. 從 GitHub 下載最新版（拿到雲端剛更新的職缺）
  2. 執行 fetch_jobs.py 抓全部來源的職缺
  3. 把網頁和職缺資料複製到 OneDrive（本機版 Next-Chapter.html 用）
  4. 把職缺資料上傳到 GitHub → 線上網站幾分鐘後自動更新

怎麼執行？
  - 自動：Windows 工作排程器 NextChapter-JobUpdate（用同資料夾的 install_schedule.ps1 建立）
  - 手動：雙擊同資料夾的 update_jobs.bat，或 OneDrive\\Next-Chapter\\update_jobs.bat

換新電腦：看專案最上層的 SETUP_NEW_PC.md。
紀錄寫在同資料夾的 logs\\update.log（和 fetch_jobs.py 同一個檔）。
只上傳職缺資料（jobs-data.js、jobs_db.json），不會動到你改過但還沒上傳的程式碼。
"""

import datetime as dt
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent          # 專案裡的 Next-Chapter 資料夾
REPO = HERE.parent                              # 整個 git 專案
FETCHER = HERE / "fetch_jobs.py"
DATA_FILES = ["Next-Chapter/jobs-data.js", "Next-Chapter/jobs_db.json"]
LOG_FILE = HERE / "logs" / "update.log"
GIT = shutil.which("git") or r"C:\Program Files\Git\cmd\git.exe"
GH = shutil.which("gh") or r"C:\Program Files\GitHub CLI\gh.exe"   # GitHub CLI（用它的登入上傳）
CRED_KEY = "credential.https://github.com.helper"
FETCH_TIMEOUT_MIN = 45
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)   # 背景執行時不要跳出黑色視窗


def find_local_site():
    """找 OneDrive 裡的 Next-Chapter 資料夾（Windows 和 Mac 的 OneDrive 位置不同）；找不到就回傳 None"""
    places = [Path(os.environ[v]) for v in ("OneDrive", "OneDriveConsumer", "OneDriveCommercial")
              if os.environ.get(v)]
    places.append(Path.home() / "OneDrive")
    mac_cloud = Path.home() / "Library" / "CloudStorage"
    if mac_cloud.is_dir():
        places += sorted(mac_cloud.glob("OneDrive*"))
    for place in places:
        if (place / "Next-Chapter").is_dir():
            return place / "Next-Chapter"
    return None


def log(msg):
    line = f"[{dt.datetime.now():%Y-%m-%d %H:%M:%S}] {msg}"
    if sys.stdout:  # 用 pythonw 在背景執行時沒有視窗，就只寫進 log 檔
        try:
            print(line, flush=True)
        except Exception:
            pass
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    with LOG_FILE.open("a", encoding="utf-8") as f:
        f.write(line + "\n")


def git(*args, timeout=180):
    """執行一個 git 指令；不會跳出登入視窗（需要登入時直接失敗並寫進紀錄）"""
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", GCM_INTERACTIVE="never")
    try:
        return subprocess.run([GIT, *args], cwd=REPO, env=env, capture_output=True,
                              text=True, encoding="utf-8", errors="replace",
                              timeout=timeout, creationflags=NO_WINDOW)
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(args, 1, "", f"git {args[0]} 超過 {timeout} 秒沒有回應")


def last_line(result):
    text = (result.stderr or result.stdout or "").strip().splitlines()
    return text[-1] if text else f"exit {result.returncode}"


def sync_with_github():
    """下載 GitHub 上的最新版；職缺資料有衝突時以這台電腦的版本為準"""
    r = git("pull", "--rebase", "-X", "theirs", "--autostash")
    if r.returncode != 0:
        git("rebase", "--abort")  # 卡在一半就復原，不留下半套狀態
        log(f"  和 GitHub 同步失敗：{last_line(r)}")
        return False
    return True


def ensure_git_setup():
    """換新電腦時自動設好：上傳用 GitHub CLI 的登入、提交者用 GitHub 的匿名信箱（不會公開私人 email）"""
    if not Path(GH).exists() and not shutil.which("gh"):
        log("  找不到 GitHub CLI（gh）：無法上傳。請安裝後執行 gh auth login（見 SETUP_NEW_PC.md）")
        return False
    helper = f"!'{Path(GH).as_posix()}' auth git-credential"
    current = git("config", "--local", "--get-all", CRED_KEY).stdout.splitlines()
    if current != ["", helper]:
        # 第一行空白 = 不用系統預設的登入方式（避免背景執行時跳出登入視窗）
        git("config", "--local", "--unset-all", CRED_KEY)
        git("config", "--local", "--add", CRED_KEY, "")
        git("config", "--local", "--add", CRED_KEY, helper)
        log("  已設定上傳用的 GitHub 登入（GitHub CLI）")
    if not git("config", "--local", "user.email").stdout.strip():
        try:
            r = subprocess.run([GH, "api", "user", "--jq", '.login + " " + (.id | tostring)'],
                               capture_output=True, text=True, timeout=60, creationflags=NO_WINDOW)
            login, uid = r.stdout.split()
        except Exception:
            log("  讀不到 GitHub 帳號：請先執行 gh auth login（見 SETUP_NEW_PC.md）")
            return False
        git("config", "--local", "user.name", login)
        git("config", "--local", "user.email", f"{uid}+{login}@users.noreply.github.com")
        log(f"  已設定提交者：{login}（GitHub 匿名信箱）")
    return True


def copy_to_local_site():
    """把網頁和職缺資料複製到 OneDrive，讓本機版 Next-Chapter.html 也是最新的"""
    local = find_local_site()
    if not local:
        log("  找不到 OneDrive\\Next-Chapter 資料夾，略過本機版")
        return
    copies = [(HERE / "jobs-data.js", local / "jobs-data.js"),
              (REPO / "index.html", local.parent / "Next-Chapter.html")]
    for src, dst in copies:
        if dst.exists() and dst.read_bytes() == src.read_bytes():
            continue
        tmp = dst.with_name(dst.name + ".tmp")
        shutil.copyfile(src, tmp)
        tmp.replace(dst)
        log(f"  已更新本機版：{dst}")


def main():
    log("===== 電腦更新＋上傳：開始 =====")
    can_upload = ensure_git_setup()

    # 1. 下載最新版
    if sync_with_github():
        log("  已下載 GitHub 最新版")

    # 2. 抓全部來源（電腦不受 Workday 限制，所以不略過）
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    env.pop("NC_SKIP_WORKDAY", None)
    try:
        # 雙擊 bat 時進度會直接顯示在視窗裡；背景執行時用的是 pythonw，本來就沒有視窗
        p = subprocess.run([sys.executable, str(FETCHER)], cwd=HERE, env=env,
                           timeout=FETCH_TIMEOUT_MIN * 60)
    except subprocess.TimeoutExpired:
        log(f"抓職缺超過 {FETCH_TIMEOUT_MIN} 分鐘，這次不上傳")
        return 1
    if p.returncode != 0:
        log("抓職缺失敗（詳見上方紀錄），這次不上傳")
        return 1

    # 3. 複製一份給本機版網站
    copy_to_local_site()

    # 4. 上傳職缺資料
    if not can_upload:
        log("這台電腦還沒設定好 GitHub，這次只更新本機版")
        return 1
    git("add", *DATA_FILES)
    if git("diff", "--cached", "--quiet").returncode == 0:
        log("職缺沒有變動，不用上傳")
        return 0
    r = git("commit", "-m", f"Update jobs from PC {dt.datetime.now():%Y-%m-%d %H:%M}")
    if r.returncode != 0:
        log(f"建立上傳紀錄失敗：{last_line(r)}")
        return 1
    for attempt in range(1, 4):
        sync_with_github()  # 雲端可能剛好也更新過，先合併再上傳
        r = git("push", timeout=120)
        if r.returncode == 0:
            log("已上傳到 GitHub，線上網站幾分鐘後更新")
            return 0
        log(f"  上傳失敗（第 {attempt} 次）：{last_line(r)}")
        time.sleep(30)
    log("上傳失敗；資料已存在電腦上，下次更新會一起上傳")
    return 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:
        log(f"未預期錯誤：{type(e).__name__}: {e}")
        sys.exit(1)

# -*- coding: utf-8 -*-
"""
Next Chapter｜生醫轉職雷達 — 職缺自動更新程式
==================================================

這支程式做什麼？
  1. 從「有開放資料或公開職缺 API」的來源抓職缺
  2. 依你的轉職方向分類（臨床研究／法規／醫學寫作／產品專案／資料分析／醫學事務）
  3. 判斷地點（內湖・南港・汐止最優先）、職級、是否生醫相關
  4. 寫成 jobs-data.js；打開 Next-Chapter.html 就會讀到最新職缺

怎麼執行？
  - 電腦：update_and_upload.py 會先執行這支程式，再把結果上傳到 GitHub
      手動：雙擊 OneDrive\\Next-Chapter\\update_jobs.bat
      自動：Windows「工作排程器」每天 08:00、18:00（工作名稱 NextChapter-JobUpdate）
  - 雲端：GitHub Actions 每天 12:00、22:00，設 NC_SKIP_WORKDAY=1 略過 Workday 官網

只用 Python 內建套件，不需要 pip install。

為什麼沒有自動抓 104、1111、Cake、Glassdoor？
  這些網站有 Cloudflare／人機驗證，表示不允許程式自動抓取。網頁上改成
  「一鍵帶關鍵字到原站搜尋」。不要試圖繞過驗證。

想調整搜尋範圍？只要改下面「1. 設定區」，其他程式碼不用動。
"""

import datetime as dt
import html
import json
import os
import re
import sys
import time
import traceback
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

# ============================================================
# 1. 設定區（可以自己改）
# ============================================================

# 台灣就業通（勞動部開放資料）：用「郵遞區號」抓該區的全部職缺，再由程式篩選。
# 前三個是你的首選地區；其餘是台北市藥廠、CRO 常見的辦公區。
TAIWANJOBS_ZIPS = [
    ("114", "台北市內湖區"),
    ("115", "台北市南港區"),
    ("221", "新北市汐止區"),
    ("110", "台北市信義區"),
    ("105", "台北市松山區"),
    ("106", "台北市大安區"),
    ("104", "台北市中山區"),
    ("100", "台北市中正區"),
]

# Yourator：用關鍵字搜尋（新創、醫材、數位健康公司較多）
YOURATOR_KEYWORDS = [
    "臨床", "法規", "查驗登記", "醫學", "醫藥", "醫材", "生技", "生醫",
    "Clinical", "Regulatory", "Medical", "Biotech", "Pharma",
    "生物資訊", "Bioinformatics", "資料分析", "數據分析", "醫療 專案", "醫療 產品",
    "應用工程師", "應用科學家", "技術支援 生技", "Application Scientist", "流式細胞",
]

# 藥廠／CRO 官網（Workday 職缺系統）：(顯示名稱, tenant, 伺服器, 站台)
# 這些公司在台北設有辦公室，常徵 CRA、法規、MSL、醫學寫作、統計程式等職位。
WORKDAY_COMPANIES = [
    ("IQVIA", "iqvia", "wd1", "IQVIA"),
    ("Parexel", "parexel", "wd1", "Parexel_External_Careers"),
    ("Fortrea", "fortrea", "wd1", "Fortrea"),
    ("Syneos Health", "syneoshealth", "wd12", "Syneos_Health_External_Site"),
    ("ICON", "icon", "wd3", "broadbean_external"),
    ("Thermo Fisher／PPD", "thermofisher", "wd5", "ThermoFisherCareers", "instrument"),
    ("Pfizer", "pfizer", "wd1", "PfizerCareers"),
    ("MSD", "msd", "wd5", "SearchJobs"),
    ("Johnson & Johnson", "jj", "wd5", "JJ"),
    ("Amgen", "amgen", "wd1", "Careers"),
    ("GSK", "gsk", "wd5", "GSKCareers"),
    ("BeiGene／BeOne", "beigene", "wd5", "BeiGene"),
    ("Bristol Myers Squibb", "bristolmyerssquibb", "wd5", "BMS"),
    ("Novartis", "novartis", "wd3", "Novartis_Careers"),
    ("AstraZeneca", "astrazeneca", "wd3", "Careers"),
    ("Sanofi", "sanofi", "wd3", "SanofiCareers"),
    ("Gilead", "gilead", "wd1", "gileadcareers"),
    ("Roche", "roche", "wd3", "roche-ext"),
    ("Illumina", "illumina", "wd1", "illumina-careers"),
    ("Medtronic", "medtronic", "wd1", "MedtronicCareers"),
    # ↓ 儀器／試劑公司：應用科學家（FAS）、技術支援的主要雇主；多搜尋一次 "Application Scientist"
    ("BD", "bdx", "wd1", "EXTERNAL_CAREER_SITE_USA", "instrument"),
    ("Danaher（Beckman Coulter、Leica、Cytiva…）", "danaher", "wd1", "DanaherJobs", "instrument"),
    ("Agilent", "agilent", "wd5", "Agilent_Careers", "instrument"),
    ("Bio-Techne", "biotechne", "wd5", "BioTechne", "instrument"),
    ("Abbott", "abbott", "wd5", "abbottcareers", "instrument"),
]
# 在每家公司官網搜尋哪些詞：(搜尋詞, 最多取幾筆)。想看日本或美國可加 ("Japan", 40)。
WORKDAY_QUERIES = [("Taiwan", 100), ("Singapore", 20), ("Remote", 20)]
# 標記 "instrument" 的公司改用這組搜尋詞
INSTRUMENT_QUERIES = [("Taiwan", 100), ("Application Scientist", 20), ("Field Application", 20), ("Singapore", 20)]

# 歐美生技公司官網（Greenhouse／Lever 公開職缺 API）：補足海外、遠端職缺
GREENHOUSE_BOARDS = [
    ("Natera", "natera"),
    ("Flatiron Health", "flatironhealth"),
    ("Recursion", "recursionpharmaceuticals"),
    ("Komodo Health", "komodohealth"),
    ("AbCellera", "abcellera"),
    ("Precision for Medicine（CRO）", "precisionmedicinegroup"),
    ("HealthVerity（RWE）", "healthverity"),
    ("Truveta（RWE）", "truveta"),
    ("PathAI", "pathai"),
    ("Freenome", "freenome"),
    ("Adaptive Biotechnologies", "adaptivebiotechnologies"),
    ("Parse Biosciences（單細胞）", "parsebiosciences"),
]
LEVER_BOARDS = [
    # ("Veeva Systems", "veeva"),  # 已停用：多為軟體顧問職，會淹沒其他職缺
]

# 每次連線之間停多久（秒）。請保持禮貌，不要改太小。
DELAY = 1.2
WORKDAY_DELAY = 1.5
# 每次執行最多補抓幾筆 Workday 職缺詳細內容（地點、刊登日、摘要）。
# 只補抓台灣職缺與「多個地點」的職缺；海外職缺用列表資訊就好，節省時間。
WORKDAY_DETAIL_LIMIT = 120
# 某來源暫時失敗時，保留它上次成功抓到的職缺幾天
KEEP_DAYS_WHEN_SOURCE_FAILS = 7

# ============================================================
# 2. 分類規則（看職稱判斷轉職方向；不分大小寫）
# ============================================================

CATEGORY_RULES = {
    "clinical": r"臨床|試驗|研究護理|CRA\b|CRC\b|clinical (research|trial|operation|scientist|study|project|development|lead|monitor|site|program|team)|"
                r"\bstudy (manager|start|lead|coordinator|director)|site (manager|activation|readiness|start|management)|"
                r"patient & site|\bmonitor(ing)?\b|trial (manager|lead|coordinator)|feasibility",
    "regulatory": r"法規|查驗登記|藥事|藥物安全|藥物警戒|審查|regulatory|registration|submission|\bCMC\b|QPPV|pharmacovigilance|"
                  r"drug safety|safety (scientist|physician|specialist|associate|lead|manager)|\bGCP\b|\bGVP\b|"
                  r"quality assurance|品保|reviewer|labeling|inspection readiness",
    "writing": r"醫學寫作|醫學編輯|科學寫作|撰稿|文件撰寫|medical writ|scientific writ|writer|medical communication|"
               r"scientific communication|publication|medical editor|editor\b|content (scientist|specialist|writer)|編輯",
    "product": r"專案|產品經理|產品企劃|產品專員|project manag|program manag|product manag|portfolio|\bPMO\b|product owner|"
               r"business development|事業開發|alliance|技術移轉|tech(nology)? transfer|策略|strategy|launch",
    "data": r"資料分析|數據分析|資料科學|數據科學|統計|生物資訊|生資|流行病|醫療科技評估|藥物經濟|"
            r"data analy|data scien|data manag|statistic|biostat|bioinformatic|computational bio|"
            r"\bRWE\b|real[- ]world|epidemiolog|HEOR|health economic|outcomes research|\bHTA\b|"
            r"analyst|分析師|analytics|insight|machine learning|\bAI scientist|statistical programm",
    "medical": r"MSL|medical science liaison|medical scientific liaison|醫學事務|醫藥學術|學術專員|medical affairs|"
               r"medical advisor|medical manager|medical lead|medical director|medical information|醫學資訊|"
               r"scientific affairs|market access|scientific advisor|field medical|\bKOL\b",
    "application": r"application(s)? (scientist|specialist|support|engineer|manager|lead|consultant)|field application|"
                   r"\bFAS\b|technical (support|application|specialist|solution)|scientific support|support scientist|"
                   r"customer (application|support scientist)|instrument specialist|product specialist|"
                   r"應用(工程師|科學家|專員|專家|支援)|技術支援|產品應用|技術應用|cytometr|流式",
}
# 職稱含這些字就不收（業務、會計、人資、實習、現場作業等，不是本次轉職目標）
EXCLUDE_TITLE = (
    r"業務|sales|account (executive|manager|specialist|director)|key account|representative|\brep\b|"
    r"門市|店長|司機|作業員|技術員|工讀|實習|intern\b|internship|會計|出納|accountant|accounting|payroll|"
    r"人資|人力資源|\bHR\b|human resource|talent|recruit|招募|總機|保全|清潔|廚|driver|warehouse|倉管|"
    r"系統分析|財務分析|證券分析|投資分析|financial analyst|credit analyst|FP&A|IT analyst|"
    r"環保法規|工安|消防|建築|土木|營建|房仲|保險業務|理專|客服|customer service|"
    r"marketing executive|brand manager|行銷專員|"
    r"總務|行政管理組|行政專員|行政助理|資訊專員|採購|purchas|procurement|buyer|"
    r"security|cyber|資安|後端|前端|全端|軟體工程|software engineer|developer|devops|"
    r"\bSAP\b|ariba|salesforce|\bERP\b|oracle|workday|servicenow"
)
# 公司或職缺內容含這些字，視為「生醫相關」
BIO_HINT = (
    r"醫|藥|生技|生物|臨床|健康|基因|檢驗|疫苗|醫材|照護|"
    r"pharm|bio|medic|health|clinic|life scien|genom|diagnos|therap|oncolog|vaccine|hospital|\bCRO\b|"
    r"ortho|dental|surg|patient|\bdrug|molecul|\bcell\b|細胞|immun"
)
PHD_HINT = r"博士|ph\.?\s?d|doctorate|doctoral"
# 提到流式細胞儀 → 卡片標「流式細胞」，推薦排序加分（你的 20 年專長）
FLOW_HINT = r"cytometr|流式|flow cyto|FACS|spectral flow|immunophenotyp"
LEVEL_RULES = [
    ("lead", r"director|head of|\bhead\b|\bVP\b|vice president|總監|處長|協理|副總|chief"),
    ("senior", r"senior|\bsr\.?\b|manager|principal|\blead\b|staff|資深|經理|主任|主管|副理|組長|\bIII\b|\bIV\b"),
    ("entry", r"junior|\bjr\.?\b|assistant|associate(?! director)|trainee|graduate|\bI\b|助理|初階|儲備|新鮮人"),
]

# ============================================================
# 3. 程式本體（不需要改）
# ============================================================

HERE = Path(__file__).resolve().parent
OUT_JS = HERE / "jobs-data.js"
DB_FILE = HERE / "jobs_db.json"
LOG_FILE = HERE / "logs" / "update.log"
UA = "Mozilla/5.0 (compatible; NextChapterJobRadar/1.0; personal job search)"
TODAY = dt.date.today()

_cat_re = {k: re.compile(v, re.I) for k, v in CATEGORY_RULES.items()}
_exclude_re = re.compile(EXCLUDE_TITLE, re.I)
_bio_re = re.compile(BIO_HINT, re.I)
_phd_re = re.compile(PHD_HINT, re.I)
_flow_re = re.compile(FLOW_HINT, re.I)
_level_re = [(k, re.compile(v, re.I)) for k, v in LEVEL_RULES]


def log(msg):
    line = f"[{dt.datetime.now():%Y-%m-%d %H:%M:%S}] {msg}"
    if sys.stdout:  # 用 pythonw 在背景執行時沒有視窗，就只寫進 log 檔
        try:
            print(line, flush=True)
        except Exception:
            pass
    try:
        LOG_FILE.parent.mkdir(exist_ok=True)
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass


def http(url, post_json=None, retries=2, timeout=45):
    """下載網址內容（bytes）。遇到暫時性錯誤（429 太頻繁、5xx）會等一下再試。"""
    headers = {
        "User-Agent": UA,
        "Accept": "application/json, text/html;q=0.9, */*;q=0.8",
        "Accept-Language": "zh-TW,zh;q=0.9,en;q=0.8",
    }
    body = None
    if post_json is not None:
        body = json.dumps(post_json).encode("utf-8")
        headers["Content-Type"] = "application/json"
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(url, data=body, headers=headers)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504) and attempt < retries:
                time.sleep(20 * (attempt + 1))
                continue
            raise
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            if attempt < retries:
                time.sleep(5)
                continue
            raise


def clean_text(s, limit=None):
    s = html.unescape(re.sub(r"<[^>]+>", " ", s or ""))
    s = re.sub(r"\s+", " ", s).strip()
    if limit and len(s) > limit:
        s = s[:limit].rstrip() + "…"
    return s


def iso_date(s):
    """把各種日期格式統一成 YYYY-MM-DD；看不懂就回傳空字串。"""
    if not s:
        return ""
    s = str(s).strip()
    m = re.match(r"(\d{4})[-/]?(\d{2})[-/]?(\d{2})", s)
    if m:
        return f"{m.group(1)}-{m.group(2)}-{m.group(3)}"
    return ""


def posted_from_text(text):
    """Workday 的 'Posted 5 Days Ago' → 推算日期"""
    t = (text or "").lower()
    if "today" in t:
        return TODAY.isoformat()
    if "yesterday" in t:
        return (TODAY - dt.timedelta(days=1)).isoformat()
    m = re.search(r"(\d+)\+?\s*days? ago", t)
    if m and "+" not in t:
        return (TODAY - dt.timedelta(days=int(m.group(1)))).isoformat()
    return ""


# ---------- 分類 ----------

def classify(job, default_cats=None):
    """回傳 True 代表保留這筆職缺，並在 job 裡填入分類、地區、職級等欄位。"""
    title = job["title"]
    if _exclude_re.search(title):
        return False
    cats = [k for k, rx in _cat_re.items() if rx.search(title)]
    # 例如 CDE 的「審查員」「研究員」沒寫方向，預設歸為法規；但資訊、行政類不套用
    if not cats and default_cats and not re.search(r"資訊|系統|工程|行政|總務|秘書|法務|採購", title):
        cats = list(default_cats)
    if not cats:
        return False
    context = " ".join([title, job.get("company", ""), job.get("_bio_text", "")])
    bio = bool(job.get("_bio_source")) or bool(_bio_re.search(context))
    # 非生醫的職缺只保留「資料分析」（跨產業可行），其他方向需要生醫相關
    if not bio and "data" not in cats:
        return False
    job["cats"] = cats
    job["bio"] = bio
    job["level"] = next((k for k, rx in _level_re if rx.search(title)), "mid")
    job["phd"] = bool(_phd_re.search(" ".join([job.get("edu", ""), job.get("_phd_text", ""), title])))
    job["flow"] = bool(_flow_re.search(" ".join([title, job.get("snippet", ""), job.get("_phd_text", "")])))
    loc = job.get("location", "")
    job["remote"] = bool(re.search(r"remote|遠端|遠程|居家|home[- ]based|anywhere|virtual", loc + " " + title, re.I))
    job["region"] = region_of(loc, job["remote"])
    return True


def region_of(loc, remote):
    if re.search(r"內湖|南港|汐止|neihu|nangang|xizhi|hsichih", loc, re.I):
        return "neihu"
    if re.search(r"台北|臺北|新北|taipei", loc, re.I):
        return "taipei"
    if re.search(r"台灣|臺灣|taiwan|新竹|桃園|台中|臺中|台南|臺南|高雄|基隆|宜蘭|苗栗|彰化|嘉義|屏東|花蓮|台東|臺東|[縣市]", loc, re.I):
        return "taiwan"
    # 「US Remote」這類限定國家的遠端，通常要住在該國 → 算海外（卡片上仍標「可遠端」）
    country_bound = re.search(
        r"\bUS\b|USA|United States|U\.S\.|Canada|United Kingdom|\bUK\b|Europe|Germany|France|Spain|Italy|"
        r"Poland|Netherlands|Ireland|India|Brazil|Mexico|Japan|Korea|China|Australia|Singapore|Malaysia|"
        r"Philippines|Thailand|Vietnam|Hong Kong|,\s*[A-Z]{2}\b", loc)
    if remote and not country_bound:
        return "remote"
    return "overseas"


# ---------- 各來源 ----------

def src_taiwanjobs():
    field_re = re.compile(r"<([A-Z0-9_]+)（[^>]*?）>(.*?)</\1（", re.S)
    jobs = []
    for zipno, area in TAIWANJOBS_ZIPS:
        raw = http(f"https://free.taiwanjobs.gov.tw/webservice_taipei/Webservice.ashx?zipno={zipno}&count=1000")
        text = raw.decode("utf-8", "replace")
        n = 0
        for block in text.split("<Data>")[1:]:
            f = {}
            for tag, val in field_re.findall(block):
                val = val.strip()
                if val.startswith("<![CDATA["):
                    val = val[9:]
                if val.endswith("]]>"):
                    val = val[:-3]
                f[tag] = html.unescape(val).strip()
            title = f.get("OCCU_DESC", "")
            url = f.get("URL_QUERY", "")
            if not title or not url:
                continue
            emp = re.search(r"EMPLOYER_ID=([\w-]+)", url)
            hire = re.search(r"HIRE_ID=([\w-]+)", url)
            ext = f"{emp.group(1) if emp else ''}-{hire.group(1)}" if hire else url
            lo, hi = f.get("NT_L", "-"), f.get("NT_U", "-")
            salary_note = f.get("SALARYCD", "")
            if lo.isdigit() and hi.isdigit() and int(hi) > 0:
                kind = "時薪" if "時" in salary_note else "月薪"
                salary = f"{kind} {int(lo):,}–{int(hi):,} 元"
            else:
                salary = clean_text(salary_note, 40)
            detail = f.get("JOB_DETAIL", "")
            jobs.append({
                "src": "taiwanjobs",
                "ext": ext,
                "title": clean_text(title, 120),
                "company": clean_text(f.get("COMPNAME", ""), 80),
                "location": f.get("CITYNAME", area),
                "url": url,
                "salary": salary,
                "posted": iso_date(f.get("TRANDATE", "")),
                "snippet": clean_text(detail, 220),
                "edu": f.get("EDGRDESC", ""),
                "exp": f.get("EXPERIENCE", ""),
                # 只用職務小類別判斷生醫相關（工作內容太雜，容易誤判）
                "_bio_text": f.get("CJOB_NAME2", ""),
                "_phd_text": detail,
            })
            n += 1
        log(f"  台灣就業通 {zipno} {area}: {n} 筆原始職缺")
        time.sleep(DELAY)
    return jobs


def src_yourator():
    found = {}
    for kw in YOURATOR_KEYWORDS:
        for page in (1, 2):
            q = urllib.parse.urlencode({"term[]": kw, "page": page})
            data = json.loads(http(f"https://www.yourator.co/api/v4/jobs?{q}"))
            payload = data.get("payload", {})
            for j in payload.get("jobs", []):
                comp = j.get("company") or {}
                tags = " ".join(str(t.get("name", t)) if isinstance(t, dict) else str(t) for t in (j.get("tags") or []))
                found[str(j["id"])] = {
                    "src": "yourator",
                    "ext": str(j["id"]),
                    "title": clean_text(j.get("name", ""), 120),
                    "company": clean_text(comp.get("brand", ""), 80),
                    "location": j.get("location", "") or "",
                    "url": "https://www.yourator.co" + (j.get("path") or ""),
                    "salary": clean_text(j.get("salary", ""), 40),
                    "posted": "",
                    "snippet": clean_text(f"{j.get('lastActiveAt', '')} {tags}", 160),
                    "_bio_text": tags + " " + (comp.get("enName") or ""),
                }
            time.sleep(DELAY)
            if not payload.get("hasMore"):
                break
    return list(found.values())


def src_cde():
    """財團法人醫藥品查驗中心（台北南港）人才招募"""
    found = {}
    # 職缺列表頁：每列是 <a class="vacanciesbtn">職稱</a> … jobUuid=…，下面接一張詳細資料表
    row_re = re.compile(r'class="vacanciesbtn"[^>]*>(.*?)</a>(.*?)(?=class="vacanciesbtn"|</tbody>)', re.S)
    for node in ("13531", "56755"):
        list_url = f"https://www.cde.org.tw/joincde/1409/1999/{node}/jobList"
        try:
            page = http(list_url).decode("utf-8", "replace")
        except urllib.error.HTTPError:
            continue
        for title, rest in row_re.findall(page):
            m = re.search(r"jobUuid=([\w-]+)", rest)
            if not m:
                continue
            uuid = m.group(1)
            detail = clean_text(rest)
            found[uuid] = {
                "src": "cde",
                "ext": uuid,
                "title": clean_text(title, 140),
                "company": "財團法人醫藥品查驗中心（CDE）",
                "location": "台北市南港區",
                "url": f"https://www.cde.org.tw/joincde/1409/1999/{node}/jobDetail?jobUuid={uuid}",
                "salary": "",
                "posted": "",
                "snippet": clean_text(re.sub(r"我要應徵|詳細資料", "", detail), 220),
                "_bio_source": True,
                "_phd_text": detail,
            }
        time.sleep(DELAY)
    return list(found.values())


def src_workday(name, tenant, wd, site, queries=None):
    host = f"{tenant}.{wd}.myworkdayjobs.com"
    api = f"https://{host}/wday/cxs/{tenant}/{site}"
    found = {}
    for query, cap in (queries or WORKDAY_QUERIES):
        offset, total = 0, None
        while offset < cap:
            data = json.loads(http(api + "/jobs", post_json={
                "appliedFacets": {}, "limit": 20, "offset": offset, "searchText": query}))
            if total is None:
                total = data.get("total") or 0
            posts = data.get("jobPostings") or []
            for p in posts:
                path = p.get("externalPath")
                if not path:
                    continue
                found[path] = {
                    "src": f"wd-{tenant}",
                    "ext": path,
                    "title": clean_text(p.get("title", ""), 140),
                    "company": name,
                    "location": p.get("locationsText", "") or "",
                    "url": f"https://{host}/{site}{path}",
                    "salary": "",
                    "posted": posted_from_text(p.get("postedOn")),
                    "snippet": "",
                    "_bio_source": True,
                    "_detail_api": api + path,
                }
            offset += 20
            time.sleep(WORKDAY_DELAY)
            if not posts or offset >= total:
                break
    return list(found.values())


def workday_detail(job):
    # retries=0：被限流（429）就立刻放棄，由主程式略過這家公司剩下的詳細內容
    info = json.loads(http(job["_detail_api"], retries=0, timeout=25)).get("jobPostingInfo", {})
    locs = [info.get("location", "")] + list(info.get("additionalLocations") or [])
    locs = [l for l in locs if l]
    if locs:
        job["location"] = " / ".join(dict.fromkeys(locs))
    if info.get("startDate"):
        job["posted"] = iso_date(info["startDate"])
    desc = clean_text(info.get("jobDescription", ""))
    job["snippet"] = clean_text(desc, 220)
    job["_phd_text"] = desc
    if info.get("remoteType"):
        job["location"] += f"（{info['remoteType']}）"


def src_greenhouse(name, board):
    data = json.loads(http(f"https://boards-api.greenhouse.io/v1/boards/{board}/jobs"))
    out = []
    for j in data.get("jobs", []):
        out.append({
            "src": f"gh-{board}",
            "ext": str(j.get("id")),
            "title": clean_text(j.get("title", ""), 140),
            "company": name,
            "location": (j.get("location") or {}).get("name", ""),
            "url": j.get("absolute_url", ""),
            "salary": "",
            "posted": iso_date(j.get("updated_at", "")),
            "snippet": "",
            "_bio_source": True,
        })
    return out


def src_lever(name, board):
    data = json.loads(http(f"https://api.lever.co/v0/postings/{board}?mode=json"))
    out = []
    for j in data if isinstance(data, list) else []:
        cat = j.get("categories") or {}
        created = j.get("createdAt")
        posted = dt.date.fromtimestamp(created / 1000).isoformat() if created else ""
        loc = cat.get("location", "") or ""
        if (j.get("workplaceType") or "").lower() == "remote":
            loc += "（Remote）"
        desc = j.get("descriptionPlain", "")
        out.append({
            "src": f"lever-{board}",
            "ext": j.get("id", ""),
            "title": clean_text(j.get("text", ""), 140),
            "company": name,
            "location": loc,
            "url": j.get("hostedUrl", ""),
            "salary": "",
            "posted": posted,
            "snippet": clean_text(desc, 220),
            "_phd_text": desc,
            "_bio_source": True,
        })
    return out


# ---------- 主流程 ----------

def build_sources():
    """列出所有來源：(來源代碼, 顯示群組, 顯示名稱, 抓取函式, 預設分類)"""
    src = [
        ("taiwanjobs", "台灣就業通", "台灣就業通（勞動部開放資料）", src_taiwanjobs, None),
        ("yourator", "Yourator", "Yourator", src_yourator, None),
        ("cde", "醫藥品查驗中心", "醫藥品查驗中心 CDE（南港）", src_cde, ["regulatory"]),
    ]
    for entry in WORKDAY_COMPANIES:
        name, tenant, wd, site = entry[:4]
        instrument = len(entry) > 4 and entry[4] == "instrument"
        group = "儀器／試劑公司官網" if instrument else "藥廠／CRO 官網"
        queries = INSTRUMENT_QUERIES if instrument else WORKDAY_QUERIES
        src.append((f"wd-{tenant}", group, name,
                    (lambda n=name, t=tenant, w=wd, s=site, q=queries: src_workday(n, t, w, s, q)), None))
    for name, board in GREENHOUSE_BOARDS:
        src.append((f"gh-{board}", "歐美生技官網", name, (lambda n=name, b=board: src_greenhouse(n, b)), None))
    for name, board in LEVER_BOARDS:
        src.append((f"lever-{board}", "歐美生技官網", name, (lambda n=name, b=board: src_lever(n, b)), None))
    return src


def load_db():
    if DB_FILE.exists():
        try:
            return json.loads(DB_FILE.read_text(encoding="utf-8"))
        except Exception:
            log("jobs_db.json 讀取失敗，重新建立")
    return {"jobs": {}, "sources": {}}


def write_atomic(path, text):
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(path)


def main():
    start = time.time()
    log("===== 開始更新職缺 =====")
    db = load_db()
    old_jobs = db.get("jobs", {})
    first_run = not old_jobs
    today = TODAY.isoformat()
    new_jobs = {}
    source_status = db.get("sources", {})
    detail_budget = WORKDAY_DETAIL_LIMIT
    # 環境變數 NC_SKIP_WORKDAY=1：不抓 Workday 公司官網（GitHub 雲端會被 Workday 擋 429），
    # 保留上次在本機抓到的結果（最多 KEEP_DAYS_WHEN_SOURCE_FAILS 天）
    skip_workday = os.environ.get("NC_SKIP_WORKDAY") == "1"
    keep_cutoff = (TODAY - dt.timedelta(days=KEEP_DAYS_WHEN_SOURCE_FAILS)).isoformat()
    if skip_workday:
        log("NC_SKIP_WORKDAY=1：略過 Workday 公司官網，沿用上次結果")

    for key, group, name, fn, default_cats in build_sources():
        if skip_workday and key.startswith("wd-"):
            for jid, job in old_jobs.items():
                if jid.startswith(key + ":") and job.get("lastSeen", "") >= keep_cutoff:
                    new_jobs[jid] = job
            continue
        try:
            raw = fn()
            kept = 0
            detail_blocked = False  # 這家公司的詳細內容被限流後，本次就不再抓
            for job in raw:
                if not classify(job, default_cats):
                    continue
                jid = f"{job['src']}:{job['ext']}"
                prev = old_jobs.get(jid)
                # Workday：新職缺才抓詳細內容；舊職缺沿用上次的內容
                if "_detail_api" in job:
                    if prev and prev.get("detail"):
                        for k in ("location", "posted", "snippet", "phd"):
                            job[k] = prev.get(k, job.get(k))
                        job["flow"] = bool(job.get("flow") or prev.get("flow"))
                        job["remote"] = bool(re.search(r"remote|遠端|遠程|居家|home[- ]based|anywhere|virtual",
                                                       job["location"] + " " + job["title"], re.I))
                        job["region"] = region_of(job["location"], job["remote"])
                        job["detail"] = True
                    elif not detail_blocked and detail_budget > 0 and (
                            job["region"] in ("neihu", "taipei", "taiwan")
                            or re.search(r"\d+\s*(Locations|個地點|个地点)", job["location"], re.I)):
                        try:
                            workday_detail(job)
                            job["detail"] = True
                            detail_budget -= 1
                            classify(job, default_cats)  # 有了完整地點與描述，重新判斷
                        except Exception as e:
                            detail_blocked = True
                            log(f"  {name} 詳細內容暫停（{e}），下次更新再補")
                        time.sleep(WORKDAY_DELAY)
                job = {k: v for k, v in job.items() if not k.startswith("_")}
                job["id"] = jid
                job["group"] = group
                job["source"] = name
                job["firstSeen"] = prev["firstSeen"] if prev else today
                job["initial"] = prev.get("initial", False) if prev else first_run
                job["lastSeen"] = today
                new_jobs[jid] = job
                kept += 1
            source_status[key] = {"group": group, "name": name, "ok": True, "raw": len(raw),
                                  "kept": kept, "lastOk": dt.datetime.now().isoformat(timespec="minutes"),
                                  "error": ""}
            log(f"{name}: 原始 {len(raw)} 筆 → 符合轉職方向 {kept} 筆")
        except Exception as e:
            err = f"{type(e).__name__}: {e}"[:200]
            log(f"{name}: 失敗 {err}")
            if not isinstance(e, (urllib.error.URLError, urllib.error.HTTPError, TimeoutError)):
                log(traceback.format_exc(limit=3))
            st = source_status.get(key, {})
            st.update({"group": group, "name": name, "ok": False, "error": err})
            st.setdefault("lastOk", "")
            source_status[key] = st
            # 保留這個來源上次成功的職缺，避免暫時失敗就把職缺清空
            for jid, job in old_jobs.items():
                if jid.startswith(key + ":") and job.get("lastSeen", "") >= keep_cutoff:
                    new_jobs[jid] = job
        time.sleep(DELAY)

    # 移除已不在設定裡的來源狀態
    valid = {s[0] for s in build_sources()}
    source_status = {k: v for k, v in source_status.items() if k in valid}

    db = {"jobs": new_jobs, "sources": source_status}
    write_atomic(DB_FILE, json.dumps(db, ensure_ascii=False, indent=1))

    payload = {
        "generatedAt": dt.datetime.now().isoformat(timespec="minutes"),
        "sources": [dict(key=k, **v) for k, v in source_status.items()],
        "jobs": sorted(new_jobs.values(), key=lambda j: (j["firstSeen"], j.get("posted", "")), reverse=True),
    }
    js = ("// 由 fetch_jobs.py 自動產生，請勿手動編輯\n"
          "window.NC_DATA = " + json.dumps(payload, ensure_ascii=False) + ";\n")
    write_atomic(OUT_JS, js)
    ok = sum(1 for s in source_status.values() if s.get("ok"))
    log(f"完成：{len(new_jobs)} 筆職缺，{ok}/{len(source_status)} 個來源成功，"
        f"耗時 {time.time() - start:.0f} 秒")

    # log 檔只保留最後 2000 行
    try:
        lines = LOG_FILE.read_text(encoding="utf-8").splitlines()
        if len(lines) > 2000:
            LOG_FILE.write_text("\n".join(lines[-2000:]) + "\n", encoding="utf-8")
    except Exception:
        pass


if __name__ == "__main__":
    try:
        main()
    except Exception:
        log("未預期錯誤：\n" + traceback.format_exc())
        sys.exit(1)

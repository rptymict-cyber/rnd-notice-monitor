#!/usr/bin/env python3
"""R&D 과제 공고 수집기 — 공식 게시판 목록을 읽어 data/notices.json 에 누적 저장한다.

- 한 출처가 실패해도 나머지는 계속 수집한다.
- 이미 수집한 공고는 삭제하지 않고 누적한다(화면에서 기간으로 걸러 보여 준다).
- 접속 전 robots.txt 를 확인하고, 요청 사이에 간격을 둔다.
- 등록 시각이 없는 사이트는 first_seen_at(처음 발견한 시각)만 기록한다. 시각을 지어내지 않는다.
"""
import hashlib, json, re, sys, time
import datetime as dt
from pathlib import Path
from urllib.parse import urljoin, urlparse
from urllib import robotparser

import requests
from bs4 import BeautifulSoup

KST = dt.timezone(dt.timedelta(hours=9))
ROOT = Path(__file__).resolve().parent.parent
DATA_FILE = ROOT / "data" / "notices.json"
UA = "Mozilla/5.0 (compatible; rnd-notice-monitor/1.0; personal use; contact: repo owner)"
SCHEDULE_KST = ["08:00", "12:00", "18:00"]
DETAIL_LIMIT = 25      # 한 번 실행에서 상세 페이지를 읽는 최대 개수
SLEEP = 2.0            # 요청 사이 대기(초)

# ---- 출처 설정 -------------------------------------------------------------
# types: 이 페이지에서 받아들일 유형. 보도자료 게시판은 정식공고를 받지 않는다(공식 공고는 공고 게시판에서).
SOURCES = [
    {"id": "mafra", "name": "농림축산식품부", "org": "농림축산식품부", "enabled": True,
     "pages": [
         {"url": "https://www.mafra.go.kr/bbs/home/791/artclList.do", "link_re": r"artclView\.do",
          "types": ["정식공고", "공모예고", "수요조사", "설명회", "선정결과", "협약안내"]},
         {"url": "https://www.mafra.go.kr/bbs/home/792/artclList.do", "link_re": r"artclView\.do",
          "types": ["공모예고", "수요조사", "설명회"]},
     ]},
    {"id": "rda", "name": "농촌진흥청", "org": "농촌진흥청", "enabled": True, "note": "메인 화면의 공지 목록 기준(시범 연결)",
     "pages": [{"url": "https://www.rda.go.kr/main/mainPage.do", "link_re": r".",
                "types": ["정식공고", "공모예고", "수요조사", "설명회", "선정결과", "협약안내"]}]},
    {"id": "ipet", "name": "농림식품기술기획평가원(IPET)", "org": "농림식품기술기획평가원", "enabled": True, "note": "메인 화면 기준(시범 연결)",
     "pages": [{"url": "https://www.ipet.re.kr/", "link_re": r".",
                "types": ["정식공고", "공모예고", "수요조사", "설명회", "선정결과", "협약안내"]}]},
    {"id": "koat", "name": "한국농업기술진흥원(KOAT)", "org": "한국농업기술진흥원", "enabled": True, "note": "메인 화면 기준(시범 연결)",
     "pages": [{"url": "https://www.koat.or.kr/", "link_re": r".",
                "types": ["정식공고", "공모예고", "수요조사", "설명회", "선정결과", "협약안내"]}]},
    {"id": "iris", "name": "범부처통합연구지원시스템(IRIS)", "enabled": False, "note": "동적 화면이라 별도 작업이 필요합니다"},
    {"id": "iitp", "name": "IITP · 과학기술정보통신부", "enabled": False, "note": "게시판 구조 확인 전"},
    {"id": "keit", "name": "한국산업기술기획평가원(KEIT)", "enabled": False, "note": "게시판 구조 확인 전"},
    {"id": "bizinfo", "name": "기업마당", "enabled": False, "note": "공식 API 인증키 신청 후 연결"},
]

# ---- 분류 ------------------------------------------------------------------
EXCLUDE = re.compile(r"채용|입찰|합격자|개인정보|청렴|행정예고|입법예고|면허|자격시험|임시보호권|계약|용역|견적|인사|감사|공무직|기간제|등록증|처분")
RND_WORDS = re.compile(r"연구개발|R&D|RND|기술개발|과제|기술사업화|실증|시행계획|공모계획|지원사업|신규지원|수요조사|설명회")
APPLY_WORDS = re.compile(r"공고|공모|모집")

def classify(title):
    t = re.sub(r"\s+", " ", title)
    if EXCLUDE.search(t):
        return None
    if re.search(r"설명회", t):
        return "설명회"
    if re.search(r"수요\s*조사", t):
        return "수요조사"
    if re.search(r"선정\s*결과|선정평가\s*결과|결과\s*(알림|공고|발표)|최종\s*선정", t):
        return "선정결과"
    if re.search(r"협약", t):
        return "협약안내"
    if re.search(r"공모\s*예고|사전\s*공고|사전\s*예고|공고\s*예정", t):
        return "공모예고"
    if APPLY_WORDS.search(t) and RND_WORDS.search(t):
        return "정식공고"
    return None

def kind_of(title):
    if re.search(r"실증|참여기업|입주기업|인증|기업\s*지원|상용화", title) and not re.search(r"연구개발|R&D|과제", title):
        return "실증·기업지원"
    return "R&D 과제"

def flags_of(title):
    f = []
    if re.search(r"연장", title): f.append("연장")
    if re.search(r"정정|변경", title): f.append("정정")
    if re.search(r"재공고|재공모", title): f.append("재공고")
    return f

# ---- 날짜 ------------------------------------------------------------------
DATE_RE = re.compile(r"(20\d{2})\s*[.\-/년]\s*(\d{1,2})\s*[.\-/월]\s*(\d{1,2})")
TIME_RE = re.compile(r"(\d{1,2})\s*[:시]\s*(\d{2})?")

def find_dates(text):
    out = []
    for m in DATE_RE.finditer(text):
        y, mo, d = map(int, m.groups())
        try:
            out.append((dt.date(y, mo, d), m.end()))
        except ValueError:
            pass
    return out

def to_hhmm(text_after):
    m = re.match(r"[^0-9]{0,12}?(\d{1,2})\s*:\s*(\d{2})", text_after)
    if m and 0 <= int(m.group(1)) <= 24:
        return f"{int(m.group(1)):02d}:{m.group(2)}"
    return ""

def extract_schedule(text, stage):
    """상세 본문에서 (시작일, 마감일 또는 행사일, 시각) 을 찾는다. 못 찾으면 None."""
    text = re.sub(r"[ \t ]+", " ", text)
    if stage == "설명회":
        keys = r"(일\s*시|개최\s*일|행사\s*일|일\s*정)"
    else:
        keys = r"(접수\s*기간|신청\s*기간|공모\s*기간|모집\s*기간|제출\s*기간|접수\s*마감|신청\s*마감|응모\s*기간|조사\s*기간)"
    for m in re.finditer(keys, text):
        span = text[m.start(): m.start() + 120]
        ds = find_dates(span)
        if not ds:
            continue
        if stage == "설명회":
            d, end = ds[0]
            return None, d, to_hhmm(span[end:])
        if len(ds) >= 2:
            (d0, _), (d1, e1) = ds[0], ds[-1]
            return d0, d1, to_hhmm(span[e1:])
        d1, e1 = ds[0]
        return None, d1, to_hhmm(span[e1:])
    return None, None, ""

NUM_RE = re.compile(r"제\s*(20\d{2})\s*[-–]\s*(\d{1,4})\s*호")
def number_of(*texts):
    for t in texts:
        m = NUM_RE.search(t or "")
        if m:
            return f"{m.group(1)}-{int(m.group(2))}"
    return None

# ---- 네트워크 --------------------------------------------------------------
_sess = requests.Session()
_sess.headers.update({"User-Agent": UA, "Accept-Language": "ko-KR,ko;q=0.9"})
_robots = {}

def allowed(url):
    p = urlparse(url)
    base = f"{p.scheme}://{p.netloc}"
    if base not in _robots:
        rp = robotparser.RobotFileParser()
        try:
            r = _sess.get(base + "/robots.txt", timeout=10)
            if r.status_code == 200:
                rp.parse(r.text.splitlines())
            else:
                rp = None
        except Exception:
            rp = None
        _robots[base] = rp
    rp = _robots[base]
    return True if rp is None else rp.can_fetch(UA, url)

def fetch(url):
    if not allowed(url):
        raise RuntimeError("robots.txt 에서 접근을 허용하지 않음")
    last = None
    for k in range(3):
        try:
            r = _sess.get(url, timeout=25)
            if r.status_code == 200:
                if not r.encoding or r.encoding.lower() == "iso-8859-1":
                    r.encoding = r.apparent_encoding
                time.sleep(SLEEP)
                return r.text
            last = f"HTTP {r.status_code}"
        except Exception as e:
            last = type(e).__name__ + ": " + str(e)[:120]
        time.sleep(3 * (k + 1))
    raise RuntimeError(last or "알 수 없는 오류")

# ---- 파싱 ------------------------------------------------------------------
def parse_list(html, base_url, link_re):
    soup = BeautifulSoup(html, "lxml")
    rows, seen = [], set()
    for a in soup.find_all("a", href=True):
        href = a["href"].strip()
        if href.startswith(("javascript:", "#", "mailto:")) or not re.search(link_re, href):
            continue
        title = re.sub(r"\s+", " ", a.get_text(" ", strip=True))
        if len(title) < 8:
            continue
        url = urljoin(base_url, href)
        if url in seen:
            continue
        seen.add(url)
        ctx = a.find_parent(["tr", "li"]) or a.parent
        ds = find_dates(ctx.get_text(" ", strip=True)) if ctx else []
        rows.append({"title": title, "link": url, "published": ds[0][0].isoformat() if ds else None})
    return rows

def make_summary(text, title, n=150):
    """상세 본문에서 공고 내용 첫 부분을 그대로 발췌한다(요약·가공 없음)."""
    lines=[l.strip() for l in text.split("\n")]
    out=[]
    for l in lines:
        if len(l)<15 or l in title or title in l: continue
        if re.search(r"첨부|다운로드|목록|이전글|다음글|담당|문의|조회|등록일|작성자|전화|Copyright", l): continue
        out.append(l)
        if sum(len(x) for x in out)>=n: break
    s=" ".join(out)
    return (s[:n].rstrip()+"…") if len(s)>n else s

def detail_text(html):
    soup = BeautifulSoup(html, "lxml")
    for s in soup(["script", "style", "nav", "header", "footer"]):
        s.decompose()
    return soup.get_text("\n", strip=True)

# ---- 저장/병합 -------------------------------------------------------------
def now_iso():
    return dt.datetime.now(KST).replace(microsecond=0).isoformat()

def item_id(link, org, title):
    return "n-" + hashlib.sha1((link or (org + title)).encode()).hexdigest()[:10]

def load():
    if DATA_FILE.exists():
        return json.loads(DATA_FILE.read_text(encoding="utf-8"))
    return {"updated_at": None, "schedule_kst": SCHEDULE_KST, "sources": [], "items": []}

def collect_source(src, db, by_id, by_key, state):
    """반환: (status, count, note)"""
    if not src.get("enabled"):
        return "disabled", 0, src.get("note", "")
    found = 0
    errors = []
    for page in src["pages"]:
        try:
            html = fetch(page["url"])
        except Exception as e:
            errors.append(f'{page["url"]}: {e}')
            continue
        rows = parse_list(html, page["url"], page["link_re"])
        for r in rows:
            stage = classify(r["title"])
            if not stage or stage not in page["types"]:
                continue
            found += 1
            num = number_of(r["title"])
            key = f"{src['id']}:{num}" if num else None
            iid = item_id(r["link"], src["org"], r["title"])
            existing = by_id.get(iid) or (by_key.get(key) if key else None)
            now = now_iso()
            if existing:
                existing["last_seen_at"] = now
                continue
            item = {
                "id": iid, "stage": stage, "title": r["title"], "org": src["org"], "tags": [],
                "start": None, "date": None, "time": "", "place": "", "note": "",
                "facts": [f"등록일 {r['published']}"] if r["published"] else [],
                "todo": ["접수 일정과 신청 방법은 공식 원문에서 확인하세요."],
                "source": src["name"], "link": r["link"], "kind": kind_of(r["title"]),
                "flags": flags_of(r["title"]), "published_at": r["published"],
                "first_seen_at": now, "last_seen_at": now, "manual": False,
            }
            if key: item["dedupe_key"] = key
            db["items"].append(item); by_id[iid] = item
            if key: by_key[key] = item
            state["new"].append(item)
    status = "ok" if found else ("fail" if errors and len(errors) == len(src["pages"]) else "empty")
    note = "; ".join(errors)[:300] if errors else (src.get("note", "") if status != "ok" else src.get("note", ""))
    return status, found, note

def fill_schedules(db, state):
    """일정이 비어 있는 새 항목의 상세 페이지를 읽어 날짜를 채운다."""
    n = 0
    for it in state["new"] + [i for i in db["items"] if not i.get("manual") and not i.get("date") and i not in state["new"]]:
        if n >= DETAIL_LIMIT: break
        if it.get("detail_checked"): continue
        if it.get("date") and it.get("summary"): continue
        if it["stage"] in ("선정결과", "협약안내"):
            it["date"] = it.get("published_at"); it["detail_checked"] = True; continue
        try:
            text = detail_text(fetch(it["link"]))
        except Exception:
            continue
        n += 1
        it["detail_checked"] = True
        if not it.get("summary"):
            sm = make_summary(text, it["title"])
            if sm: it["summary"] = sm
        start, d, tm = extract_schedule(text, it["stage"])
        num = number_of(it["title"], text[:600])
        if num and not it.get("dedupe_key"):
            it["dedupe_key"] = f"{it['org'] and ('mafra' if '농림축산' in it['org'] else it['id'])}:{num}"
        if d:
            old = it.get("date")
            it["date"] = d.isoformat(); it["time"] = tm
            if start: it["start"] = start.isoformat()
            if old and old != it["date"] and "연장" not in it["flags"] and it["date"] > old:
                it["flags"].append("연장")
            it["todo"] = ["공식 원문과 첨부 공고문으로 신청 요건을 확인하세요."]
        elif it["stage"] == "정식공고":
            it["note"] = "마감일을 원문에서 확인하지 못했습니다"

def main():
    db = load()
    by_id = {i["id"]: i for i in db["items"]}
    by_key = {i["dedupe_key"]: i for i in db["items"] if i.get("dedupe_key")}
    state = {"new": []}
    statuses = []
    for src in SOURCES:
        try:
            st, cnt, note = collect_source(src, db, by_id, by_key, state)
        except Exception as e:  # 한 출처의 오류가 전체를 멈추지 않게 한다
            st, cnt, note = "fail", 0, f"{type(e).__name__}: {e}"[:300]
        statuses.append({"id": src["id"], "name": src["name"], "status": st, "count": cnt,
                         "checked_at": now_iso(), "note": note})
        print(f"[{src['id']}] {st} · 후보 {cnt}건 · {note}", flush=True)
    fill_schedules(db, state)
    db["updated_at"] = now_iso()
    db["schedule_kst"] = SCHEDULE_KST
    db["sources"] = statuses
    db["items"].sort(key=lambda i: i.get("first_seen_at") or "", reverse=True)
    DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
    DATA_FILE.write_text(json.dumps(db, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"새 항목 {len(state['new'])}건 · 전체 {len(db['items'])}건 저장", flush=True)

if __name__ == "__main__":
    main()

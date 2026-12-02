"""YES24·알라딘 국내도서 베스트셀러(일간/주간/월간)를 받아 data/bestsellers.json 에 저장한다. (GitHub Actions에서 실행)
사용: python3 scripts/fetch_bestsellers.py [--from-dir 폴더]   # --from-dir: 저장해 둔 HTML로 시험
"""
import html, json, os, re, sys, time, urllib.request
from datetime import datetime, timezone, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "bestsellers.json")
TOP = 20
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"
SOURCES = {
    "yes24": {
        "daily": "https://www.yes24.com/product/category/daybestseller?categoryNumber=001",
        "weekly": "https://www.yes24.com/product/category/weekbestseller?categoryNumber=001",
        "monthly": "https://www.yes24.com/product/category/monthbestseller?categoryNumber=001",
    },
    "aladin": {
        "daily": "https://www.aladin.co.kr/shop/common/wbest.aspx?BestType=DailyBest&BranchType=1",
        "weekly": "https://www.aladin.co.kr/shop/common/wbest.aspx?BranchType=1",
        "monthly": "https://www.aladin.co.kr/shop/common/wbest.aspx?BestType=MonthlyBest&BranchType=1",
    },
}

def text(s):
    s = re.sub(r"<[^>]+>", "", s or "")
    return re.sub(r"\s+", " ", html.unescape(s)).strip()

def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "ko-KR,ko;q=0.9"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", "replace")

def parse_yes24(page):
    out = []
    for blk in re.split(r'<li[^>]*data-goods-no="', page)[1:]:
        no = blk.split('"', 1)[0]
        rank = re.search(r'<em class="ico rank">(\d+)</em>', blk)
        title = re.search(r'class="gd_name"[^>]*>(.*?)</a>', blk, re.S)
        if not (rank and title):
            continue
        auth = re.search(r'class="authPub info_auth"[^>]*>(.*?)</span>', blk, re.S)
        pub = re.search(r'class="authPub info_pub"[^>]*>(.*?)</span>', blk, re.S)
        img = re.search(r'data-original="([^"]+)"', blk)
        out.append({
            "rank": int(rank.group(1)), "title": text(title.group(1)),
            "author": re.sub(r"\s+(저|역|그림|글|편|편저|편역|공저|엮음|감수|원작|옮김)(?=\s|/|$)", "", text(auth.group(1)).replace("정보 더 보기/감추기", "") if auth else "").strip(" /").replace("/", ", "),
            "publisher": text(pub.group(1)) if pub else "",
            "cover": img.group(1) if img else "",
            "url": f"https://www.yes24.com/product/goods/{no}",
        })
    return out

def parse_aladin(page):
    out = []
    for blk in page.split('class="ss_book_box"')[1:]:
        rank = re.search(r'text-align: center;">(\d+)\.</div>', blk)
        title = re.search(r'href="([^"]*wproduct\.aspx\?ItemId=\d+)" class="bo3">(.*?)</a>', blk, re.S)
        if not (rank and title):
            continue
        authors = re.findall(r'AuthorSearch=[^>]*>(.*?)</a>', blk, re.S)
        pub = re.search(r'PublisherSearch=[^>]*>(.*?)</a>', blk, re.S | re.I)
        img = re.search(r'<img src="([^"]+)"[^>]*class="front_cover"', blk) or re.search(r'<img src="(https://image\.aladin\.co\.kr/product/[^"]+cover[^"]+)"', blk)
        out.append({
            "rank": int(rank.group(1)), "title": text(title.group(2)),
            "author": ", ".join(dict.fromkeys(text(a) for a in authors[:3])),
            "publisher": text(pub.group(1)) if pub else "",
            "cover": img.group(1) if img else "",
            "url": title.group(1).replace("http://", "https://"),
        })
    return out

PARSERS = {"yes24": parse_yes24, "aladin": parse_aladin}

def main():
    from_dir = sys.argv[sys.argv.index("--from-dir") + 1] if "--from-dir" in sys.argv else None
    old = json.load(open(OUT, encoding="utf-8")) if os.path.exists(OUT) else {}
    data = {"updated": old.get("updated", ""), "sources": old.get("sources", {})}
    ok = 0
    for src, periods in SOURCES.items():
        data["sources"].setdefault(src, {})
        for period, url in periods.items():
            try:
                page = open(os.path.join(from_dir, f"{src}-{period}.html"), encoding="utf-8").read() if from_dir else fetch(url)
                items = PARSERS[src](page)[:TOP]
                if len(items) < 5:
                    raise ValueError(f"목록을 읽지 못함({len(items)}권) - 사이트 구조가 바뀌었을 수 있음")
                data["sources"][src][period] = {"url": url, "items": items}
                ok += 1
                print(src, period, len(items), "권 |", items[0]["title"], flush=True)
            except Exception as e:
                print(src, period, "실패:", e, "(이전 목록 유지)", flush=True)
            if not from_dir:
                time.sleep(1.5)
    if ok == 0:
        sys.exit("모든 목록을 받지 못했어요.")
    data["updated"] = datetime.now(timezone(timedelta(hours=9))).strftime("%Y-%m-%d %H:%M")
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump(data, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

if __name__ == "__main__":
    main()

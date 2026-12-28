"""가족이 등록한 키워드와 연관된 책을 카카오 책 검색으로 찾아 data/keyword-books.json 에 저장한다. (GitHub Actions에서 실행)
- 사이트가 Firebase keywords 에 올린 키워드(누구나 읽을 수 있음)를 읽는다. 결과는 키워드 번호로 저장하고 키워드는 적지 않는다.
- 카카오의 관련도 순서를 따르되 수험서·어린이책·잡지·절판된 책·같은 책의 다른 판본은 뺀다.
- 키워드가 제목·저자·소개에 있는 책만 고르고, 그런 책이 적으면 카카오가 연관됐다고 준 나머지로 채운다.
- 새 키워드는 바로, 이미 찾은 키워드는 일주일마다 다시 찾는다. 삭제한 키워드의 결과는 지운다.
실행: KAKAO_REST_KEY=... python3 scripts/fetch_keywords.py
"""
import datetime, json, os, re, sys, time, urllib.parse, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "keyword-books.json")
KEEP, ENOUGH, PAGES, DAYS, MAX_WORDS = 20, 8, 3, 7, 30

EXAM = re.compile(r"문제집|기본서|수험|기출|자격증|공무원|계리직|독학사|독학학위|검정고시|검정시험|능력시험|모의고사|수능|내신|학습지|워크북|총정리|핵심요약|\d급|임용|실기|봉투|시대에듀|에듀윌|교육방송교재|과년도|기사\s?시리즈|건축기사|문제풀이|수행평가|학생부|핸드북")
NOT_BOOK = re.compile(r"달력|플래너|Planner|다이어리|매거진|월간|계간|\d+호|부동산|재개발|재건축|포토샵|일러스트레이터|프리미어|이펙트|엑셀|AutoCAD|도록|20\d\d\.\d\d|호$|시공|기술사|기능사|법규|적산|설비")
KIDS = re.compile(r"어린이|주니어|키즈|유아|아동|초등|세이펜|그림책|아울북|색칠|스티커|동화|위인|탐구 보고서|Why\?|실험왕|체리북스|프린세스|대작전")
ADULT = re.compile(r"19세|19금|성인용|관능|에로")
REPRINT = re.compile(r"초판본|표지\s*디자인")  # 옛 표지를 되살린 판본은 '디자인' 같은 키워드에 잘못 걸린다

def get(url, headers=None):
    for i in range(4):  # 카카오 연결이 가끔 시간 초과된다
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers or {}), timeout=10) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception as e:
            if i == 3: raise
            print("  다시 시도:", e, flush=True); time.sleep(2 * (i + 1))

def plain(t):
    """'(양장본 HardCover)', '(20판)' 같은 꼬리말을 뗀 제목. 긴 제목은 카카오가 '(양장본...' 처럼 잘라서 준다."""
    return re.sub(r"(\s*[(\[][^)\]]*(?:[)\]]|$))+$", "", t).strip() or t.strip()

def norm(t):
    """판본만 다른 같은 책을 하나로 본다: 괄호와 부제, 권 번호를 뗀다."""
    t = re.sub(r"[(\[][^)\]]*(?:[)\]]|$)", " ", t).split(":")[0]
    return squash(re.sub(r"\s+\d+$", "", t.strip()))

def squash(t):
    return re.sub(r"[^가-힣A-Za-z0-9]", "", t).lower()

def pick(docs, word, seen, authors):
    out, k = [], squash(word)
    for d in docs:
        title, author = (d.get("title") or "").strip(), ", ".join(d.get("authors") or [])
        text = f"{title} {d.get('publisher') or ''}"
        if d.get("status") != "정상판매" or not d.get("thumbnail") or (d.get("price") or 0) < 5000: continue
        if EXAM.search(text) or KIDS.search(text) or ADULT.search(text) or NOT_BOOK.search(text) or REPRINT.search(title): continue
        if any(int(y) < datetime.date.today().year - 2 for y in re.findall(r"(?:^|[(\[])(20\d\d)", title)): continue  # 해마다 새로 나오는 책의 지난 판
        key, first = norm(title), (d.get("authors") or [""])[0]
        if not key or key in seen or (first and authors.get(first, 0) >= 2): continue  # 한 사람 책으로 채워지지 않게
        seen.add(key); authors[first] = authors.get(first, 0) + 1
        m = re.search(r"fname=([^&]+)", d["thumbnail"])  # 더 큰 원본 이미지 주소
        cover = (urllib.parse.unquote(m[1]) if m else d["thumbnail"]).replace("http://", "https://")
        about = re.sub(r"\s+", " ", d.get("contents") or "").strip()
        out.append({"hit": k in squash(title + author + about), "title": plain(title), "author": author, "publisher": d.get("publisher") or "", "cover": cover if cover.startswith("https://") else "",
                    "about": about[:90] + "…" if len(about) > 90 else about})
    return out

def search(word, key):
    found, seen, authors = [], set(), {}
    for page in range(1, PAGES + 1):
        data = get("https://dapi.kakao.com/v3/search/book?" + urllib.parse.urlencode({"query": word, "size": 50, "page": page}), {"Authorization": f"KakaoAK {key}"})
        found += pick(data.get("documents", []), word, seen, authors)
        if sum(b["hit"] for b in found) >= KEEP or data.get("meta", {}).get("is_end", True): break
    hits, rest = [b for b in found if b["hit"]], [b for b in found if not b["hit"]]
    return [{k: v for k, v in b.items() if k != "hit"} for b in (hits + rest[:max(0, ENOUGH - len(hits))])[:KEEP]]

def keywords():
    cfg = open(os.path.join(ROOT, "firebase-config.js"), encoding="utf-8").read()
    base = os.environ.get("FIRESTORE_URL", "https://firestore.googleapis.com")
    data = get(f"{base}/v1/projects/{re.search(r'projectId: .([^,]+).,', cfg)[1]}/databases/(default)/documents/keywords?pageSize=300")
    words = {d["name"].rsplit("/", 1)[1]: d.get("fields", {}).get("word", {}).get("stringValue", "").strip() for d in data.get("documents", [])}
    return dict(sorted((n, w) for n, w in words.items() if re.fullmatch(r"\d{13}", n) and w)[:MAX_WORDS])

def main():
    key = os.environ.get("KAKAO_REST_KEY", "").strip()
    if not key: sys.exit("KAKAO_REST_KEY 가 없어요")
    try:
        words = keywords()
    except Exception as e:
        print("keywords 를 읽지 못함 (보안 규칙을 게시했는지 확인):", e); return
    old = json.load(open(OUT, encoding="utf-8")) if os.path.exists(OUT) else {}
    today, new, bad = datetime.date.today(), {}, 0
    for n, word in words.items():
        prev = old.get(n)
        if prev and (today - datetime.date.fromisoformat(prev["at"])).days < DAYS:
            new[n] = prev; continue
        try:
            new[n] = {"at": today.isoformat(), "items": search(word, key)}
            print(n, f"{len(new[n]['items'])}권", flush=True)
        except Exception as e:
            print(n, "요청 실패, 다음에 다시 시도:", e, flush=True); bad += 1
            if prev: new[n] = prev
    if new != old:
        json.dump(new, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"키워드 {len(words)}개, 실패 {bad}개")

if __name__ == "__main__":
    main()

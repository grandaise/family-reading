"""책 표지 이미지 주소를 찾아 data/covers.json 에 저장한다. (GitHub Actions에서 실행)
- 이슈 본문에 '### 표지' 항목으로 이미지 주소를 적으면 그 주소를 우선 사용한다.
- 없으면 카카오 책 검색(KAKAO_REST_KEY 가 있을 때) → Google Books 순서로 제목+저자로 찾는다.
- 이미 찾은 책은 다시 찾지 않는다.
실행: GITHUB_TOKEN=... KAKAO_REST_KEY=... python3 scripts/fetch_covers.py OWNER/REPO

--family: 사이트에서 등록한 책의 표지를 찾아 data/family-covers.json 에 저장한다.
- 사이트가 Firebase coverq 에 제목·저자·출판사만 올려 두면(누구나 읽을 수 있음) 읽어서 카카오에서 찾는다.
- 등록한 사람이 사이트를 열면 표지가 책 정보로 옮겨지고 coverq 에서 지워진다. 그래서 여기에는 책 제목을 남기지 않는다.
"""
import hashlib, json, os, re, sys, time, urllib.parse, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "covers.json")
repo = sys.argv[1]
token = os.environ.get("GITHUB_TOKEN", "")
kakao_key = os.environ.get("KAKAO_REST_KEY", "").strip()

def get(url, headers=None):
    req = urllib.request.Request(url, headers={"User-Agent": "family-reading-covers", **(headers or {})})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read().decode("utf-8"))

def gh(path):
    h = {"Accept": "application/vnd.github+json"}
    if token: h["Authorization"] = f"Bearer {token}"
    return get(f"https://api.github.com/repos/{repo}/{path}", h)

def field(body, name):
    m = re.search(rf"^### {name}\s*\n+([^\n#][^\n]*)", body or "", re.M)
    v = m.group(1).strip() if m else ""
    return "" if v == "_No response_" else v

def clean(title):
    return re.sub(r"\s*\([^)]*\)\s*", " ", title).strip()

def kakao(title, author, publisher=""):
    if not kakao_key:
        return None
    t = clean(title)
    pub = publisher.replace(" ", "")
    qs = ([f"{t} {publisher}"] if publisher else []) + ([f"{t} {author}"] if author and author != "작자 미상" else []) + [t]
    for q in qs:
        params = {"query": q, "size": 10}
        if q == t: params["target"] = "title"
        url = "https://dapi.kakao.com/v3/search/book?" + urllib.parse.urlencode(params)
        try:
            data = get(url, {"Authorization": f"KakaoAK {kakao_key}"})
        except Exception as e:
            print("  kakao", e, flush=True); return "ERR"
        for d in data.get("documents", []):
            if not d.get("thumbnail") or t.replace(" ", "")[:4] not in d.get("title", "").replace(" ", ""):
                continue
            if pub and pub not in (d.get("publisher") or "").replace(" ", ""):
                continue  # 출판사를 정했으면 그 출판사 판본만
            isbn = (d.get("isbn") or "").split()[-1] if d.get("isbn") else ""
            img = d["thumbnail"]
            m = re.search(r"fname=([^&]+)", img)  # 더 큰 원본 이미지 주소
            if m: img = urllib.parse.unquote(m.group(1))
            return {"cover": img.replace("http://", "https://"), "isbn": isbn, "source": "kakao",
                    "publisher": d.get("publisher", ""), "book_title": d.get("title", "")}
        time.sleep(0.3)
    return None

def google(title, author):
    qs = [f'intitle:{clean(title)} inauthor:{author.split()[-1] if author else ""}'.strip(), f"intitle:{clean(title)}"]
    for q in qs:
        url = "https://www.googleapis.com/books/v1/volumes?" + urllib.parse.urlencode({"q": q, "maxResults": 10, "printType": "books"})
        data = None
        for attempt in range(3):
            try:
                data = get(url); break
            except Exception as e:
                print("  retry", e, flush=True); time.sleep(5 * (attempt + 1))
        if data is None:
            return "ERR"
        for it in data.get("items", []):
            v = it.get("volumeInfo", {})
            img = (v.get("imageLinks") or {}).get("thumbnail") or (v.get("imageLinks") or {}).get("smallThumbnail")
            t = v.get("title", "")
            if not img or clean(title).replace(" ", "")[:4] not in t.replace(" ", ""):
                continue
            isbn = next((i["identifier"] for i in v.get("industryIdentifiers", []) if i.get("type") == "ISBN_13"), "")
            return {"cover": img.replace("http://", "https://").replace("&edge=curl", ""), "isbn": isbn, "source": "google"}
        time.sleep(1)
    return None

def family():
    out = os.path.join(ROOT, "data", "family-covers.json")
    cfg = open(os.path.join(ROOT, "firebase-config.js"), encoding="utf-8").read()
    base = os.environ.get("FIRESTORE_URL", "https://firestore.googleapis.com") + f"/v1/projects/{re.search(r'projectId: .([^,]+).,', cfg)[1]}/databases/(default)/documents/coverq?pageSize=300"
    try:
        docs = get(base).get("documents", [])
    except Exception as e:
        print("coverq 를 읽지 못함 (보안 규칙을 게시했는지 확인):", e); return
    old = json.load(open(out, encoding="utf-8")) if os.path.exists(out) else {}
    new = {}
    for d in docs:
        n = d["name"].rsplit("/", 1)[1]
        v = {k: x.get("stringValue", "").strip() for k, x in d.get("fields", {}).items()}
        title, author, publisher = v.get("title", ""), v.get("author", ""), v.get("publisher", "")
        if not re.fullmatch(r"\d{13}", n) or not title: continue
        key = hashlib.sha256("|".join((title, author, publisher)).encode()).hexdigest()[:12]  # 책 정보를 고치면 다시 찾는다
        prev = old.get(n, {})
        if prev.get("key") == key and (prev.get("cover") or prev.get("tries", 0) >= 3):
            new[n] = prev; continue
        hit = kakao(title, author, publisher)
        if hit is None and publisher: hit = kakao(title, author)  # 그 출판사 판본이 없으면 다른 판본이라도
        if hit == "ERR":
            if prev: new[n] = prev
            continue
        new[n] = {"key": key, "cover": hit["cover"]} if hit else {"key": key, "cover": "", "tries": (prev.get("tries", 0) if prev.get("key") == key else 0) + 1}
        print(n, "찾음" if hit else "없음", flush=True)
    json.dump(dict(sorted(new.items())), open(out, "w", encoding="utf-8"), indent=1)
    print(f"등록한 책 {len(docs)}권, 표지 {sum(1 for v in new.values() if v['cover'])}개")

if "--family" in sys.argv:
    if not kakao_key: sys.exit("KAKAO_REST_KEY 가 없어요")
    family(); sys.exit()

covers = json.load(open(OUT, encoding="utf-8")) if os.path.exists(OUT) else {}
issues, page = [], 1
while True:
    batch = gh(f"issues?labels=%EB%8F%84%EC%84%9C&state=open&per_page=100&page={page}")
    issues += [i for i in batch if "pull_request" not in i]
    if len(batch) < 100: break
    page += 1

found = missing = errors = 0
for i in issues:
    key, title = str(i["number"]), i["title"]
    manual = field(i["body"], "표지")
    prev = covers.get(key)
    if manual.startswith("https://"):
        covers[key] = {"title": title, "cover": manual, "isbn": "", "source": "manual"}; continue
    publisher = field(i["body"], "출판사")
    if prev and prev.get("title") == title and prev.get("want_pub", "") == publisher and (prev.get("cover") or (prev.get("tries", 0) >= 3 and not kakao_key)):
        continue
    author = field(i["body"], "저자")
    hit = kakao(title, author, publisher)
    if hit is None and not publisher:
        hit = google(title, author)
    if hit == "ERR":
        print(key, title, "-> 요청 실패, 다음에 다시 시도", flush=True); errors += 1
        if errors >= 5: break
        continue
    if hit:
        covers[key] = {"title": title, **hit}; found += 1
    elif publisher and prev and prev.get("cover"):
        print(key, title, f"-> {publisher} 판본 표지를 못 찾아 기존 표지 유지", flush=True)
        covers[key] = {**prev, "tries": prev.get("tries", 0) + 1}; missing += 1
    else:
        covers[key] = {"title": title, "cover": "", "tries": (prev or {}).get("tries", 0) + 1}; missing += 1
    if publisher: covers[key]["want_pub"] = publisher
    print(key, title, "->", (hit or {}).get("cover", "없음"), flush=True)
    time.sleep(1)

live = {str(i["number"]) for i in issues}
covers = {k: v for k, v in sorted(covers.items(), key=lambda kv: int(kv[0])) if k in live}
json.dump(covers, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(f"새로 찾음 {found}, 못 찾음 {missing}, 전체 표지 {sum(1 for v in covers.values() if v.get('cover'))}/{len(covers)}")

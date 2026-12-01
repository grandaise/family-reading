"""data/books.json 에 3년 읽기 일정을 붙인다. (2단계)
- 우선순위가 높은 책부터 약 140주 분량을 '핵심'으로 고르고, 나머지는 '선택' 도서로 둔다.
- 시험 기간에는 얇은 책, 방학에는 두꺼운 책을 배치한다.
실행: python3 scripts/schedule.py
"""
import json, os, datetime as dt
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "data", "books.json")
books = json.load(open(P, encoding="utf-8"))

START, END = dt.date(2026, 12, 5), dt.date(2029, 10, 28)
BUDGET = 136  # 주. 2026-12-05 시작, 고3 2학기는 수능 준비로 비워 둔다.

# 분류별로 꼭 넣을 대표 도서 (나머지는 점수로 채운다)
MUST = {
    "데미안", "1984", "이방인", "위대한 개츠비", "소년이 온다", "정의란 무엇인가",
    "사피엔스", "팩트풀니스", "죽음의 수용소에서", "침묵의 봄", "백범일지", "코스모스",
    "서양미술사", "다른 방식으로 보기", "달과 6펜스", "미학 오디세이 1", "나의 문화유산답사기 1",
    "광장", "삼대", "구운몽", "난장이가 쏘아올린 작은 공", "태평천하",
}
# 같은 성격의 책이 많은 쪽은 조금 뒤로 미룬다
LATER = {"박씨전", "사씨남정기", "정지용 시집", "아티스트 웨이", "미술관에 간 화학자", "컬러의 말",
         "공간이 만든 공간", "소설가 구보씨의 일일", "예술이란 무엇인가", "현대미술 강의", "천변풍경",
         "디자인과 인간 심리", "난처한 미술 이야기 1", "한중록"}

def score(b):
    c = b["categories"]
    s = 3 * ("미술" in c) + 2 * ("교과서" in c) + 1 * ("대학" in c) + (len(c) > 1)
    s -= (b["weeks"] - 2)
    if b["title"] in MUST: s += 100
    if b["title"] in LATER: s -= 3
    return s

order = sorted(books, key=lambda b: (-score(b), b["level"], b["pages"]))
core, used = [], 0
for b in order:
    if used + b["weeks"] <= BUDGET:
        core.append(b); used += b["weeks"]
core_ids = {b["id"] for b in core}

def kind(d):
    md = (d.month, d.day)
    if d.month in (1, 2) or (7, 20) <= md <= (8, 20): return "방학"
    for a, z in [((4, 15), (5, 5)), ((6, 25), (7, 10)), ((9, 25), (10, 10)), ((11, 25), (12, 15))]:
        if a <= md <= z: return "시험"
    return "학기"

def grade(d):
    if d < dt.date(2027, 3, 1): return "입학 전"
    if d < dt.date(2028, 3, 1): return "고1"
    if d < dt.date(2029, 3, 1): return "고2"
    return "고3"

queue = sorted(core, key=lambda b: (b["level"], b["pages"]))
d, last_cat = START, None
for b in books:
    b.update(core=False, start=None, end=None, period="선택")
while queue:
    k = kind(d)
    win = queue[:8]
    if k == "시험":
        pick = min(win, key=lambda b: (b["pages"], b["level"]))
    elif k == "방학":
        pick = max(win, key=lambda b: (b["weeks"], b["pages"]))
    else:
        cands = [b for b in win if b["weeks"] == 2 and b["categories"][0] != last_cat] or win
        pick = cands[0]
    queue.remove(pick)
    end = d + dt.timedelta(weeks=pick["weeks"]) - dt.timedelta(days=1)
    pick.update(core=True, start=d.isoformat(), end=end.isoformat(), period=f"{grade(d)} {d.year}년 {d.month}월")
    last_cat = pick["categories"][0]
    d = end + dt.timedelta(days=1)

json.dump(books, open(P, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("핵심", len(core), "권,", used, "주, 마지막 종료", d - dt.timedelta(days=1), "/ 선택", len(books) - len(core), "권")

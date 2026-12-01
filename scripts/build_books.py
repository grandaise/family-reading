"""books_src.py 를 읽어 data/books.json 과 BOOKS.md 를 만든다.
실행: python3 scripts/build_books.py
"""
import json, os, sys
sys.path.insert(0, os.path.dirname(__file__))
from books_src import BOOKS

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LEVEL = {1: "쉬움", 2: "보통", 3: "도전"}

def size(p):
    return "얇음" if p <= 200 else ("보통" if p <= 400 else "두꺼움")

def weeks(p, lv):
    # 2주 1권 기준. 두껍거나 어려우면 3~4주를 잡는다.
    w = 2
    if p > 400 or lv == 3: w = 3
    if p > 600: w = 4
    return w

books = []
for i, (t, a, cats, field, pages, lv) in enumerate(BOOKS, 1):
    books.append({
        "id": f"b{i:03d}", "title": t, "author": a, "categories": cats,
        "field": field, "pages": pages, "size": size(pages),
        "level": lv, "levelName": LEVEL[lv], "weeks": weeks(pages, lv),
    })

with open(os.path.join(ROOT, "data", "books.json"), "w", encoding="utf-8") as f:
    json.dump(books, f, ensure_ascii=False, indent=1)

out = ["# 고교 필독 도서 목록", "",
       f"총 {len(books)}권. 쪽수는 판본마다 달라 **대략적인 값**이에요.", "",
       "- 분량: 얇음(200쪽 이하) · 보통(200~400쪽) · 두꺼움(400쪽 초과)",
       "- 난이도: 쉬움(고1 초반) · 보통 · 도전(고2 이후 권장)",
       "- 기간: 2주 1권 기준, 두껍거나 어려운 책은 3~4주", ""]
for cat, title in [("교과서", "교과서 수록 작품"), ("대학", "대학 권장도서"), ("미술", "미술 계열 추천")]:
    sel = sorted([b for b in books if cat in b["categories"]], key=lambda b: (b["level"], b["pages"]))
    out += [f"## {title} ({len(sel)}권)", "", "| 제목 | 저자 | 분야 | 쪽수(약) | 분량 | 난이도 | 기간 |", "|---|---|---|---|---|---|---|"]
    out += [f"| {b['title']} | {b['author']} | {b['field']} | {b['pages']} | {b['size']} | {b['levelName']} | {b['weeks']}주 |" for b in sel]
    out.append("")
out.append("> 여러 분류에 해당하는 책은 각 분류에 모두 표시했어요.")
with open(os.path.join(ROOT, "BOOKS.md"), "w", encoding="utf-8") as f:
    f.write("\n".join(out) + "\n")
tw = sum(b["weeks"] for b in books)
print(len(books), "books, total weeks", tw)

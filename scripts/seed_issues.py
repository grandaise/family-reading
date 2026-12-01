"""data/books.json 의 책을 GitHub 이슈(책 한 권 = 이슈 하나)로 한 번만 올린다.
이후에는 GitHub 이슈가 도서 목록의 원본이다.
실행: python3 scripts/seed_issues.py OWNER/REPO [--dry]
"""
import json, os, subprocess, sys, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
books = json.load(open(os.path.join(ROOT, "data", "books.json"), encoding="utf-8"))
repo, dry = sys.argv[1], "--dry" in sys.argv
LEVEL = {1: "쉬움", 2: "보통", 3: "도전"}

def body(b):
    cats = "\n".join(f"- [{'X' if c in b['categories'] else ' '}] {c}" for c in ["교과서", "대학", "미술"])
    plan = f"{b['start']} ~ {b['end']}" if b["core"] else "선택"
    return (f"### 저자\n\n{b['author']}\n\n### 분류\n\n{cats}\n\n### 분야\n\n{b['field']}\n\n"
            f"### 쪽수\n\n{b['pages']}\n\n### 난이도\n\n{LEVEL[b['level']]}\n\n"
            f"### 읽을 기간\n\n{plan}\n\n### 메모\n\n_No response_\n")

books.sort(key=lambda b: (not b["core"], b["start"] or "", b["level"], b["pages"]))
for i, b in enumerate(books):
    if dry:
        print(b["title"]); print(body(b)); break
    r = subprocess.run(["gh", "api", f"repos/{repo}/issues", "-f", f"title={b['title']}", "-f", f"body={body(b)}",
                        "-f", "labels[]=도서", "--jq", ".number"], capture_output=True, text=True)
    print(i + 1, r.stdout.strip() or r.stderr.strip(), b["title"], flush=True)
    if r.returncode: sys.exit(1)
    time.sleep(2.5)

"""data/books.json 의 일정을 GitHub 이슈의 '읽을 기간'에 반영한다 (제목으로 매칭).
실행: python3 scripts/update_plan.py OWNER/REPO [--dry]
"""
import json, os, re, subprocess, sys, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
repo, dry = sys.argv[1], "--dry" in sys.argv
books = {b["title"]: b for b in json.load(open(os.path.join(ROOT, "data", "books.json"), encoding="utf-8"))}

def gh(*a):
    return subprocess.run(["gh", "api", *a], capture_output=True, text=True, check=True).stdout

issues = []
for page in (1, 2, 3):
    batch = json.loads(gh(f"repos/{repo}/issues?labels=%EB%8F%84%EC%84%9C&state=open&per_page=100&page={page}"))
    issues += batch
    if len(batch) < 100: break
changed = 0
for i in issues:
    b = books.get(i["title"])
    if not b: continue
    plan = f"{b['start']} ~ {b['end']}" if b["core"] else "선택"
    body = i["body"] or ""
    new = re.sub(r"(### 읽을 기간\s*\n\s*\n)[^\n]*", lambda m: m.group(1) + plan, body, count=1)
    if new == body: continue
    changed += 1
    print(i["number"], i["title"], "->", plan, flush=True)
    if not dry:
        gh("-X", "PATCH", f"repos/{repo}/issues/{i['number']}", "-f", f"body={new}", "--jq", ".number")
        time.sleep(1)
print("changed", changed, "of", len(issues))

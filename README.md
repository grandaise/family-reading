# 우리 가족 독서실

2027년 고등학교에 입학하는 딸아이의 3년 독서를 가족이 함께 관리하는 사이트예요.

- **사이트:** https://grandaise.github.io/family-reading/ (GitHub Pages를 켠 뒤 열려요)
- **책 목록:** [이슈 목록](../../issues?q=is%3Aopen+label%3A도서) — 책 한 권이 이슈 하나예요.
- **로그인:** 구글 계정. 처음 로그인한 사람은 등록을 요청하고 관리자가 사이트의 "가족" 화면에서 승인해요.
- **독후 정리·가족 대화, 읽음 표시, 보유:** 사이트에서 쓰면 Firebase(Firestore)에 저장되고 등록된 가족만 봐요. 이슈 라벨은 처음 값으로만 써요.
- **읽는 순서:** 사이트 "3년 일정 → 순서 바꾸기"에서 옮기고 "저장"
- **책 추가:** [새 책 추가](../../issues/new?template=add-book.yml) · **수정:** 이슈 본문 Edit · **삭제:** Close issue

## 파일
- `index.html`, `app.js`, `style.css`: 사이트 (GitHub 이슈를 읽어서 보여줘요)
- `family.js`: 구글 로그인과 가족 기록 · `firebase-config.js`: Firebase 연결 주소 · `firestore.rules`: 보안 규칙 (Firebase 콘솔에 붙여 넣어야 적용돼요)
- `BOOKS.md`, `data/books.json`: 처음 고른 도서 107권과 3년 일정 (기록용)
- `scripts/`: 처음 목록과 일정을 만들고 이슈로 올린 스크립트, 표지 찾기(`fetch_covers.py`)
- `data/covers.json`: 책 표지 주소. GitHub Actions "책 표지 가져오기"가 매일 채워요

## 진행 계획
1. ✅ 필독 도서 목록 107권
2. ✅ 3년 읽기 일정 (핵심 61권 + 선택 46권, 2026-12-05 시작)
3. ✅ 사이트
4. 매주 권장도서 업데이트

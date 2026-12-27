# 우리 가족 독서실

2027년 고등학교에 입학하는 딸아이와 가족이 함께 책을 읽고 이야기하는 사이트예요.

- **사이트:** https://grandaise.github.io/family-reading/ (GitHub Pages를 켠 뒤 열려요)
- **책 목록:** 처음 고른 책은 [이슈](../../issues?q=is%3Aopen+label%3A도서)(저장소 주인이 올린 것만), 가족이 등록한 책은 Firebase에 있어요.
- **로그인:** 구글 계정. 처음 로그인한 사람은 등록을 요청하고 관리자가 사이트의 "가족" 화면에서 승인해요. 등록된 가족과 요청 목록은 관리자만 봐요.
- **독후 정리·가족 대화, 보유:** 사이트에서 쓰면 Firebase(Firestore)에 저장되고 등록된 가족만 봐요.
- **책 등록:** 등록된 가족 누구나 사이트의 "+ 새 책" · **수정:** 등록한 사람 · **삭제:** 등록한 사람과 관리자 (전체 목록 맨 아래에서 되돌리기)
- **내 독서 (첫 화면):** 사람마다 읽고 싶어요 · 읽는 중 · 완독 목록. 읽는 중인 책에는 스스로 목표일을 정해요. 본인만 바꾸고, 본인이 공개를 켜면 다른 가족이 봐요 (관리자는 항상 볼 수 있어요).

## 파일
- `index.html`, `app.js`, `style.css`: 사이트 (GitHub 이슈를 읽어서 보여줘요)
- `family.js`: 구글 로그인과 가족 기록 · `firebase-config.js`: Firebase 연결 주소 · `firestore.rules`: 보안 규칙 (Firebase 콘솔에 붙여 넣어야 적용돼요)
- `calendar.js`: 읽는 중인 책의 목표일을 본인 구글 캘린더와 맞춰요
- `BOOKS.md`, `data/books.json`: 처음 고른 도서 107권과 3년 일정 (기록용, 일정은 더 이상 쓰지 않아요)
- `scripts/`: 처음 목록과 일정을 만들고 이슈로 올린 스크립트, 표지 찾기(`fetch_covers.py`)
- `data/covers.json`: 책 표지 주소. GitHub Actions "책 표지 가져오기"가 매일 채워요
- `data/family-covers.json`: 사이트에서 등록한 책의 표지. 같은 작업이 매시간 찾아요
- `data/keyword-books.json`: 가족이 "이런 책은 어때요?"에 넣은 키워드와 연관된 책. GitHub Actions "키워드 추천 책 찾기"(`scripts/fetch_keywords.py`)가 카카오 책 검색으로 찾아요

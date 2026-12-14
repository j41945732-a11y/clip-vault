# 📌 CLIP VAULT — 나만의 클립·링크 저장함

카톡 '나에게 보내기' 대신, 링크·자주 쓰는 문구·계좌/주소·코드 조각을 저장하고 **한 번 탭해서 1초 만에 복사**하는 포켓 저장함.
서버 없이 브라우저 `localStorage`에만 저장되는 단일 HTML 앱입니다.

- 라이브: https://j41945732-a11y.github.io/clip-vault/
- 모바일(390×844) 우선, 데스크톱 반응형(2~3열 그리드)

## 기능

**1. 1초 빠른 추가**
- 입력창 하나에 붙여넣고 `Enter` → 링크(`http`/`https`)·코드/명령어·일반 메모를 자동 판별해 바로 저장
- 여러 줄을 붙여넣으면 줄바꿈을 잃지 않도록 편집 창으로 자동 전환
- 유형 수동 변경(링크/메모/코드), 제목(비우면 자동 생성), 태그(`#참고` `#자주복사` `#코드` `#쇼핑` … 커스텀), 상단 고정

**2. 1초 원터치 복사 & 열기**
- 카드 탭(또는 복사 버튼) → 클립보드 복사 + `복사했어요!` 토스트, 복사 횟수 누적
- 링크 카드는 도메인 표시 + `열기` 버튼(새 탭, `rel="noopener noreferrer"`)
- 민감한 메모는 눈 아이콘으로 블러 토글

**3. 검색 & 필터**
- 제목·본문·태그 통합 실시간 검색(공백으로 여러 단어 AND 검색)
- 유형 필터(전체/고정/링크/메모/코드) + 태그 칩 필터(개수 표시)
- 정렬: 최신순 / 자주 복사한 순 / 가나다순 (고정 클립은 항상 상단)

**4. 편집·삭제·되돌리기 & 백업**
- 수정/삭제, 삭제 직후 `되돌리기` 토스트(6초)
- `localStorage` 자동 저장, JSON 내보내기/가져오기(중복 id는 건너뛰고 병합)
- 라이트/다크 테마 전환(시스템 설정 자동, 선택은 저장)

## 배포 (GitHub Pages)

- 라이브: https://j41945732-a11y.github.io/clip-vault/ — Pages 소스는 **`gh-pages` 브랜치 / (root)**
- `main`에 올린 내용을 사이트에 반영하려면:

```bash
git push origin main:gh-pages --force
```

- `index.html` 하나만 수정하면 되므로 의존성 설치·빌드 과정이 없습니다.

## 구조

```
index.html      앱 전체 (HTML + CSS + JS, 의존성 0)
qa/check.py     Playwright 검증 스크립트 (모바일 390×844 + 데스크톱 1440×900)
qa/serve.py     로컬 정적 서버
shots/          검증 스크린샷
```

## 로컬 실행 / 검증

```bash
python3 qa/serve.py 8787 &
LD_LIBRARY_PATH=/workspace/qa-one-line-budget/debs/root/usr/lib/x86_64-linux-gnu \
  python3 qa/check.py http://127.0.0.1:8787/
```

## 데이터

```json
{ "v": 1, "items": [ { "id": "…", "type": "link|memo|code", "title": "", "content": "",
  "tags": [], "pinned": false, "secret": false, "copies": 0,
  "createdAt": "ISO", "updatedAt": "ISO" } ], "theme": "light|dark", "sort": "recent" }
```

저장 키: `clipvault.v1` — 브라우저에만 저장되며 서버로 전송되지 않습니다.

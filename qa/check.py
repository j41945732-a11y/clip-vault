"""CLIP VAULT — QA (mobile 390x844 + desktop) against a live URL."""
import json, os, sys
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8787/"
SHOTS = "/workspace/clip-vault/shots"
os.makedirs(SHOTS, exist_ok=True)

results = []
def check(name, ok, extra=""):
    results.append((name, bool(ok), extra))
    print(("PASS " if ok else "FAIL ") + name + (f"  [{extra}]" if extra else ""))

console_errors, page_errors = [], []

def paste_multiline(page, text):
    page.focus("#quickInput")
    try:
        page.evaluate("t => navigator.clipboard.writeText(t)", text)
        page.keyboard.press("Control+V")
        page.wait_for_timeout(300)
    except Exception:
        page.wait_for_timeout(100)
    if page.locator("#sheetWrap").is_hidden():
        page.evaluate("""t => {
            const el = document.getElementById('quickInput');
            const dt = new DataTransfer(); dt.setData('text/plain', t);
            el.dispatchEvent(new ClipboardEvent('paste', {clipboardData: dt, bubbles: true, cancelable: true}));
        }""", text)
        page.wait_for_timeout(200)

with sync_playwright() as p:
    browser = p.chromium.launch(args=["--no-sandbox","--disable-dev-shm-usage","--disable-gpu","--single-process","--no-zygote"])
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                              is_mobile=True, has_touch=True, locale="ko-KR",
                              permissions=["clipboard-read", "clipboard-write"])
    page = ctx.new_page()
    page.on("console", lambda m: console_errors.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: page_errors.append(str(e)))

    page.goto(URL, wait_until="networkidle")
    check("앱 로드 (title)", "CLIP VAULT" in page.title(), page.title())
    check("빈 상태 표시", page.locator("#empty").is_visible())
    page.screenshot(path=f"{SHOTS}/mobile-empty.png")

    # ---------- 1. quick add link (paste + Enter) ----------
    page.fill("#quickInput", "https://github.com/j41945732-a11y/clip-vault")
    page.press("#quickInput", "Enter")
    page.wait_for_timeout(300)
    items = page.evaluate("window.__clipVault.items()")
    check("빠른 추가: 링크 자동 판별", len(items) == 1 and items[0]["type"] == "link", json.dumps(items, ensure_ascii=False))
    check("빠른 추가 토스트", "저장했어요" in page.inner_text("#toastMsg"), page.inner_text("#toastMsg"))
    check("링크 카드 도메인 표시", page.locator(".card .domain").first.inner_text().strip() == "github.com",
          page.locator(".card .domain").first.inner_text())
    check("링크 카드 열기 버튼", page.locator('.card [data-act="open"]').count() == 1)
    check("링크 카드 제목 자동 생성", page.locator(".card .card-title").first.inner_text() == "clip vault",
          page.locator(".card .card-title").first.inner_text())

    # ---------- 2. multiline paste → sheet keeps line breaks ----------
    CODE = "npm install\nnpm run build && git push origin main\ndocker compose up -d"
    paste_multiline(page, CODE)
    check("여러 줄 붙여넣기 → 편집 시트 열림", page.locator("#sheetWrap").is_visible())
    val = page.input_value("#fContent")
    check("줄바꿈 보존", val == CODE, repr(val))
    check("코드 자동 판별", "코드" in page.inner_text("#detectText"), page.inner_text("#detectText"))
    page.fill("#fTitle", "배포 명령어")
    page.click("#fSave")
    page.wait_for_timeout(350)
    items = page.evaluate("window.__clipVault.items()")
    code = next((i for i in items if i["type"] == "code"), None)
    check("코드 저장(여러 줄 유지)", code is not None and "\n" in code["content"], json.dumps(code and code["content"], ensure_ascii=False))

    # ---------- 3. sheet add memo (tags, pin, secret) ----------
    page.click("#fab")
    page.wait_for_selector("#sheetWrap:not([hidden])")
    page.fill("#fContent", "무신사 반품 주소: 서울특별시 강남구 테헤란로 123 4층\n방문 수거 신청 후 3일 내 발송")
    page.wait_for_timeout(200)
    check("자동 판별 뱃지(메모)", "메모" in page.inner_text("#detectText"), page.inner_text("#detectText"))
    # manual type override
    page.click('#typeSeg [data-type="memo"]')
    check("유형 수동 선택 표시", "직접 선택" in page.inner_text("#detectText"), page.inner_text("#detectText"))
    page.fill("#fTitle", "무신사 반품 주소")
    page.fill("#fTags", "#쇼핑 #임시")
    page.click('[data-suggest="자주복사"]')
    page.check("#fPin")
    page.check("#fSecret")
    page.screenshot(path=f"{SHOTS}/mobile-add.png")
    page.click("#fSave")
    page.wait_for_timeout(350)
    items = page.evaluate("window.__clipVault.items()")
    memo = next((i for i in items if i["type"] == "memo"), None)
    check("시트 추가: 메모 저장", memo is not None, json.dumps(items, ensure_ascii=False))
    check("태그 3개 저장", memo and sorted(memo["tags"]) == sorted(["쇼핑", "임시", "자주복사"]), str(memo and memo["tags"]))
    check("핀 고정 저장", memo and memo["pinned"] is True)
    check("민감(블러) 저장", memo and memo["secret"] is True)
    check("고정 카드 최상단", page.locator(".card").first.get_attribute("data-id") == (memo or {}).get("id"))
    check("총 3개", page.evaluate("window.__clipVault.count()") == 3)

    # ---------- 4. tags / filters ----------
    page.click('[data-tag="쇼핑"]')
    page.wait_for_timeout(150)
    check("태그 필터(쇼핑) 1개", page.evaluate("window.__clipVault.visible()") == 1)
    page.click('[data-tag="쇼핑"]')
    page.click('[data-ftype="link"]')
    page.wait_for_timeout(150)
    check("유형 필터(링크) 1개", page.evaluate("window.__clipVault.visible()") == 1)
    page.click('[data-ftype="pinned"]')
    page.wait_for_timeout(150)
    check("유형 필터(고정) 1개", page.evaluate("window.__clipVault.visible()") == 1)
    page.click('[data-ftype="code"]')
    page.wait_for_timeout(150)
    check("유형 필터(코드) 1개", page.evaluate("window.__clipVault.visible()") == 1)
    page.click('[data-ftype="all"]')
    page.wait_for_timeout(150)

    # ---------- 5. search ----------
    page.fill("#searchInput", "반품")
    page.wait_for_timeout(200)
    check("검색 '반품' → 1개", page.evaluate("window.__clipVault.visible()") == 1)
    page.fill("#searchInput", "쇼핑")
    page.wait_for_timeout(200)
    check("태그로도 검색됨", page.evaluate("window.__clipVault.visible()") == 1)
    page.fill("#searchInput", "docker")
    page.wait_for_timeout(200)
    check("본문(코드) 검색됨 · docker", page.evaluate("window.__clipVault.visible()") == 1)
    page.screenshot(path=f"{SHOTS}/mobile-search.png")
    page.fill("#searchInput", "없는검색어zzz")
    page.wait_for_timeout(200)
    check("결과 없음 상태", page.locator("#empty").is_visible() and "없어요" in page.inner_text("#emptyTitle"))
    page.click("#searchClear")
    page.wait_for_timeout(200)
    check("검색 지우면 전체 복귀", page.evaluate("window.__clipVault.visible()") == 3)

    # ---------- 6. sort ----------
    page.select_option("#sortSelect", "alpha")
    page.wait_for_timeout(150)
    titles = page.locator(".card-title").all_inner_texts()
    check("가나다순(고정 우선 유지)", titles[0] == "무신사 반품 주소", str(titles))
    page.select_option("#sortSelect", "recent")
    page.wait_for_timeout(150)

    # ---------- 7. copy on tap ----------
    code_card = page.locator(f'.card[data-id="{code["id"]}"]')
    code_card.locator(".card-title").click()
    page.wait_for_timeout(400)
    clip = page.evaluate("navigator.clipboard.readText()")
    check("카드 탭 → 클립보드 복사(줄바꿈 포함)", clip == CODE, repr(clip))
    check("복사 토스트", page.inner_text("#toastMsg") == "복사했어요!", page.inner_text("#toastMsg"))
    items = page.evaluate("window.__clipVault.items()")
    check("복사 카운트 1 증가", next(i for i in items if i["id"] == code["id"])["copies"] == 1)
    check("카드에 복사 횟수 표시", page.locator(f'.card[data-id="{code["id"]}"] .copies').inner_text().strip() == "1회",
          page.locator(f'.card[data-id="{code["id"]}"] .copies').inner_text())
    page.locator(f'.card[data-id="{code["id"]}"] [data-act="copy"]').click()
    page.wait_for_timeout(250)
    items = page.evaluate("window.__clipVault.items()")
    check("복사 버튼 → 카운트 2", next(i for i in items if i["id"] == code["id"])["copies"] == 2)
    check("복사한 클립보드 유지", page.evaluate("navigator.clipboard.readText()") == CODE)

    # link copy strips nothing / opens in new tab
    link_id = next(i for i in page.evaluate("window.__clipVault.items()") if i["type"] == "link")["id"]
    open_btn = page.locator(f'.card[data-id="{link_id}"] [data-act="open"]')
    check("열기 버튼 href", open_btn.get_attribute("href") == "https://github.com/j41945732-a11y/clip-vault",
          str(open_btn.get_attribute("href")))
    check("열기 버튼 새 탭·보안 속성", open_btn.get_attribute("target") == "_blank" and "noopener" in open_btn.get_attribute("rel"))
    try:
        with ctx.expect_page(timeout=8000) as popup:
            open_btn.click()
        check("열기 버튼 클릭 → 실제 새 탭 열림", True)
        popup.value.close()
    except Exception as e:
        check("열기 버튼 클릭 → 실제 새 탭 열림", False, str(e)[:120])

    # ---------- 8. secret blur ----------
    memo_card = page.locator(f'.card[data-id="{memo["id"]}"]')
    check("민감 메모 기본 블러", "blurred" in (memo_card.locator("[data-body]").get_attribute("class") or ""))
    page.screenshot(path=f"{SHOTS}/mobile-home.png")
    memo_card.locator('[data-act="reveal"]').click()
    page.wait_for_timeout(200)
    check("눈 아이콘 → 블러 해제", "blurred" not in (memo_card.locator("[data-body]").get_attribute("class") or ""))
    memo_card.locator('[data-act="reveal"]').click()
    page.wait_for_timeout(200)
    check("다시 블러 처리", "blurred" in (memo_card.locator("[data-body]").get_attribute("class") or ""))

    # ---------- 9. pin toggle ----------
    page.locator(f'.card[data-id="{link_id}"] [data-act="pin"]').click()
    page.wait_for_timeout(250)
    items = page.evaluate("window.__clipVault.items()")
    check("핀 토글 켜짐", next(i for i in items if i["id"] == link_id)["pinned"] is True)
    check("핀 토스트", "고정" in page.inner_text("#toastMsg"), page.inner_text("#toastMsg"))
    check("고정 카드 2개", len(page.locator(".card.is-pinned").evaluate_all("e => e")) == 2)

    # ---------- 10. edit ----------
    page.locator(f'.card[data-id="{link_id}"] [data-act="edit"]').click()
    page.wait_for_selector("#sheetWrap:not([hidden])")
    check("수정 시트에 기존 값", page.input_value("#fContent").startswith("https://github.com"))
    check("수정 시트 유형 유지", "링크" in page.inner_text("#detectText"), page.inner_text("#detectText"))
    page.fill("#fTitle", "클립볼트 저장소")
    page.click("#fSave")
    page.wait_for_timeout(300)
    check("수정 반영", page.locator(f'.card[data-id="{link_id}"] .card-title').inner_text() == "클립볼트 저장소",
          page.locator(f'.card[data-id="{link_id}"] .card-title').inner_text())
    check("수정 후 개수 유지(3)", page.evaluate("window.__clipVault.count()") == 3)

    # ---------- 11. persistence ----------
    stored = page.evaluate("localStorage.getItem(window.__clipVault.storageKey)")
    check("localStorage 자동 저장", stored is not None and '"items"' in stored)
    page.reload(wait_until="networkidle")
    page.wait_for_timeout(300)
    items = page.evaluate("window.__clipVault.items()")
    check("새로고침 후 3개 유지", len(items) == 3, str(len(items)))
    check("새로고침 후 제목 유지", any(i["title"] == "클립볼트 저장소" for i in items))
    check("새로고침 후 복사 카운트 유지", next(i for i in items if i["type"] == "code")["copies"] == 2)
    check("새로고침 후 태그 유지", any(sorted(i["tags"]) == sorted(["쇼핑", "임시", "자주복사"]) for i in items))

    # ---------- 12. theme ----------
    before = page.get_attribute("html", "data-theme")
    page.click("#themeBtn")
    page.wait_for_timeout(250)
    after = page.get_attribute("html", "data-theme")
    check("테마 전환", before != after, f"{before} -> {after}")
    page.screenshot(path=f"{SHOTS}/mobile-dark.png")
    page.reload(wait_until="networkidle")
    page.wait_for_timeout(250)
    check("테마 새로고침 유지", page.get_attribute("html", "data-theme") == after)
    page.click("#themeBtn")
    page.wait_for_timeout(200)

    # ---------- 13. export ----------
    page.click("#menuBtn")
    check("백업 메뉴 열림", page.locator(".menu").is_visible())
    with page.expect_download() as dl_info:
        page.click("#exportBtn")
    dl = dl_info.value
    path = f"/workspace/clip-vault/shots/export-check.json"
    dl.save_as(path)
    data = json.load(open(path, encoding="utf-8"))
    check("JSON 내보내기 파일", data.get("app") == "clip-vault" and len(data.get("items", [])) == 3,
          dl.suggested_filename)
    check("내보내기 파일명 규칙", dl.suggested_filename.startswith("clip-vault-") and dl.suggested_filename.endswith(".json"),
          dl.suggested_filename)
    check("내보내기 후 메뉴 닫힘", page.locator(".menu").is_hidden())

    # ---------- 14. import (merge + dedupe) ----------
    page.evaluate("localStorage.clear()")
    page.reload(wait_until="networkidle")
    check("초기화 후 0개", page.evaluate("window.__clipVault.count()") == 0)
    page.click("#menuBtn")
    page.set_input_files("#importFile", path)
    page.wait_for_timeout(700)
    check("JSON 가져오기 3개", page.evaluate("window.__clipVault.count()") == 3, page.inner_text("#toastMsg"))
    check("가져오기 토스트", "3개를 가져왔어요" in page.inner_text("#toastMsg"), page.inner_text("#toastMsg"))
    check("가져온 링크 줄바꿈 유지", any("\n" in i["content"] for i in page.evaluate("window.__clipVault.items()")))
    page.keyboard.press("Escape")
    page.wait_for_timeout(150)
    page.click("#menuBtn")
    page.set_input_files("#importFile", path)
    page.wait_for_timeout(600)
    check("중복 가져오기 방지", page.evaluate("window.__clipVault.count()") == 3)
    page.keyboard.press("Escape")
    page.wait_for_timeout(150)

    # ---------- 15. delete + undo ----------
    target = page.evaluate("window.__clipVault.items()")[-1]["id"]
    page.locator(f'.card[data-id="{target}"] [data-act="delete"]').click()
    page.wait_for_timeout(300)
    check("삭제 → 2개", page.evaluate("window.__clipVault.count()") == 2)
    check("되돌리기 토스트", page.locator("#toastAction").is_visible() and page.inner_text("#toastAction") == "되돌리기")
    page.screenshot(path=f"{SHOTS}/mobile-undo.png")
    page.click("#toastAction")
    page.wait_for_timeout(350)
    check("되돌리기 → 3개 복구", page.evaluate("window.__clipVault.count()") == 3)
    check("복구 토스트", "되돌렸어요" in page.inner_text("#toastMsg"))

    # ---------- 16. layout sanity (390px) ----------
    metrics = page.evaluate("""() => ({
        scrollW: document.documentElement.scrollWidth,
        innerW: window.innerWidth,
        fab: !!document.querySelector('#fab')?.getBoundingClientRect().width,
        cardW: Math.round(document.querySelector('.card').getBoundingClientRect().width),
        tapMin: Math.min(...[...document.querySelectorAll('.tool')].map(e => e.getBoundingClientRect().height))
    })""")
    check("가로 스크롤 없음", metrics["scrollW"] <= metrics["innerW"] + 1, str(metrics))
    check("카드 폭 390에 맞음", 330 < metrics["cardW"] <= 390, str(metrics["cardW"]))
    check("FAB 표시", metrics["fab"])

    console_errors = [e for e in console_errors if "favicon" not in e.lower()]
    check("콘솔 에러 0건", len(console_errors) == 0 and len(page_errors) == 0,
          json.dumps(console_errors + page_errors, ensure_ascii=False)[:400])

    # ---------- 17. desktop ----------
    ctx.close()
    browser.close()
    browser2 = p.chromium.launch(args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"])
    dctx = browser2.new_context(viewport={"width": 1440, "height": 900}, locale="ko-KR",
                               permissions=["clipboard-read", "clipboard-write"])
    dp = dctx.new_page()
    derr = []
    dp.on("console", lambda m: derr.append(m.text) if m.type == "error" else None)
    dp.on("pageerror", lambda e: derr.append(str(e)))
    dp.goto(URL, wait_until="networkidle")
    dp.click("#menuBtn")
    dp.set_input_files("#importFile", path)
    dp.wait_for_timeout(600)
    check("데스크톱: 3개 로드", dp.evaluate("window.__clipVault.count()") == 3)
    dp.keyboard.press("Escape")
    cols = dp.evaluate("getComputedStyle(document.querySelector('.list')).gridTemplateColumns")
    check("데스크톱 다열 그리드", len(cols.split()) >= 2, cols)
    dp.screenshot(path=f"{SHOTS}/desktop-home.png", full_page=True)
    dp.click("#fab")
    dp.wait_for_selector("#sheetWrap:not([hidden])")
    dp.screenshot(path=f"{SHOTS}/desktop-add.png")
    dp.keyboard.press("Escape")
    check("데스크톱 콘솔 에러 0건", len(derr) == 0, str(derr)[:300])
    dctx.close()
    browser2.close()

passed = sum(1 for _, ok, _ in results if ok)
print(f"\n==== {passed}/{len(results)} passed ====")
for name, ok, extra in results:
    if not ok:
        print("FAILED:", name, extra)
sys.exit(0 if passed == len(results) else 1)

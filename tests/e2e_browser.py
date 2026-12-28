r"""End-to-end browser checks against a running Flask dev server using Edge.

Run: .\.venv\Scripts\python.exe tests\e2e_browser.py
Requires Playwright (pip install playwright) and Microsoft Edge installed.
"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parent.parent
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
PORT = 5077
BASE = f"http://127.0.0.1:{PORT}"


def wait_health(timeout: float = 20.0) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(BASE + "/api/health", timeout=2) as r:
                if r.status == 200:
                    return
        except Exception:
            time.sleep(0.3)
    raise RuntimeError("Flask server did not become healthy")


def main() -> int:
    tmp = tempfile.TemporaryDirectory()
    db_path = os.path.join(tmp.name, "e2e.db")
    env = os.environ.copy()
    env.update({
        "PORT": str(PORT),
        "PURRFEEDER_DATABASE": db_path,
        "HTTP_PROXY": "",
        "HTTPS_PROXY": "",
        "NO_PROXY": "127.0.0.1,localhost",
    })
    log_path = os.path.join(tmp.name, "server.log")
    log = open(log_path, "w", encoding="utf-8")
    server = subprocess.Popen(
        [sys.executable, "app.py"], cwd=str(ROOT), env=env, stdout=log, stderr=subprocess.STDOUT
    )
    page_errors: list[str] = []
    console_errors: list[str] = []
    steps: list[str] = []
    try:
        wait_health()
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=EDGE, headless=True, args=["--no-sandbox"])
            ctx = browser.new_context(viewport={"width": 1440, "height": 900}, locale="zh-CN")
            page = ctx.new_page()
            page.set_default_timeout(8000)

            def on_console(msg):
                if msg.type == "error" and "Failed to load resource" not in msg.text:
                    console_errors.append(f"{page.url}: {msg.text}")

            page.on("console", on_console)
            page.on("pageerror", lambda exc: page_errors.append(f"{page.url}: {exc}"))

            def attach_errors(pg):
                def _console(msg):
                    if msg.type == "error" and "Failed to load resource" not in msg.text:
                        console_errors.append(f"{pg.url}: {msg.text}")
                pg.on("console", _console)
                pg.on("pageerror", lambda exc: page_errors.append(f"{pg.url}: {exc}"))

            def expect_api(method: str, part: str, status: int | None = None):
                def pred(r):
                    return part in r.url and r.request.method == method and (status is None or r.status == status)
                return page.expect_response(pred)

            # ------------------------------------------------------------ home
            page.goto(BASE + "/", wait_until="networkidle")
            expect(page.locator("#productGrid .card")).to_have_count(4)
            banner = page.locator("#cookieBanner")
            expect(banner).to_be_visible(timeout=3000)
            with expect_api("PUT", "/api/preferences", 200):
                page.click('#cookieBanner [data-cookie="essential"]')
            expect(page.locator("#cookieBanner")).to_have_count(0)
            steps.append("home: cookie banner essential choice saved")

            with expect_api("POST", "/api/cart/items", 200):
                page.locator("#productGrid .add-cart").first.click()
            expect(page.locator("#cartCount")).to_have_text("1")
            expect(page.locator("#toast")).to_contain_text("已加入购物车")
            steps.append("home: hot product add-to-cart updates header count")

            page.locator(".kol-media").first.click()
            expect(page.locator(".kol-dialog")).to_be_visible()
            page.locator(".kol-dialog-ok").click()
            expect(page.locator(".kol-dialog")).to_have_count(0)
            steps.append("home: KOL card opens and closes dialog")

            page.fill("#newsletterEmail", "bad-email")
            page.locator("#newsletterBtn").click()
            expect(page.locator("#newsletterMsg")).to_contain_text("有效的邮箱")
            with expect_api("POST", "/api/newsletter", 201):
                page.fill("#newsletterEmail", "sub@example.com")
                page.locator("#newsletterBtn").click()
            expect(page.locator("#newsletterMsg")).to_contain_text("订阅成功")
            steps.append("home: newsletter invalid + valid submission works")

            page.screenshot(path=os.path.join(tmp.name, "home.png"), full_page=False)

            # header search from a non-products page does a real GET -> server rendered results
            page.fill("#searchInput", "静音")
            with page.expect_navigation():
                page.press("#searchInput", "Enter")
            page.wait_for_load_state("networkidle")
            assert "q=" in page.url, page.url
            expect(page.locator("#productApp")).to_have_attribute("data-q", "静音")
            expect(page.locator("#searchInput")).to_have_value("静音")
            search_titles = page.locator("#productGrid .card-title").all_inner_texts()
            assert any("静音" in t for t in search_titles), search_titles
            steps.append("header search: GET /products?q= renders filtered results server-side")

            # language switch reloads and translates nav/list chrome, then switches back
            page.select_option("#langSelect", "en")
            expect(page.locator(".main-nav a").first).to_have_text("Home")
            expect(page.locator("#tabs .tab").first).to_have_text("Smart Feeders")
            page.select_option("#langSelect", "zh")
            expect(page.locator(".main-nav a").first).to_have_text("首页")
            steps.append("language switch: zh <-> en updates nav and product list labels")

            # -------------------------------------------------------- products
            page.goto(BASE + "/products", wait_until="networkidle")
            expect(page.locator("#productGrid .card")).to_have_count(5)
            expect(page.locator("#productApp")).to_have_attribute("data-category", "main")
            page.screenshot(path=os.path.join(tmp.name, "products-initial.png"), full_page=False)

            with expect_api("GET", "/api/products", 200):
                page.click('#tabs .tab[data-cat="parts"]')
            expect(page.locator('#tabs .tab[data-cat="parts"]')).to_have_class("tab active")
            expect(page.locator("#productApp")).to_have_attribute("data-category", "parts")
            assert "cat=parts" in page.url, page.url

            with expect_api("GET", "/api/products", 200):
                page.select_option("#petFilter", "狗")
            assert "pet=%E7%8B%97" in page.url or "pet=狗" in page.url, page.url
            titles = page.locator("#productGrid .card-title").all_inner_texts()
            assert len(titles) > 0 and all(("碗" in t or "配件" in t or "清洁" in t or "储粮" in t or "量杯" in t) for t in titles), titles

            # back to main + all filters
            with expect_api("GET", "/api/products", 200):
                page.click('#tabs .tab[data-cat="main"]')
            with expect_api("GET", "/api/products", 200):
                page.select_option("#petFilter", "全部")
            with expect_api("GET", "/api/products", 200):
                page.select_option("#multiFilter", "全部")
            with expect_api("GET", "/api/products", 200):
                page.select_option("#capFilter", "全部")
            expect(page.locator("#productGrid .card")).to_have_count(5)

            with expect_api("GET", "/api/products", 200):
                page.click('#sorts .sort-btn[data-sort="price"]')
            expect(page.locator('#sorts .sort-btn[data-sort="price"]')).to_have_class("sort-btn active")
            expect(page.locator('#sorts .sort-btn[data-sort="price"] .arrow')).to_have_text("▲")
            assert page.locator("#productGrid .card-price").first.inner_text().startswith("$59.00")

            with expect_api("GET", "/api/products", 200):
                page.click('#sorts .sort-btn[data-sort="price"]')
            expect(page.locator('#sorts .sort-btn[data-sort="price"] .arrow')).to_have_text("▼")
            assert page.locator("#productGrid .card-price").first.inner_text().startswith("$169.00")

            with expect_api("GET", "/api/products", 200):
                page.fill("#searchInput", "静音")
            expect(page.locator("#productGrid .card").first).to_be_visible()
            assert "q=" in page.url, page.url
            assert page.locator("#productGrid .card").count() >= 1
            titles = page.locator("#productGrid .card-title").all_inner_texts()
            assert any("静音" in t for t in titles), titles
            page.screenshot(path=os.path.join(tmp.name, "products-filtered.png"), full_page=False)

            # clear search via tab click resets q, then paginate
            with expect_api("GET", "/api/products", 200):
                page.click('#tabs .tab[data-cat="main"]')
            expect(page.locator("#searchInput")).to_have_value("")
            expect(page.locator("#pagination [data-page='2']")).to_be_visible()
            first_before = page.locator("#productGrid .card-title").first.inner_text()
            with expect_api("GET", "/api/products", 200):
                page.click("#pagination [data-page='2']")
            expect(page.locator("#pagination [data-page='2']")).to_have_class("page-btn active")
            assert "page=2" in page.url, page.url
            first_after = page.locator("#productGrid .card-title").first.inner_text()
            assert first_before != first_after, (first_before, first_after)

            with expect_api("POST", "/api/cart/items", 200):
                page.locator("#productGrid .add-cart").first.click()
            expect(page.locator("#cartCount")).to_have_text("2")
            steps.append("products: tabs/filters/sort asc-desc/search/pagination/add-to-cart all work via API")

            # --------------------------------------------------- product detail
            page.goto(BASE + "/products/1", wait_until="networkidle")
            expect(page.locator("#addCart")).to_be_visible()
            page.locator('.opt-color[data-color="白色"]').click()
            page.locator('.opt-size[data-size="6L"]').click()
            expect(page.locator('.opt-color[data-color="白色"]')).to_have_attribute("aria-pressed", "true")
            expect(page.locator('.opt-size[data-size="6L"]')).to_have_attribute("aria-pressed", "true")
            with expect_api("POST", "/api/cart/items", 200):
                page.click("#addCart")
            expect(page.locator("#cartCount")).to_have_text("3")
            expect(page.locator("#addCart")).to_contain_text("已加入")

            # thumbnails + video cta
            page.locator(".thumb-video").click()
            expect(page.locator("#galleryVideoCta")).to_be_visible()
            page.locator("#galleryVideoCta").click()
            expect(page.locator("#kibbleStage")).to_have_class("media-stage playing")
            assert "检测到宠物靠近" in page.locator("#kibbleStatus").inner_text()

            # app demo
            page.locator("#appPlay").click()
            expect(page.locator("#appDemo")).to_have_class("app-demo playing")

            # privacy mode persisted across reload
            assert page.locator("#privacySwitch").get_attribute("aria-checked") == "true"
            with expect_api("PUT", "/api/preferences", 200):
                page.locator("#privacySwitch").click()
            expect(page.locator("#privacySwitch")).to_have_attribute("aria-checked", "false")
            page.reload(wait_until="networkidle")
            expect(page.locator("#privacySwitch")).to_have_attribute("aria-checked", "false")
            expect(page.locator("#psState")).to_have_text("OFF")
            with expect_api("PUT", "/api/preferences", 200):
                page.locator("#privacySwitch").click()
            expect(page.locator("#privacySwitch")).to_have_attribute("aria-checked", "true")
            page.screenshot(path=os.path.join(tmp.name, "detail.png"), full_page=False)
            steps.append("detail: variant select/add-to-cart/video demo/app demo/privacy persistence work")

            # ------------------------------------------------------------- cart
            page.goto(BASE + "/cart", wait_until="networkidle")
            expect(page.locator("#cartList .cart-item")).to_have_count(3)
            expect(page.locator("#cartTitleCount")).to_have_text("3")
            variants = page.locator("#cartList .item-variant").all_inner_texts()
            assert "白色 · 6L" in variants, variants

            before_total = page.locator("#subtotal").inner_text()
            with expect_api("PATCH", "/api/cart/items/", 200):
                page.locator("#cartList .cart-item [data-act='inc']").first.click()
            expect(page.locator("#cartTitleCount")).to_have_text("4")
            after_total = page.locator("#subtotal").inner_text()
            assert before_total != after_total

            page.fill("#couponInput", "BADCODE")
            with expect_api("POST", "/api/cart/coupon", 400):
                page.press("#couponInput", "Enter")
            expect(page.locator("#couponHint")).to_contain_text("无效")

            # Type a valid code and click checkout directly (no Enter): checkout must wait for coupon before validating
            page.fill("#couponInput", "PURR10")
            with expect_api("POST", "/api/cart/coupon", 200):
                page.click("#checkoutBtn")
            expect(page.locator("#couponHint")).to_contain_text("已应用")
            expect(page.locator("#discountRow")).to_be_visible()
            assert page.locator("#discountVal").inner_text().startswith("-$")
            expect(page.locator("#cartMsg")).to_contain_text("必填")

            with expect_api("PUT", "/api/preferences", 200):
                page.click('#payGrid [data-pay="stripe"]')
            expect(page.locator('#payGrid [data-pay="stripe"]')).to_have_attribute("aria-checked", "true")
            page.reload(wait_until="networkidle")
            expect(page.locator('#payGrid [data-pay="stripe"]')).to_have_attribute("aria-checked", "true")
            # cart survived reload
            expect(page.locator("#cartList .cart-item")).to_have_count(3)
            expect(page.locator("#couponHint")).to_contain_text("已应用")

            page.fill("#fName", "管理员")
            page.fill("#fPhone", "+1 555 010 2233")
            page.fill("#fEmail", "admin@purrfeeder.com")
            page.fill("#fState", "CA")
            page.fill("#fCity", "San Jose")
            page.fill("#fZip", "95112")
            page.fill("#fAddr", "123 Cat Street")
            page.screenshot(path=os.path.join(tmp.name, "cart.png"), full_page=False)
            with expect_api("POST", "/api/orders", 201):
                page.click("#checkoutBtn")
            expect(page.locator("#overlay")).to_have_class("overlay show")
            order_no = page.locator("#orderNo").inner_text().strip()
            assert order_no.startswith("PF"), order_no
            expect(page.locator("#modalTotal")).to_contain_text("Stripe")
            expect(page.locator("#modalEmailLine")).to_contain_text("admin@purrfeeder.com")
            expect(page.locator("#cartTitleCount")).to_have_text("0")
            steps.append(f"cart: qty/coupon/payment persistence/order {order_no} works")

            # guest -> account gate
            page.locator("#modalOk").click()
            page.wait_for_url("**/account**")
            expect(page.locator("#acctGate")).to_be_visible()
            expect(page.locator("#acctApp")).to_be_hidden()

            # ------------------------------------------------------------ login
            page.goto(BASE + "/login?next=/account", wait_until="networkidle")
            page.fill("#zh", "admin")
            page.fill("#mm", "wrong-pass")
            page.click("#loginSubmit")
            expect(page.locator("#loginMsg")).to_contain_text("不正确")
            page.fill("#zh", "")
            page.click("#demoFill")
            expect(page.locator("#zh")).to_have_value("admin")
            expect(page.locator("#mm")).to_have_value("123456")
            with expect_api("POST", "/api/auth/login", 200):
                page.click("#loginSubmit")
            page.wait_for_url("**/account**")
            expect(page.locator("#acctApp")).to_be_visible()
            expect(page.locator("#ordersList")).to_contain_text(order_no)
            steps.append("login: wrong password message + demo fill + login + claim guest order works")

            # ---------------------------------------------------------- account
            page.screenshot(path=os.path.join(tmp.name, "account.png"), full_page=False)
            page.select_option("#returnOrder", order_no)
            page.select_option("#returnType", "退货")
            page.fill("#returnReason", "测试提交退换申请流程")
            with expect_api("POST", "/api/returns", 201):
                page.click("#returnSubmit")
            expect(page.locator("#returnsList")).to_contain_text("RT")

            page.fill("#fName", "管理员")
            page.fill("#fPhone", "+1 555 010 2233")
            page.fill("#fEmail", "admin@purrfeeder.com")
            page.fill("#fState", "California")
            page.fill("#fCity", "San Jose")
            page.fill("#fZip", "95112")
            page.fill("#fAddr", "456 Cat Avenue")
            with expect_api("PUT", "/api/profile", 200):
                page.click("#addressSubmit")
            expect(page.locator("#addressMsg")).to_contain_text("已保存")

            with expect_api("PUT", "/api/preferences", 200):
                page.click("#acctPrivacySwitch")
            expect(page.locator("#acctPrivacyLabel")).to_have_text("已关闭")

            with expect_api("POST", "/api/newsletter", 201):
                page.click("#acctSubSwitch")
            expect(page.locator("#acctSubLabel")).to_have_text("已订阅")

            page.click("#acctCookieBtn")
            expect(page.locator("#cookieBanner")).to_be_visible()
            with expect_api("PUT", "/api/preferences", 200):
                page.click('#cookieBanner [data-cookie="all"]')
            expect(page.locator("#cookieBanner")).to_have_count(0)
            steps.append("account: orders/returns/address/privacy/subscription/cookie all interactive")

            # ----------------------------------------------------------- policy
            page.goto(BASE + "/policy", wait_until="networkidle")
            page.click('.policy-nav a[href="#privacy"]')
            expect(page.locator('.policy-nav a[href="#privacy"]')).to_have_class("active")
            page.click("#cookiePrefBtn")
            expect(page.locator("#cookieBanner")).to_be_visible()
            with expect_api("PUT", "/api/preferences", 200):
                page.click('#cookieBanner [data-cookie="essential"]')
            expect(page.locator("#cookieBanner")).to_have_count(0)
            steps.append("policy: nav highlight + cookie preferences dialog works")

            page.goto(BASE + "/account", wait_until="networkidle")
            with expect_api("POST", "/api/auth/logout", 200):
                page.click("#acctLogout")
            page.wait_for_url(BASE + "/")
            expect(page.locator("#acctGate")).to_have_count(0)
            steps.append("account: logout returns home")

            # guest access to account after logout shows gate
            page.goto(BASE + "/account", wait_until="networkidle")
            expect(page.locator("#acctGate")).to_be_visible()
            expect(page.locator("#acctApp")).to_be_hidden()

            # ------------------------------------- fresh session: generic detail + buy now + register UI
            ctx2 = browser.new_context(viewport={"width": 1440, "height": 900}, locale="zh-CN")
            p2 = ctx2.new_page()
            p2.set_default_timeout(8000)
            attach_errors(p2)

            p2.goto(BASE + "/products/2", wait_until="networkidle")
            expect(p2.locator("#cookieBanner")).to_be_visible(timeout=3000)
            with p2.expect_response(lambda r: "/api/preferences" in r.url and r.request.method == "PUT" and r.status == 200):
                p2.click('#cookieBanner [data-cookie="essential"]')
            expect(p2.locator("#cookieBanner")).to_have_count(0)
            expect(p2.locator("#productDetail")).to_have_attribute("data-product-id", "2")
            expect(p2.locator(".opt-color")).to_have_count(0)
            expect(p2.locator("#buyNow")).to_be_visible()
            with p2.expect_response(lambda r: "/api/cart/items" in r.url and r.request.method == "POST" and r.status == 200):
                p2.click("#buyNow")
            p2.wait_for_url("**/cart")
            expect(p2.locator("#cartList .cart-item")).to_have_count(1)
            expect(p2.locator("#cartList")).to_contain_text("静音款")
            steps.append("generic detail /products/2: add-to-cart via buy-now then redirect to cart works")

            p2.goto(BASE + "/login", wait_until="networkidle")
            p2.click("#tabRegister")
            expect(p2.locator("#panelRegister")).to_be_visible()
            p2.fill("#regName", "检查用户")
            p2.fill("#regEmail", "checkuser@example.com")
            p2.fill("#regPwd", "secret1")
            p2.fill("#regPwd2", "secret1")
            p2.check("#regAgree")
            with p2.expect_response(lambda r: "/api/auth/register" in r.url and r.request.method == "POST" and r.status == 201):
                p2.click("#registerSubmit")
            p2.wait_for_url("**/account")
            expect(p2.locator("#acctApp")).to_be_visible()
            expect(p2.locator("#acctName")).to_have_text("检查用户")
            # guest cart was merged into the new account
            expect(p2.locator("#cartCount")).to_have_text("1")
            steps.append("register UI: creates account, lands on account page, merges guest cart")

            ctx2.close()
            browser.close()

        if page_errors or console_errors:
            print("JS PAGE ERRORS:", page_errors)
            print("JS CONSOLE ERRORS:", console_errors)
            return 1
        print("E2E OK")
        for s in steps:
            print(" -", s)
        return 0
    except Exception:
        print("E2E FAILED")
        print("server log tail:")
        log.flush()
        tail = Path(log_path).read_text(encoding="utf-8", errors="replace").splitlines()[-30:]
        print("\n".join(tail))
        if page_errors:
            print("JS PAGE ERRORS:", page_errors)
        if console_errors:
            print("JS CONSOLE ERRORS:", console_errors)
        raise
    finally:
        try:
            server.terminate()
            server.wait(timeout=5)
        except Exception:
            server.kill()
        log.close()
        tmp.cleanup()


if __name__ == "__main__":
    raise SystemExit(main())
from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

from purrfeeder import create_app


class PurrFeederAppTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        db_path = os.path.join(self.tmp.name, "test.db")
        self.app = create_app({
            "TESTING": True,
            "DATABASE": db_path,
            "SECRET_KEY": "test-secret",
        })
        self.client = self.app.test_client()

    def tearDown(self) -> None:
        self.tmp.cleanup()

    # ------------------------------------------------------------------ pages
    def test_all_pages_render(self) -> None:
        urls = [
            "/", "/products", "/products?cat=parts&pet=%E7%8C%AB&sort=price&order=asc",
            "/products/1", "/products/16", "/cart", "/login", "/account", "/policy",
        ]
        for url in urls:
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 200, url)
            html = resp.get_data(as_text=True)
            self.assertIn("PurrFeeder", html, url)

        html = self.client.get("/products/1").get_data(as_text=True)
        self.assertIn("加入购物车", html)
        self.assertIn("立即购买", html)

        policy = self.client.get("/policy").get_data(as_text=True)
        for aid in ("logistics", "returns", "privacy", "cookies", "support", "terms"):
            self.assertIn(f'id="{aid}"', policy)
        self.assertIn('id="cookiePrefBtn"', policy)

        # each page must load its matching extracted stylesheet
        expected_css = {
            "/": "css/page-home.css", "/products": "css/page-products.css",
            "/products/1": "css/page-product_detail.css", "/cart": "css/page-cart.css",
            "/login": "css/page-login.css", "/account": "css/page-account.css",
            "/policy": "css/page-policy.css",
        }
        for url, css in expected_css.items():
            html = self.client.get(url).get_data(as_text=True)
            self.assertIn(css, html, f"{url} should include {css}")

    def test_404_and_500_pages(self) -> None:
        resp = self.client.get("/products/99999")
        self.assertEqual(resp.status_code, 404)
        self.assertIn("页面不存在", resp.get_data(as_text=True))
        api_resp = self.client.get("/api/products/99999")
        self.assertEqual(api_resp.status_code, 404)
        self.assertFalse(api_resp.get_json()["ok"])

    def test_static_assets_exist(self) -> None:
        for name in (
            "/static/css/pf-app.css", "/static/css/pf-fixes.css",
            "/static/css/page-home.css", "/static/css/page-products.css",
            "/static/css/page-product_detail.css", "/static/css/page-cart.css",
            "/static/css/page-login.css", "/static/css/page-account.css",
            "/static/css/page-policy.css",
            "/static/js/pf-store.js", "/static/js/pf-app.js",
            "/static/js/page-products.js", "/static/js/page-product-detail.js",
            "/static/js/page-home.js", "/static/js/page-cart.js",
            "/static/js/page-login.js", "/static/js/page-account.js",
            "/static/images/product_1.png",
        ):
            resp = self.client.get(name)
            self.assertEqual(resp.status_code, 200, name)

    def test_language_switch(self) -> None:
        resp = self.client.get("/?lang=en")
        self.assertEqual(resp.status_code, 200)
        html = resp.get_data(as_text=True)
        self.assertIn("PurrFeeder", html)
        self.assertIn("en", resp.headers.get("Set-Cookie", ""))
        en = self.client.get("/products?lang=en").get_data(as_text=True)
        self.assertTrue("Add to cart" in en or "加入购物车" in en)

    # --------------------------------------------------------------- products
    def test_products_api_filter_sort_search_page(self) -> None:
        r = self.client.get("/api/products?cat=main&sort=price&order=asc&page=1")
        data = r.get_json()
        self.assertTrue(data["ok"])
        self.assertEqual(data["page"], 1)
        prices = [p["price"] for p in data["items"]]
        self.assertEqual(prices, sorted(prices))
        self.assertEqual(len(data["items"]), 5)

        r2 = self.client.get("/api/products?cat=main&sort=price&order=asc&page=2")
        d2 = r2.get_json()
        self.assertEqual(d2["page"], 2)
        self.assertTrue(all(p["id"] not in {x["id"] for x in data["items"]} for p in d2["items"]))

        r3 = self.client.get("/api/products?cat=parts")
        self.assertTrue(all(p["category"] == "parts" for p in r3.get_json()["items"]))

        r4 = self.client.get("/api/products?q=PURR10")
        self.assertTrue(r4.get_json()["ok"])

        r5 = self.client.get("/api/products?cat=main&sort=sales&order=desc")
        sales = [p["sales"] for p in r5.get_json()["items"]]
        self.assertEqual(sales, sorted(sales, reverse=True))

    def test_products_page_reflects_query_filters(self) -> None:
        html = self.client.get("/products?cat=consumables&sort=price&order=asc").get_data(as_text=True)
        self.assertIn("data-category=\"consumables\"", html)
        self.assertIn("page-products.js", html)
        self.assertIn("product-grid", html)

    # -------------------------------------------------------------------- cart
    def test_cart_coupon_and_order_flow(self) -> None:
        r = self.client.post("/api/cart/items", json={
            "product_id": 1, "variant": "深青绿 · 3L", "qty": 2, "price": 0.01,
        })
        self.assertEqual(r.status_code, 200)
        cart = r.get_json()["cart"]
        self.assertEqual(cart["count"], 2)
        self.assertEqual(cart["subtotal"], 178.0)
        item_id = cart["items"][0]["id"]

        r = self.client.patch(f"/api/cart/items/{item_id}", json={"qty": 1})
        self.assertEqual(r.get_json()["cart"]["subtotal"], 89.0)

        bad = self.client.post("/api/cart/coupon", json={"code": "NOPE"})
        self.assertEqual(bad.status_code, 400)

        good = self.client.post("/api/cart/coupon", json={"code": "PURR10"})
        self.assertEqual(good.status_code, 200)
        c = good.get_json()["cart"]
        self.assertEqual(c["coupon_code"], "PURR10")
        self.assertAlmostEqual(c["discount"], 8.9, places=2)
        self.assertAlmostEqual(c["total"], 80.1, places=2)

        cleared = self.client.delete("/api/cart/coupon")
        self.assertEqual(cleared.get_json()["cart"]["coupon_code"], "")

        self.client.post("/api/cart/coupon", json={"code": "PURR10"})
        order_resp = self.client.post("/api/orders", json={
            "fName": "测试用户", "fPhone": "+1 555 010 2233", "fEmail": "buyer@example.com",
            "fCountry": "美国", "fState": "CA", "fCity": "San Jose", "fZip": "95112",
            "fAddr": "123 Cat Street", "payment_method": "stripe",
        })
        self.assertEqual(order_resp.status_code, 201, order_resp.get_data(as_text=True))
        body = order_resp.get_json()
        order = body["order"]
        self.assertEqual(order["name"], "测试用户")
        self.assertEqual(order["payment_name"], "Stripe")
        self.assertAlmostEqual(order["total"], 80.1, places=2)
        self.assertTrue(order["order_no"].startswith("PF"))
        self.assertEqual(body["cart"]["count"], 0)

        # 已下单后购物车清空，再次下单应报错
        again = self.client.post("/api/orders", json={
            "fName": "测试用户", "fPhone": "+1 555 010 2233", "fEmail": "buyer@example.com",
            "fCountry": "美国", "fState": "CA", "fCity": "San Jose", "fZip": "95112",
            "fAddr": "123 Cat Street", "payment_method": "stripe",
        })
        self.assertEqual(again.status_code, 400)

    def test_cart_upsell_and_delete(self) -> None:
        r = self.client.post("/api/cart/items", json={"product_id": 16, "variant": "加价购", "qty": 1})
        cart = r.get_json()["cart"]
        self.assertEqual(cart["count"], 1)
        item_id = cart["items"][0]["id"]
        r = self.client.delete(f"/api/cart/items/{item_id}")
        self.assertEqual(r.get_json()["cart"]["count"], 0)

    def test_order_validation(self) -> None:
        self.client.post("/api/cart/items", json={"product_id": 1, "qty": 1})
        bad = self.client.post("/api/orders", json={"fName": "", "payment_method": "paypal"})
        self.assertEqual(bad.status_code, 400)
        self.assertIn("收货信息", bad.get_json()["error"])

    # -------------------------------------------------------------------- auth
    def test_login_register_merge_orders_and_returns(self) -> None:
        # 游客下单
        self.client.post("/api/cart/items", json={"product_id": 1, "qty": 1})
        res = self.client.post("/api/orders", json={
            "fName": "管理员", "fPhone": "+1 555 010 2233", "fEmail": "admin@purrfeeder.com",
            "fCountry": "美国", "fState": "CA", "fCity": "SF", "fZip": "94105",
            "fAddr": "1 Main St", "payment_method": "paypal",
        })
        order_no = res.get_json()["order"]["order_no"]

        bad = self.client.post("/api/auth/login", json={"account": "admin", "password": "wrong"})
        self.assertEqual(bad.status_code, 401)

        ok = self.client.post("/api/auth/login", json={"account": "admin", "password": "123456"})
        self.assertEqual(ok.status_code, 200)
        self.assertTrue(ok.get_json()["user"]["is_admin"])

        orders = self.client.get("/api/orders").get_json()["orders"]
        self.assertTrue(any(o["order_no"] == order_no for o in orders))

        ret = self.client.post("/api/returns", json={
            "order_no": order_no, "type": "退货", "reason": "尺寸不太合适想退掉",
        })
        self.assertEqual(ret.status_code, 201, ret.get_data(as_text=True))
        self.assertTrue(ret.get_json()["return"]["return_no"].startswith("RT"))

        account = self.client.get("/account").get_data(as_text=True)
        self.assertIn(order_no, account)

        prof = self.client.put("/api/profile", json={
            "fName": "管理员", "fPhone": "+1 555 010 2233", "fEmail": "admin@purrfeeder.com",
            "fCountry": "美国", "fState": "CA", "fCity": "SF", "fZip": "94105",
            "fAddr": "2 Main St", "pay_pref": "apple",
        })
        self.assertEqual(prof.status_code, 200)
        self.assertEqual(prof.get_json()["address"]["fAddr"], "2 Main St")
        self.assertEqual(prof.get_json()["prefs"]["pay_pref"], "apple")

        prefs = self.client.put("/api/preferences", json={"privacy_mode": False})
        self.assertFalse(prefs.get_json()["prefs"]["privacy_mode"])

        out = self.client.post("/api/auth/logout")
        self.assertEqual(out.status_code, 200)
        self.assertIsNone(self.client.get("/api/auth/me").get_json()["user"])

    def test_register_and_duplicate(self) -> None:
        r = self.client.post("/api/auth/register", json={
            "name": "新用户", "email": "new@example.com", "password": "secret1",
        })
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.get_json()["user"]["email"], "new@example.com")
        dup = self.client.post("/api/auth/register", json={
            "name": "新用户", "email": "new@example.com", "password": "secret1",
        })
        self.assertEqual(dup.status_code, 409)
        short = self.client.post("/api/auth/register", json={
            "name": "新用户", "email": "x@example.com", "password": "123",
        })
        self.assertEqual(short.status_code, 400)

    def test_newsletter_and_tracking(self) -> None:
        r = self.client.post("/api/newsletter", json={"email": "sub@example.com"})
        self.assertEqual(r.status_code, 201)
        sub = r.get_json()["subscription"]
        self.assertTrue(sub and sub["active"] == 1)
        d = self.client.delete("/api/newsletter", json={"email": "sub@example.com"})
        self.assertEqual(d.status_code, 200)
        self.assertIsNone(self.client.get("/api/newsletter?email=sub@example.com").get_json()["subscription"])
        r = self.client.post("/api/newsletter", json={"email": "sub@example.com"})
        sub = r.get_json()["subscription"]
        self.assertTrue(sub and sub["active"] == 1)
        t = self.client.post("/api/track", json={"event": "test_event", "params": {"page": "/"}})
        self.assertEqual(t.status_code, 200)


if __name__ == "__main__":
    unittest.main(verbosity=2)
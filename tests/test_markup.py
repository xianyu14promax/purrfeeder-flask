from __future__ import annotations

import os
import re
import tempfile
import unittest
from html.parser import HTMLParser
from urllib.parse import urlsplit

from purrfeeder import create_app


class PageParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.ids: list[str] = []
        self.labels_for: list[str] = []
        self.hrefs: list[str] = []
        self.srcs: list[str] = []
        self.stylesheets: list[str] = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if "id" in a:
            self.ids.append(a["id"])
        if tag == "label" and "for" in a:
            self.labels_for.append(a["for"])
        if tag in ("a", "link") and "href" in a:
            self.hrefs.append(a["href"])
        if tag == "link" and a.get("rel") == "stylesheet" and "href" in a:
            self.stylesheets.append(a["href"])
        if "src" in a:
            self.srcs.append(a["src"])


PAGES = [
    "/", "/products", "/products?cat=parts&sort=price&order=asc&page=1&pet=%E7%8C%AB",
    "/products/1", "/products/16", "/cart", "/login", "/account", "/policy",
]


class MarkupAuditTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.app = create_app({
            "TESTING": True,
            "DATABASE": os.path.join(self.tmp.name, "audit.db"),
            "SECRET_KEY": "audit-secret",
        })
        self.client = self.app.test_client()

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def parse(self, html: str) -> PageParser:
        p = PageParser()
        p.feed(html)
        p.close()
        return p

    def test_unique_ids_and_label_targets(self) -> None:
        for url in PAGES:
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 200, url)
            p = self.parse(resp.get_data(as_text=True))
            dupes = sorted({x for x in p.ids if p.ids.count(x) > 1})
            self.assertEqual(dupes, [], f"{url} has duplicate ids: {dupes}")
            missing_labels = sorted({x for x in p.labels_for if x not in p.ids})
            self.assertEqual(missing_labels, [], f"{url} labels missing targets: {missing_labels}")

        # logged-in account page as well
        self.client.post("/api/auth/login", json={"account": "admin", "password": "123456"})
        html = self.client.get("/account").get_data(as_text=True)
        self.assertNotIn('id="acctApp" hidden', html)
        p = self.parse(html)
        dupes = sorted({x for x in p.ids if p.ids.count(x) > 1})
        self.assertEqual(dupes, [], f"logged-in /account has duplicate ids: {dupes}")

    def test_internal_links_static_assets_and_fragments(self) -> None:
        policy_ids = set(self.parse(self.client.get("/policy").get_data(as_text=True)).ids)
        for url in PAGES:
            resp = self.client.get(url)
            html = resp.get_data(as_text=True)
            p = self.parse(html)
            page_ids = set(p.ids)

            for src in p.srcs:
                if src.startswith("/static/"):
                    self.assertEqual(self.client.get(src).status_code, 200, f"{url} -> {src}")
            for href in p.hrefs:
                if href.startswith("#") and len(href) > 1:
                    self.assertIn(href[1:], page_ids, f"{url} broken anchor {href}")
                if href.startswith("/"):
                    parts = urlsplit(href)
                    target = parts.path + (("?" + parts.query) if parts.query else "")
                    r2 = self.client.get(target)
                    self.assertLess(r2.status_code, 400, f"{url} link {href} -> {r2.status_code}")
                    if parts.fragment:
                        if parts.path == "/policy":
                            self.assertIn(parts.fragment, policy_ids, f"policy missing #{parts.fragment}")
                        elif parts.path == "/account" and parts.fragment:
                            # account sections are rendered when logged in
                            continue
                        else:
                            self.assertIn(parts.fragment, self.parse(r2.get_data(as_text=True)).ids,
                                          f"{url} link {href} fragment missing")

    def test_css_urls_exist(self) -> None:
        css_dir = os.path.join(os.path.dirname(self.app.root_path), "static", "css")
        for name in os.listdir(css_dir):
            if not name.endswith(".css"):
                continue
            text = open(os.path.join(css_dir, name), encoding="utf-8").read()
            for m in re.finditer(r"url\(['\"]?([^'\")]+)['\"]?\)", text):
                target = m.group(1)
                if target.startswith("/static/"):
                    self.assertEqual(self.client.get(target).status_code, 200, f"{name}: {target}")
                elif not target.startswith(("data:", "http", "#")):
                    self.fail(f"{name} has non-absolute CSS url: {target}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
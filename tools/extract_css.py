"""Extract the original page-level CSS into static/css/page-*.css.

Optional one-off helper: keeps the original visual design untouched while
allowing the Flask templates to be rendered server-side with Jinja.

Usage:
    python tools/extract_css.py --src "path/to/original_static_pages"
"""
from __future__ import annotations

import argparse
import re
from pathlib import Path

DST = Path(__file__).resolve().parent.parent / "static" / "css"

PAGES = {
    "home": "首页.html",
    "products": "商品列表页.html",
    "product_detail": "商品详情页.html",
    "cart": "购物车页面.html",
    "login": "注册登录页.html",
    "account": "账户.html",
    "policy": "政策.html",
}

URL_RE = re.compile(r"url\((['\"]?)images/(.*?)\1\)")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--src", required=True, help="Directory containing the original static HTML pages")
    parser.add_argument("--dst", default=str(DST), help="Output CSS directory (default: static/css)")
    args = parser.parse_args()
    src = Path(args.src)
    dst = Path(args.dst)
    dst.mkdir(parents=True, exist_ok=True)
    for key, filename in PAGES.items():
        html = (src / filename).read_text(encoding="utf-8")
        styles = re.findall(r"<style[^>]*>(.*?)</style>", html, flags=re.S | re.I)
        css = "\n".join(styles).strip() + "\n"
        css = URL_RE.sub(lambda m: f"url('/static/images/{m.group(2)}')", css)
        (dst / f"page-{key}.css").write_text(css, encoding="utf-8")
        print(f"{key}: {len(css)} chars")


if __name__ == "__main__":
    main()
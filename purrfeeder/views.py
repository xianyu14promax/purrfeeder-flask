from __future__ import annotations

from urllib.parse import urlencode

from flask import Blueprint, abort, g, redirect, render_template, request, session, url_for

from .db import get_db
from .i18n import get_text
from .services import (
    cart_summary,
    featured_products,
    get_address,
    get_prefs,
    get_product,
    get_subscription,
    list_orders,
    list_products,
    list_returns,
)

bp = Blueprint("views", __name__)


def _user(conn):
    uid = session.get("user_id")
    if not uid:
        return None
    return conn.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()


def _public_user(user):
    if not user:
        return None
    return {
        "id": user["id"],
        "username": user["username"],
        "name": user["name"],
        "email": user["email"],
        "is_admin": bool(user["is_admin"]),
    }


def _lang() -> str:
    return getattr(g, "lang", "zh")


def _bootstrap(conn, user, cart, subscription, prefs) -> dict:
    t = get_text(_lang())
    return {
        "user": _public_user(user),
        "cart": cart,
        "subscription": subscription,
        "prefs": prefs,
        "lang": _lang(),
        "t": {
            "added": t["added"],
            "add_cart": t["add_cart"],
            "empty_products": t["empty_products"],
            "loading": t["loading"],
            "network_error": t["network_error"],
            "cart_added_toast": t["cart_added_toast"],
            "search_empty": t["search_empty"],
            "prev": t["pagination_prev"],
            "next": t["pagination_next"],
        },
    }


def _common(conn, user=None):
    user = user if user is not None else _user(conn)
    cart = cart_summary(conn)
    prefs = get_prefs(conn, user["id"] if user else None)
    sub = get_subscription(conn, user["email"] if user else None)
    return {
        "current_user": _public_user(user),
        "cart": cart,
        "cart_count": cart["count"],
        "lang": _lang(),
        "t": get_text(_lang()),
        "bootstrap": _bootstrap(conn, user, cart, sub, prefs),
    }


@bp.get("/")
def home():
    conn = get_db()
    user = _user(conn)
    ctx = _common(conn, user)
    hot = featured_products(conn, _lang())
    reviews = [
        dict(r) for r in conn.execute(
            "SELECT * FROM reviews WHERE product_id = 1 ORDER BY is_featured DESC, id"
        ).fetchall()
    ]
    sub = get_subscription(conn, user["email"] if user else None)
    return render_template(
        "home.html",
        active_page="home",
        page_title=ctx["t"]["home_title"],
        hot_products=hot,
        reviews=reviews,
        subscription=sub,
        **ctx,
    )


def _category_url(cat: str, q: str = "", filters: dict | None = None) -> str:
    params = {"cat": cat}
    if filters:
        for k in ("pet", "multi", "cap", "sort", "order"):
            if filters.get(k) and not (k == "sort" and filters[k] == "sales") and not (k == "order" and filters[k] == "desc"):
                params[k] = filters[k]
    if q:
        params["q"] = q
    return url_for("views.products") + "?" + urlencode(params)


@bp.get("/products")
def products():
    conn = get_db()
    user = _user(conn)
    ctx = _common(conn, user)
    lang = _lang()

    category = request.args.get("cat") or request.args.get("category") or "main"
    if category not in ("main", "parts", "consumables"):
        category = "main"
    pet = request.args.get("pet", "全部")
    multi = request.args.get("multi", "全部")
    cap = request.args.get("cap", "全部")
    sort = request.args.get("sort", "sales")
    if sort not in ("sales", "price", "new"):
        sort = "sales"
    order = request.args.get("order", "desc")
    if order not in ("asc", "desc"):
        order = "desc"
    q = request.args.get("q", "").strip()
    try:
        page = int(request.args.get("page", 1))
    except ValueError:
        page = 1

    result = list_products(
        conn,
        category=category, pet=pet, multi=multi, cap=cap,
        sort=sort, order=order, q=q, page=page, per_page=5, lang=lang,
    )
    filters = {
        "category": category, "pet": pet, "multi": multi,
        "cap": cap, "sort": sort, "order": order, "q": q,
    }

    def page_url(page_no: int) -> str:
        params = {
            "cat": category, "pet": pet, "multi": multi, "cap": cap,
            "sort": sort, "order": order, "page": page_no,
        }
        if q:
            params["q"] = q
        return url_for("views.products") + "?" + urlencode(params)

    pagination = [
        {"num": i, "url": page_url(i), "active": i == result["page"]}
        for i in range(1, result["pages"] + 1)
    ]
    prev_url = page_url(result["page"] - 1) if result["page"] > 1 else None
    next_url = page_url(result["page"] + 1) if result["page"] < result["pages"] else None

    tabs = [
        {"key": "main", "label": ctx["t"]["tab_main"], "url": _category_url("main", q, filters), "active": category == "main"},
        {"key": "parts", "label": ctx["t"]["tab_parts"], "url": _category_url("parts", q, filters), "active": category == "parts"},
        {"key": "consumables", "label": ctx["t"]["tab_consumables"], "url": _category_url("consumables", q, filters), "active": category == "consumables"},
    ]

    # Sort arrow for initial server render
    arrows = {}
    for key in ("sales", "price", "new"):
        if key == sort:
            arrows[key] = "▲" if order == "asc" else "▼"
        else:
            arrows[key] = ""

    return render_template(
        "products.html",
        active_page="products",
        page_title=ctx["t"]["products_title"],
        products=result["items"],
        total=result["total"],
        page=result["page"],
        pages=result["pages"],
        filters=filters,
        pagination=pagination,
        prev_url=prev_url,
        next_url=next_url,
        tabs=tabs,
        arrows=arrows,
        **ctx,
    )


@bp.get("/products/<int:product_id>")
def product_detail(product_id: int):
    conn = get_db()
    product = get_product(conn, product_id, _lang())
    if not product:
        abort(404)
    user = _user(conn)
    ctx = _common(conn, user)
    addons = []
    if product_id == 1:
        rows = conn.execute("SELECT * FROM products WHERE id IN (16, 18, 19) ORDER BY id").fetchall()
        from .services import serialize_product
        addons = [serialize_product(r, _lang()) for r in rows]

    spec_items = [
        ("品牌", "PurrFeeder"),
        ("型号", "PF-01" if product_id == 1 else f"PF-{product_id:02d}"),
        ("分类", {"main": "喂食器主机", "parts": "配件", "consumables": "耗材"}.get(product["category"], "宠物用品")),
        ("适用宠物", product["pet"]),
        ("多宠/单宠", product["multi"]),
        ("容量档位", product["cap"]),
        ("库存", f"{product['stock']} 件"),
    ]
    if product_id == 1:
        spec_items = [
            ("品牌", "PurrFeeder"), ("无线连接", "Wi-Fi 2.4GHz"), ("型号", "PF-01"),
            ("可选容量", "3L / 6L"), ("产品尺寸", "24.5×20×26.5cm"), ("适用宠物", "猫/小型犬"),
            ("包装尺寸", "28×30×29cm"), ("材质", "食品级塑料、不锈钢碗"), ("净重", "1.6kg"),
        ]

    colors = []
    sizes = []
    for v in product["variants"]:
        if v["color"] and v["color"] not in colors:
            colors.append(v["color"])
        if v["size"] and v["size"] not in sizes:
            sizes.append(v["size"])
    default_variant = product["variants"][0] if product["variants"] else None
    prefs = get_prefs(conn, user["id"] if user else None)

    return render_template(
        "product_detail.html",
        active_page="products",
        page_css="product_detail",
        page_title=f"{product['display_name']} · PurrFeeder",
        product=product,
        addons=addons,
        spec_items=spec_items,
        colors=colors,
        sizes=sizes,
        default_variant=default_variant,
        privacy_mode=prefs["privacy_mode"],
        **ctx,
    )


@bp.get("/cart")
def cart():
    conn = get_db()
    user = _user(conn)
    ctx = _common(conn, user)
    address = get_address(conn, user["id"]) if user else {
        "fName": "", "fPhone": "", "fEmail": "", "fCountry": "美国",
        "fState": "", "fCity": "", "fZip": "", "fAddr": "",
    }
    prefs = get_prefs(conn, user["id"] if user else None)
    from .services import serialize_product
    upsell_rows = conn.execute(
        "SELECT * FROM products WHERE id IN (16, 18, 19) ORDER BY id"
    ).fetchall()
    upsell_products = [serialize_product(r, _lang()) for r in upsell_rows]
    return render_template(
        "cart.html",
        active_page="cart",
        page_title="购物车 · PurrFeeder",
        address=address,
        pay_pref=prefs["pay_pref"],
        upsell_products=upsell_products,
        **ctx,
    )


@bp.get("/login")
def login():
    conn = get_db()
    user = _user(conn)
    next_url = request.args.get("next", "")
    if not next_url.startswith("/") or next_url.startswith("//"):
        next_url = ""
    if user:
        return redirect(next_url or url_for("views.account"))
    ctx = _common(conn, None)
    return render_template(
        "login.html",
        active_page="account",
        page_css="login",
        page_title=ctx["t"]["login_title"] + " · PurrFeeder",
        next_url=next_url,
        **ctx,
    )


@bp.get("/account")
def account():
    conn = get_db()
    user = _user(conn)
    ctx = _common(conn, user)
    if not user:
        return render_template(
            "account.html",
            active_page="account",
            page_title=ctx["t"]["account_title"] + " · PurrFeeder",
            orders=[], returns=[], address={}, prefs=get_prefs(conn, None),
            **ctx,
        )
    address = get_address(conn, user["id"])
    prefs = get_prefs(conn, user["id"])
    orders = list_orders(conn, user["id"])
    returns = list_returns(conn, user["id"])
    sub = get_subscription(conn, user["email"])
    return render_template(
        "account.html",
        active_page="account",
        page_title=ctx["t"]["account_title"] + " · PurrFeeder",
        orders=orders,
        returns=returns,
        address=address,
        prefs=prefs,
        subscription=sub,
        **ctx,
    )


@bp.get("/policy")
def policy():
    conn = get_db()
    user = _user(conn)
    ctx = _common(conn, user)
    return render_template(
        "policy.html",
        active_page="policy",
        page_title=ctx["t"]["policy_title"] + " · PurrFeeder",
        **ctx,
    )
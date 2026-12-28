from __future__ import annotations

import re
import uuid
from datetime import date
from urllib.parse import quote

from flask import session

PAY_NAMES = {"paypal": "PayPal", "stripe": "Stripe", "apple": "Apple Pay"}
STEP_NAMES = ["已下单", "已发货", "运输中", "已签收"]
RETURN_TYPES = ("退货", "换货", "保修")


def money(value) -> float:
    return round(float(value or 0), 2)


def img_url(path: str) -> str:
    if not path:
        return "/static/images/product_1.png"
    if path.startswith("http://") or path.startswith("https://"):
        return path
    if path.startswith("/"):
        return path
    return "/static/" + quote(path, safe="/")


def serialize_product(row, lang: str = "zh") -> dict:
    p = dict(row)
    p["display_name"] = p["name_en"] if lang == "en" and p.get("name_en") else p["name"]
    p["img_url"] = img_url(p["img"])
    p["price_display"] = f"${p['price']:.2f}"
    p["origin_display"] = f"${p['origin_price']:.2f}" if p.get("origin_price") else ""
    p["url"] = f"/products/{p['id']}"
    return p


def list_products(
    conn,
    *,
    category: str = "main",
    pet: str = "全部",
    multi: str = "全部",
    cap: str = "全部",
    sort: str = "sales",
    order: str = "desc",
    q: str = "",
    page: int = 1,
    per_page: int = 5,
    lang: str = "zh",
) -> dict:
    where = []
    params: list = []
    q = (q or "").strip()
    if q:
        where.append("(name LIKE ? OR name_en LIKE ? OR description LIKE ?)")
        like = f"%{q}%"
        params.extend([like, like, like])
    else:
        where.append("category = ?")
        params.append(category)

    if pet and pet != "全部":
        where.append("(pet = ? OR pet = '通用')")
        params.append(pet)
    if multi and multi != "全部":
        where.append("(multi = ? OR multi = '通用')")
        params.append(multi)
    if cap and cap != "全部":
        where.append("cap = ?")
        params.append(cap)

    sort_col = {"sales": "sales", "price": "price", "new": "newest"}.get(sort, "sales")
    direction = "ASC" if str(order).lower() == "asc" else "DESC"
    where_sql = " AND ".join(where) if where else "1=1"

    total = conn.execute(
        f"SELECT COUNT(*) AS n FROM products WHERE {where_sql}", params
    ).fetchone()["n"]
    try:
        page = int(page)
    except (TypeError, ValueError):
        page = 1
    pages = max(1, (total + per_page - 1) // per_page)
    page = max(1, min(page, pages))
    offset = (page - 1) * per_page

    rows = conn.execute(
        f"""SELECT * FROM products WHERE {where_sql}
            ORDER BY {sort_col} {direction}, id ASC
            LIMIT ? OFFSET ?""",
        [*params, per_page, offset],
    ).fetchall()
    return {
        "items": [serialize_product(r, lang) for r in rows],
        "total": total,
        "page": page,
        "pages": pages,
        "per_page": per_page,
    }


def get_product(conn, product_id: int, lang: str = "zh") -> dict | None:
    row = conn.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
    if not row:
        return None
    p = serialize_product(row, lang)
    p["images"] = [
        dict(r) for r in conn.execute(
            "SELECT * FROM product_images WHERE product_id = ? ORDER BY sort_order, id",
            (product_id,),
        ).fetchall()
    ]
    for im in p["images"]:
        im["img_url"] = img_url(im["url"])
    p["variants"] = [
        dict(r) for r in conn.execute(
            "SELECT * FROM product_variants WHERE product_id = ? ORDER BY is_default DESC, id",
            (product_id,),
        ).fetchall()
    ]
    p["reviews"] = [
        dict(r) for r in conn.execute(
            "SELECT * FROM reviews WHERE product_id = ? ORDER BY is_featured DESC, id DESC",
            (product_id,),
        ).fetchall()
    ]
    p["related"] = [
        serialize_product(r, lang) for r in conn.execute(
            """SELECT * FROM products
               WHERE category = ? AND id != ?
               ORDER BY sales DESC LIMIT 4""",
            (p["category"], product_id),
        ).fetchall()
    ]
    return p


def featured_products(conn, lang: str = "zh") -> list[dict]:
    rows = conn.execute(
        "SELECT * FROM products WHERE is_featured = 1 ORDER BY id = 1 DESC, sales DESC"
    ).fetchall()
    return [serialize_product(r, lang) for r in rows]


# ---------------------------------------------------------------------------
# Cart
# ---------------------------------------------------------------------------

def _empty_cart() -> dict:
    return {
        "items": [], "count": 0, "item_count": 0,
        "subtotal": 0.0, "discount": 0.0, "total": 0.0,
        "coupon": None, "coupon_code": "",
    }


def get_cart(conn, create: bool = True):
    uid = session.get("user_id")
    if uid:
        cart = conn.execute("SELECT * FROM carts WHERE user_id = ?", (uid,)).fetchone()
        if cart is None and create:
            cur = conn.execute("INSERT INTO carts(user_id) VALUES (?)", (uid,))
            conn.commit()
            cart = conn.execute("SELECT * FROM carts WHERE id = ?", (cur.lastrowid,)).fetchone()
        return cart
    token = session.get("cart_token")
    if not token:
        if not create:
            return None
        token = uuid.uuid4().hex
        session["cart_token"] = token
    cart = conn.execute("SELECT * FROM carts WHERE session_key = ?", (token,)).fetchone()
    if cart is None and create:
        cur = conn.execute("INSERT INTO carts(session_key) VALUES (?)", (token,))
        conn.commit()
        cart = conn.execute("SELECT * FROM carts WHERE id = ?", (cur.lastrowid,)).fetchone()
    return cart


def _coupon_row(conn, code: str):
    if not code:
        return None
    return conn.execute("SELECT * FROM coupons WHERE code = ? AND active = 1", (code,)).fetchone()


def _discount_for(coupon, subtotal: float) -> float:
    if not coupon or subtotal <= 0:
        return 0.0
    if coupon["max_uses"] and coupon["used_count"] >= coupon["max_uses"]:
        return 0.0
    if subtotal < coupon["min_subtotal"]:
        return 0.0
    if coupon["type"] == "percent":
        return min(subtotal, round(subtotal * coupon["value"] / 100.0, 2))
    return min(subtotal, round(float(coupon["value"]), 2))


def cart_summary(conn) -> dict:
    cart = get_cart(conn, create=False)
    if cart is None:
        return _empty_cart()
    rows = conn.execute(
        """SELECT ci.id, ci.product_id, ci.variant, ci.qty,
                  p.name, p.name_en, p.img, p.price, p.category,
                  COALESCE(pv.stock, p.stock) AS stock
           FROM cart_items ci
           JOIN products p ON p.id = ci.product_id
           LEFT JOIN product_variants pv
                  ON pv.product_id = ci.product_id AND pv.label = ci.variant
           WHERE ci.cart_id = ? ORDER BY ci.id""",
        (cart["id"],),
    ).fetchall()
    items = []
    subtotal = 0.0
    count = 0
    for r in rows:
        line_total = money(r["price"] * r["qty"])
        subtotal += line_total
        count += r["qty"]
        items.append({
            "id": r["id"],
            "product_id": r["product_id"],
            "name": r["name"],
            "name_en": r["name_en"],
            "variant": r["variant"],
            "qty": r["qty"],
            "price": money(r["price"]),
            "line_total": line_total,
            "img": r["img"],
            "img_url": img_url(r["img"]),
            "stock": r["stock"],
        })
    subtotal = money(subtotal)
    coupon = _coupon_row(conn, cart["coupon_code"])
    discount = _discount_for(coupon, subtotal)
    return {
        "items": items,
        "count": count,
        "item_count": len(items),
        "subtotal": subtotal,
        "discount": money(discount),
        "total": money(subtotal - discount),
        "coupon": {"code": coupon["code"], "label": coupon["label"]} if coupon and discount > 0 else None,
        "coupon_code": cart["coupon_code"] if coupon else "",
    }


def add_cart_item(conn, product_id: int, variant: str = "", qty=1) -> dict:
    product = conn.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
    if not product:
        raise ValueError("商品不存在")
    if product["stock"] <= 0:
        raise ValueError("该商品暂时缺货")

    variant = (variant or "").strip()
    available_stock = int(product["stock"])
    if product_id == 1:
        allowed = {
            r["label"]: r["stock"] for r in conn.execute(
                "SELECT label, stock FROM product_variants WHERE product_id = 1"
            ).fetchall()
        }
        if variant not in allowed:
            variant = "深青绿 · 3L"
        available_stock = int(allowed.get(variant, product["stock"]))
    else:
        if not (product["is_addon"] and variant in ("配件加购", "加价购")):
            variant = ""
    if available_stock <= 0:
        raise ValueError("该规格暂时缺货")

    try:
        qty = int(qty)
    except (TypeError, ValueError):
        qty = 1
    qty = max(1, min(99, qty))
    cart = get_cart(conn, create=True)
    item = conn.execute(
        """SELECT * FROM cart_items
           WHERE cart_id = ? AND product_id = ? AND variant = ?""",
        (cart["id"], product_id, variant),
    ).fetchone()
    max_qty = min(99, max(1, available_stock))
    if item:
        new_qty = min(max_qty, item["qty"] + qty)
        conn.execute("UPDATE cart_items SET qty = ? WHERE id = ?", (new_qty, item["id"]))
    else:
        conn.execute(
            "INSERT INTO cart_items(cart_id, product_id, variant, qty) VALUES (?, ?, ?, ?)",
            (cart["id"], product_id, variant, min(qty, max_qty)),
        )
    conn.execute("UPDATE carts SET updated_at = CURRENT_TIMESTAMP WHERE id = ?", (cart["id"],))
    conn.commit()
    return cart_summary(conn)


def update_cart_item(conn, item_id: int, qty) -> dict:
    cart = get_cart(conn, create=False)
    if cart is None:
        raise ValueError("购物车为空")
    item = conn.execute(
        """SELECT ci.*, COALESCE(pv.stock, p.stock) AS stock
           FROM cart_items ci
           JOIN products p ON p.id = ci.product_id
           LEFT JOIN product_variants pv
                  ON pv.product_id = ci.product_id AND pv.label = ci.variant
           WHERE ci.id = ? AND ci.cart_id = ?""",
        (item_id, cart["id"]),
    ).fetchone()
    if not item:
        raise ValueError("购物车商品不存在")
    try:
        qty = int(qty)
    except (TypeError, ValueError):
        qty = 1
    qty = max(1, min(99, qty))
    if item["stock"] > 0:
        qty = min(qty, int(item["stock"]))
    conn.execute("UPDATE cart_items SET qty = ? WHERE id = ?", (qty, item_id))
    conn.commit()
    return cart_summary(conn)


def remove_cart_item(conn, item_id: int) -> dict:
    cart = get_cart(conn, create=False)
    if cart is not None:
        conn.execute("DELETE FROM cart_items WHERE id = ? AND cart_id = ?", (item_id, cart["id"]))
        conn.commit()
    return cart_summary(conn)


def apply_coupon(conn, code: str) -> tuple[dict, str]:
    cart = get_cart(conn, create=True)
    code = (code or "").strip().upper()
    if not code:
        conn.execute("UPDATE carts SET coupon_code = '' WHERE id = ?", (cart["id"],))
        conn.commit()
        return cart_summary(conn), "优惠码已清除"
    coupon = _coupon_row(conn, code)
    if not coupon:
        raise ValueError("优惠码无效，可用优惠码：PURR10、WELCOME")
    if coupon["max_uses"] and coupon["used_count"] >= coupon["max_uses"]:
        raise ValueError("优惠码使用次数已用完")
    subtotal = cart_summary(conn)["subtotal"]
    if subtotal < coupon["min_subtotal"]:
        raise ValueError(f"商品总额满 ${coupon['min_subtotal']:.0f} 才能使用该优惠码")
    conn.execute("UPDATE carts SET coupon_code = ? WHERE id = ?", (code, cart["id"]))
    conn.commit()
    summary = cart_summary(conn)
    if not summary["coupon"]:
        raise ValueError("优惠码当前不可用")
    return summary, f"已应用 {coupon['label']}"


def merge_carts_on_login(conn, user_id: int) -> None:
    token = session.get("cart_token")
    if not token:
        return
    guest = conn.execute("SELECT * FROM carts WHERE session_key = ?", (token,)).fetchone()
    if not guest:
        session.pop("cart_token", None)
        return
    user_cart = conn.execute("SELECT * FROM carts WHERE user_id = ?", (user_id,)).fetchone()
    if user_cart is None:
        conn.execute(
            "UPDATE carts SET user_id = ?, session_key = NULL WHERE id = ?",
            (user_id, guest["id"]),
        )
    else:
        for item in conn.execute("SELECT * FROM cart_items WHERE cart_id = ?", (guest["id"],)).fetchall():
            existing = conn.execute(
                "SELECT * FROM cart_items WHERE cart_id = ? AND product_id = ? AND variant = ?",
                (user_cart["id"], item["product_id"], item["variant"]),
            ).fetchone()
            if existing:
                conn.execute(
                    "UPDATE cart_items SET qty = ? WHERE id = ?",
                    (min(99, existing["qty"] + item["qty"]), existing["id"]),
                )
            else:
                conn.execute(
                    "INSERT INTO cart_items(cart_id, product_id, variant, qty) VALUES (?, ?, ?, ?)",
                    (user_cart["id"], item["product_id"], item["variant"], item["qty"]),
                )
        conn.execute("DELETE FROM carts WHERE id = ?", (guest["id"],))
    conn.commit()
    session.pop("cart_token", None)


# ---------------------------------------------------------------------------
# Orders / returns / profile
# ---------------------------------------------------------------------------

def claim_guest_orders(conn, user) -> None:
    conn.execute(
        "UPDATE orders SET user_id = ? WHERE user_id IS NULL AND lower(email) = lower(?)",
        (user["id"], user["email"]),
    )
    conn.commit()


def _order_no(conn) -> str:
    prefix = "PF" + date.today().strftime("%Y%m%d") + "-"
    n = conn.execute(
        "SELECT COUNT(*) AS n FROM orders WHERE order_no LIKE ?", (prefix + "%",)
    ).fetchone()["n"] + 1
    while True:
        candidate = f"{prefix}{n % 1000:03d}" if n < 1000 else f"{prefix}{n}"
        exists = conn.execute("SELECT 1 FROM orders WHERE order_no = ?", (candidate,)).fetchone()
        if not exists:
            return candidate
        n += 1


def order_public(conn, row) -> dict:
    o = dict(row)
    o["items"] = [
        dict(r) for r in conn.execute(
            "SELECT * FROM order_items WHERE order_id = ? ORDER BY id", (o["id"],)
        ).fetchall()
    ]
    for it in o["items"]:
        it["img_url"] = img_url(it["img"])
        it["line_total"] = money(it["price"] * it["qty"])
    o["status_index"] = max(0, min(3, int(o.get("status_index") or 0)))
    o["status"] = STEP_NAMES[o["status_index"]]
    if not o.get("tracking_no") and o["status_index"] >= 1:
        digits = re.sub(r"\D", "", o["order_no"])
        o["tracking_no"] = "PFTRK" + digits
    return o


def create_order(conn, payload: dict, user_id: int | None) -> dict:
    fields = ["name", "phone", "email", "country", "state", "city", "zip", "address"]
    data = {k: str(payload.get(k, "")).strip() for k in fields}
    for k in fields:
        if not data[k]:
            raise ValueError("请填写完整的收货信息")
    if not re.match(r"^[^\s@]+@[^\s@]+\.[^\s@]+$", data["email"]):
        raise ValueError("邮箱格式不正确")
    if not re.match(r"^[+\d][\d\s-]{6,}$", data["phone"]):
        raise ValueError("电话格式不正确")
    if data["country"] not in ("美国", "加拿大"):
        raise ValueError("目前仅支持美国与加拿大地址")
    payment = str(payload.get("payment_method", "paypal"))
    if payment not in PAY_NAMES:
        raise ValueError("请选择有效的支付方式")

    summary = cart_summary(conn)
    if not summary["items"]:
        raise ValueError("购物车是空的，先去挑选商品吧")
    for it in summary["items"]:
        if it["qty"] > it["stock"]:
            raise ValueError(f"「{it['name']}」库存不足，当前仅剩 {it['stock']} 件")

    cart = get_cart(conn, create=True)
    coupon_code = cart["coupon_code"] or ""
    order_no = _order_no(conn)
    tracking_no = ""
    try:
        with conn:
            cur = conn.execute(
                """INSERT INTO orders
                   (order_no, user_id, session_key, email, name, phone, country, state, city, zip,
                    address, payment_method, payment_name, subtotal, discount, shipping, total,
                    coupon_code, status, status_index, tracking_no)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '已下单', 0, '')""",
                (
                    order_no, user_id, session.get("cart_token", ""),
                    data["email"], data["name"], data["phone"], data["country"], data["state"],
                    data["city"], data["zip"], data["address"], payment, PAY_NAMES[payment],
                    summary["subtotal"], summary["discount"], 0.0, summary["total"],
                    summary["coupon_code"] or "",
                ),
            )
            order_id = cur.lastrowid
            for it in summary["items"]:
                conn.execute(
                    """INSERT INTO order_items(order_id, product_id, name, variant, price, qty, img)
                       VALUES (?, ?, ?, ?, ?, ?, ?)""",
                    (order_id, it["product_id"], it["name"], it["variant"], it["price"], it["qty"], it["img"]),
                )
                conn.execute(
                    "UPDATE products SET stock = MAX(0, stock - ?) WHERE id = ?",
                    (it["qty"], it["product_id"]),
                )
                if it["product_id"] == 1:
                    conn.execute(
                        """UPDATE product_variants SET stock = MAX(0, stock - ?)
                           WHERE product_id = 1 AND label = ?""",
                        (it["qty"], it["variant"]),
                    )
            if summary["coupon"]:
                conn.execute(
                    "UPDATE coupons SET used_count = used_count + 1 WHERE code = ?",
                    (summary["coupon"]["code"],),
                )
            conn.execute("DELETE FROM cart_items WHERE cart_id = ?", (cart["id"],))
            conn.execute("UPDATE carts SET coupon_code = '' WHERE id = ?", (cart["id"],))
    except Exception:
        raise

    row = conn.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
    order = order_public(conn, row)
    order["tracking_no"] = tracking_no
    return order


def list_orders(conn, user_id: int) -> list[dict]:
    rows = conn.execute(
        "SELECT * FROM orders WHERE user_id = ? ORDER BY id DESC", (user_id,)
    ).fetchall()
    return [order_public(conn, r) for r in rows]


def create_return(conn, user_id: int, payload: dict) -> dict:
    order_no = str(payload.get("order_no", "")).strip()
    rtype = str(payload.get("type", "")).strip()
    reason = str(payload.get("reason", "")).strip()
    if rtype not in RETURN_TYPES:
        raise ValueError("申请类型无效")
    if len(reason) < 4:
        raise ValueError("请填写不少于 4 个字的申请原因")
    order = conn.execute(
        "SELECT * FROM orders WHERE order_no = ? AND user_id = ?", (order_no, user_id)
    ).fetchone()
    if not order:
        raise ValueError("订单不存在或不属于当前账户")
    return_no = "RT" + date.today().strftime("%Y%m%d") + "-" + uuid.uuid4().hex[:4].upper()
    conn.execute(
        "INSERT INTO returns(return_no, user_id, order_id, type, reason) VALUES (?, ?, ?, ?, ?)",
        (return_no, user_id, order["id"], rtype, reason),
    )
    conn.commit()
    row = conn.execute("SELECT * FROM returns WHERE return_no = ?", (return_no,)).fetchone()
    return serialize_return(conn, row)


def serialize_return(conn, row) -> dict:
    r = dict(row)
    order = conn.execute("SELECT order_no FROM orders WHERE id = ?", (r["order_id"],)).fetchone()
    r["order_no"] = order["order_no"] if order else ""
    r["date"] = r.get("created_at", "")
    return r


def list_returns(conn, user_id: int) -> list[dict]:
    rows = conn.execute(
        """SELECT r.*, o.order_no FROM returns r JOIN orders o ON o.id = r.order_id
           WHERE r.user_id = ? ORDER BY r.id DESC""",
        (user_id,),
    ).fetchall()
    return [dict(r) for r in rows]


def get_address(conn, user_id: int) -> dict:
    row = conn.execute("SELECT * FROM addresses WHERE user_id = ?", (user_id,)).fetchone()
    if row:
        d = dict(row)
        return {
            "fName": d["name"], "fPhone": d["phone"], "fEmail": d["email"],
            "fCountry": d["country"], "fState": d["state"], "fCity": d["city"],
            "fZip": d["zip"], "fAddr": d["address"],
        }
    user = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    return {
        "fName": user["name"] if user else "", "fPhone": "", "fEmail": user["email"] if user else "",
        "fCountry": "美国", "fState": "", "fCity": "", "fZip": "", "fAddr": "",
    }


def save_address(conn, user_id: int, payload: dict) -> dict:
    mapping = {
        "fName": "name", "fPhone": "phone", "fEmail": "email", "fCountry": "country",
        "fState": "state", "fCity": "city", "fZip": "zip", "fAddr": "address",
    }
    values = {k: str(payload.get(k, "")).strip() for k in mapping}
    for k in ("fName", "fPhone", "fEmail", "fState", "fCity", "fZip", "fAddr"):
        if not values[k]:
            raise ValueError("请填写完整的地址信息")
    if not re.match(r"^[^\s@]+@[^\s@]+\.[^\s@]+$", values["fEmail"]):
        raise ValueError("邮箱格式不正确")
    if not re.match(r"^[+\d][\d\s-]{6,}$", values["fPhone"]):
        raise ValueError("电话格式不正确")
    if values["fCountry"] not in ("美国", "加拿大"):
        values["fCountry"] = "美国"
    conn.execute(
        """INSERT INTO addresses(user_id, name, phone, email, country, state, city, zip, address, updated_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
           ON CONFLICT(user_id) DO UPDATE SET
             name=excluded.name, phone=excluded.phone, email=excluded.email,
             country=excluded.country, state=excluded.state, city=excluded.city,
             zip=excluded.zip, address=excluded.address, updated_at=CURRENT_TIMESTAMP""",
        (
            user_id, values["fName"], values["fPhone"], values["fEmail"], values["fCountry"],
            values["fState"], values["fCity"], values["fZip"], values["fAddr"],
        ),
    )
    conn.commit()
    return get_address(conn, user_id)


def get_prefs(conn, user_id: int | None) -> dict:
    if user_id:
        row = conn.execute("SELECT * FROM user_prefs WHERE user_id = ?", (user_id,)).fetchone()
        if row:
            return {
                "privacy_mode": bool(row["privacy_mode"]),
                "pay_pref": row["pay_pref"],
                "cookie_choice": row["cookie_choice"],
                "lang": row["lang"],
            }
    return {
        "privacy_mode": bool(session.get("privacy_mode", True)),
        "pay_pref": session.get("pay_pref", "paypal"),
        "cookie_choice": session.get("cookie_choice", ""),
        "lang": session.get("lang", "zh"),
    }


def save_prefs(conn, user_id: int | None, updates: dict) -> dict:
    prefs = get_prefs(conn, user_id)
    for key in ("privacy_mode", "pay_pref", "cookie_choice", "lang"):
        if key in updates:
            prefs[key] = updates[key]
    if user_id:
        conn.execute(
            """INSERT INTO user_prefs(user_id, privacy_mode, pay_pref, cookie_choice, lang, updated_at)
               VALUES (?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
               ON CONFLICT(user_id) DO UPDATE SET
                 privacy_mode=excluded.privacy_mode, pay_pref=excluded.pay_pref,
                 cookie_choice=excluded.cookie_choice, lang=excluded.lang,
                 updated_at=CURRENT_TIMESTAMP""",
            (
                user_id, 1 if prefs["privacy_mode"] else 0, prefs["pay_pref"],
                prefs["cookie_choice"], prefs["lang"],
            ),
        )
        conn.commit()
    session["privacy_mode"] = bool(prefs["privacy_mode"])
    session["pay_pref"] = prefs["pay_pref"]
    session["cookie_choice"] = prefs["cookie_choice"]
    session["lang"] = prefs["lang"]
    return prefs


def get_subscription(conn, email: str | None) -> dict | None:
    if not email:
        return None
    row = conn.execute(
        "SELECT * FROM subscriptions WHERE email = ? AND active = 1", (email.lower(),)
    ).fetchone()
    return dict(row) if row else None


def subscribe(conn, email: str, user_id: int | None = None) -> dict:
    email = (email or "").strip().lower()
    if not re.match(r"^[^\s@]+@[^\s@]+\.[^\s@]+$", email):
        raise ValueError("请输入有效的邮箱地址，例如 name@example.com")
    conn.execute(
        """INSERT INTO subscriptions(email, user_id, active) VALUES (?, ?, 1)
           ON CONFLICT(email) DO UPDATE SET active = 1, user_id = COALESCE(excluded.user_id, subscriptions.user_id)""",
        (email, user_id),
    )
    conn.commit()
    return dict(conn.execute("SELECT * FROM subscriptions WHERE email = ?", (email,)).fetchone())


def unsubscribe(conn, email: str | None) -> None:
    if email:
        conn.execute("UPDATE subscriptions SET active = 0 WHERE email = ?", (email.lower(),))
        conn.commit()
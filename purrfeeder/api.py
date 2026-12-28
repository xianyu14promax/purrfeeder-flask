from __future__ import annotations

import json

from flask import Blueprint, g, jsonify, request, session

from .db import get_db
from .services import (
    add_cart_item,
    apply_coupon,
    cart_summary,
    create_order,
    create_return,
    get_address,
    get_prefs,
    get_product,
    get_subscription,
    list_orders,
    list_products,
    list_returns,
    remove_cart_item,
    save_address,
    save_prefs,
    subscribe,
    unsubscribe,
    update_cart_item,
)

bp = Blueprint("api", __name__, url_prefix="/api")


def _payload() -> dict:
    return request.get_json(silent=True) or {}


def _error(message: str, status: int = 400):
    return jsonify({"ok": False, "error": message}), status


def _uid() -> int | None:
    return session.get("user_id")


def _current_user(conn):
    uid = _uid()
    if not uid:
        return None
    return conn.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()


@bp.get("/health")
def health():
    return jsonify({"ok": True, "service": "purrfeeder"})


# ---------------------------------------------------------------------------
# Products
# ---------------------------------------------------------------------------

@bp.get("/products")
def products():
    conn = get_db()
    category = request.args.get("cat") or request.args.get("category") or "main"
    if category not in ("main", "parts", "consumables"):
        category = "main"
    try:
        page = int(request.args.get("page", 1))
    except ValueError:
        page = 1
    result = list_products(
        conn,
        category=category,
        pet=request.args.get("pet", "全部"),
        multi=request.args.get("multi", "全部"),
        cap=request.args.get("cap", "全部"),
        sort=request.args.get("sort", "sales"),
        order=request.args.get("order", "desc"),
        q=request.args.get("q", ""),
        page=page,
        per_page=5,
        lang=getattr(g, "lang", "zh"),
    )
    return jsonify({"ok": True, **result, "filters": {
        "category": category,
        "pet": request.args.get("pet", "全部"),
        "multi": request.args.get("multi", "全部"),
        "cap": request.args.get("cap", "全部"),
        "sort": request.args.get("sort", "sales"),
        "order": request.args.get("order", "desc"),
        "q": request.args.get("q", ""),
    }})


@bp.get("/products/<int:product_id>")
def product_detail(product_id: int):
    conn = get_db()
    product = get_product(conn, product_id, getattr(g, "lang", "zh"))
    if not product:
        return _error("商品不存在", 404)
    return jsonify({"ok": True, "product": product})


# ---------------------------------------------------------------------------
# Cart
# ---------------------------------------------------------------------------

@bp.get("/cart")
def cart_get():
    return jsonify({"ok": True, "cart": cart_summary(get_db())})


@bp.post("/cart/items")
def cart_add():
    data = _payload()
    conn = get_db()
    try:
        product_id = int(data.get("product_id") or data.get("id"))
    except (TypeError, ValueError):
        return _error("商品参数无效")
    try:
        summary = add_cart_item(
            conn,
            product_id,
            str(data.get("variant", "")),
            data.get("qty", 1),
        )
    except ValueError as exc:
        return _error(str(exc))
    return jsonify({"ok": True, "cart": summary})


@bp.patch("/cart/items/<int:item_id>")
def cart_update(item_id: int):
    data = _payload()
    conn = get_db()
    try:
        summary = update_cart_item(conn, item_id, data.get("qty"))
    except ValueError as exc:
        return _error(str(exc))
    return jsonify({"ok": True, "cart": summary})


@bp.delete("/cart/items/<int:item_id>")
def cart_delete(item_id: int):
    summary = remove_cart_item(get_db(), item_id)
    return jsonify({"ok": True, "cart": summary})


@bp.post("/cart/coupon")
def cart_coupon():
    data = _payload()
    conn = get_db()
    try:
        summary, message = apply_coupon(conn, str(data.get("code", "")))
    except ValueError as exc:
        return _error(str(exc))
    return jsonify({"ok": True, "cart": summary, "message": message})


@bp.delete("/cart/coupon")
def cart_coupon_delete():
    conn = get_db()
    summary, message = apply_coupon(conn, "")
    return jsonify({"ok": True, "cart": summary, "message": message})


# ---------------------------------------------------------------------------
# Orders / returns / profile
# ---------------------------------------------------------------------------

@bp.post("/orders")
def orders_create():
    data = _payload()
    conn = get_db()
    address = data.get("address") if isinstance(data.get("address"), dict) else {}
    payload = {**address, **{k: v for k, v in data.items() if k != "address"}}
    # The cart page sends fName/fPhone/... (matching the address book form),
    # while create_order() uses the database column names.
    alias = {
        "name": "fName", "phone": "fPhone", "email": "fEmail", "country": "fCountry",
        "state": "fState", "city": "fCity", "zip": "fZip", "address": "fAddr",
    }
    for key, form_key in alias.items():
        if not payload.get(key) and payload.get(form_key) is not None:
            payload[key] = payload.get(form_key)
    try:
        order = create_order(conn, payload, _uid())
    except ValueError as exc:
        return _error(str(exc))
    # 登录用户顺手保存收货地址，下次结算自动带出
    if _uid():
        try:
            save_address(conn, _uid(), {
                "fName": payload.get("name", ""), "fPhone": payload.get("phone", ""),
                "fEmail": payload.get("email", ""), "fCountry": payload.get("country", "美国"),
                "fState": payload.get("state", ""), "fCity": payload.get("city", ""),
                "fZip": payload.get("zip", ""), "fAddr": payload.get("address", ""),
            })
        except ValueError:
            pass
    return jsonify({"ok": True, "order": order, "cart": cart_summary(conn)}), 201


@bp.get("/orders")
def orders_list():
    conn = get_db()
    user = _current_user(conn)
    if not user:
        return _error("请先登录", 401)
    return jsonify({"ok": True, "orders": list_orders(conn, user["id"])})


@bp.get("/returns")
def returns_list():
    conn = get_db()
    user = _current_user(conn)
    if not user:
        return _error("请先登录", 401)
    return jsonify({"ok": True, "returns": list_returns(conn, user["id"])})


@bp.post("/returns")
def returns_create():
    conn = get_db()
    user = _current_user(conn)
    if not user:
        return _error("请先登录", 401)
    try:
        item = create_return(conn, user["id"], _payload())
    except ValueError as exc:
        return _error(str(exc))
    return jsonify({"ok": True, "return": item}), 201


@bp.get("/profile")
def profile_get():
    conn = get_db()
    user = _current_user(conn)
    if not user:
        return _error("请先登录", 401)
    return jsonify({
        "ok": True,
        "address": get_address(conn, user["id"]),
        "prefs": get_prefs(conn, user["id"]),
    })


@bp.put("/profile")
def profile_save():
    conn = get_db()
    user = _current_user(conn)
    if not user:
        return _error("请先登录", 401)
    data = _payload()
    try:
        address = save_address(conn, user["id"], data)
    except ValueError as exc:
        return _error(str(exc))
    pay_pref = data.get("pay_pref")
    prefs = get_prefs(conn, user["id"])
    if pay_pref in ("paypal", "stripe", "apple"):
        prefs = save_prefs(conn, user["id"], {"pay_pref": pay_pref})
    return jsonify({"ok": True, "address": address, "prefs": prefs})


# ---------------------------------------------------------------------------
# Newsletter / preferences / tracking
# ---------------------------------------------------------------------------

@bp.get("/newsletter")
def newsletter_get():
    conn = get_db()
    user = _current_user(conn)
    email = user["email"] if user else request.args.get("email", "")
    return jsonify({"ok": True, "subscription": get_subscription(conn, email)})


@bp.post("/newsletter")
def newsletter_subscribe():
    conn = get_db()
    user = _current_user(conn)
    data = _payload()
    email = str(data.get("email") or (user["email"] if user else "")).strip()
    try:
        sub = subscribe(conn, email, user["id"] if user else None)
    except ValueError as exc:
        return _error(str(exc))
    return jsonify({"ok": True, "subscription": sub}), 201


@bp.delete("/newsletter")
def newsletter_unsubscribe():
    conn = get_db()
    user = _current_user(conn)
    data = _payload()
    email = str(data.get("email") or (user["email"] if user else "")).strip()
    if not email:
        return _error("缺少邮箱")
    unsubscribe(conn, email)
    return jsonify({"ok": True})


@bp.get("/preferences")
def preferences_get():
    conn = get_db()
    return jsonify({"ok": True, "prefs": get_prefs(conn, _uid())})


@bp.put("/preferences")
@bp.post("/preferences")
def preferences_save():
    conn = get_db()
    data = _payload()
    updates = {}
    if "privacy_mode" in data:
        updates["privacy_mode"] = bool(data["privacy_mode"])
    if data.get("cookie_choice") in ("all", "essential", ""):
        updates["cookie_choice"] = data["cookie_choice"]
    if data.get("pay_pref") in ("paypal", "stripe", "apple"):
        updates["pay_pref"] = data["pay_pref"]
    if data.get("lang") in ("zh", "en"):
        updates["lang"] = data["lang"]
    prefs = save_prefs(conn, _uid(), updates)
    return jsonify({"ok": True, "prefs": prefs})


@bp.post("/track")
def track_event():
    data = _payload()
    event = str(data.get("event", "")).strip()[:80]
    if not event:
        return jsonify({"ok": False}), 400
    params = data.get("params") or {k: v for k, v in data.items() if k != "event"}
    try:
        payload = json.dumps(params, ensure_ascii=False)[:4000]
    except Exception:
        payload = "{}"
    conn = get_db()
    conn.execute("INSERT INTO events(event, payload) VALUES (?, ?)", (event, payload))
    conn.commit()
    return jsonify({"ok": True})
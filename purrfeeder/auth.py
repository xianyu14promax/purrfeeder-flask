from __future__ import annotations

import re

from flask import Blueprint, jsonify, request, session
from werkzeug.security import check_password_hash, generate_password_hash

from .db import get_db
from .services import (
    cart_summary,
    claim_guest_orders,
    get_prefs,
    get_subscription,
    merge_carts_on_login,
)

bp = Blueprint("auth", __name__, url_prefix="/api/auth")


def _payload() -> dict:
    return request.get_json(silent=True) or request.form.to_dict()


def _public_user(user) -> dict:
    return {
        "id": user["id"],
        "username": user["username"],
        "name": user["name"],
        "email": user["email"],
        "is_admin": bool(user["is_admin"]),
    }


def _complete_login(conn, user) -> dict:
    session["user_id"] = user["id"]
    session.permanent = True
    merge_carts_on_login(conn, user["id"])
    claim_guest_orders(conn, user)
    return {
        "ok": True,
        "user": _public_user(user),
        "cart": cart_summary(conn),
        "prefs": get_prefs(conn, user["id"]),
        "subscription": get_subscription(conn, user["email"]),
    }


@bp.post("/login")
def login():
    data = _payload()
    account = str(data.get("account", "")).strip()
    password = str(data.get("password", ""))
    if not account or not password:
        return jsonify({"ok": False, "error": "请输入账号和密码"}), 400
    conn = get_db()
    user = conn.execute(
        "SELECT * FROM users WHERE username = ? OR lower(email) = lower(?)",
        (account, account),
    ).fetchone()
    if not user or not check_password_hash(user["password_hash"], password):
        return jsonify({"ok": False, "error": "账号或者密码不正确"}), 401
    return jsonify(_complete_login(conn, user))


@bp.post("/register")
def register():
    data = _payload()
    name = str(data.get("name", "")).strip()
    email = str(data.get("email", "")).strip().lower()
    password = str(data.get("password", ""))
    if not name:
        return jsonify({"ok": False, "error": "请填写昵称"}), 400
    if not re.match(r"^[^\s@]+@[^\s@]+\.[^\s@]+$", email):
        return jsonify({"ok": False, "error": "请输入有效的邮箱地址"}), 400
    if len(password) < 6:
        return jsonify({"ok": False, "error": "密码至少 6 位"}), 400
    conn = get_db()
    if conn.execute("SELECT 1 FROM users WHERE lower(email) = lower(?)", (email,)).fetchone():
        return jsonify({"ok": False, "error": "该邮箱已注册，请直接登录"}), 409
    base = re.sub(r"[^a-zA-Z0-9_]", "", email.split("@")[0]) or "user"
    username = base
    i = 1
    while conn.execute("SELECT 1 FROM users WHERE username = ?", (username,)).fetchone():
        i += 1
        username = f"{base}{i}"
    cur = conn.execute(
        "INSERT INTO users(username, name, email, password_hash) VALUES (?, ?, ?, ?)",
        (username, name, email, generate_password_hash(password)),
    )
    conn.commit()
    user = conn.execute("SELECT * FROM users WHERE id = ?", (cur.lastrowid,)).fetchone()
    return jsonify(_complete_login(conn, user)), 201


@bp.post("/logout")
def logout():
    session.pop("user_id", None)
    session.pop("cart_token", None)
    return jsonify({"ok": True})


@bp.get("/me")
def me():
    conn = get_db()
    uid = session.get("user_id")
    if not uid:
        return jsonify({"ok": True, "user": None, "cart": cart_summary(conn), "prefs": get_prefs(conn, None)})
    user = conn.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()
    if not user:
        session.pop("user_id", None)
        return jsonify({"ok": True, "user": None, "cart": cart_summary(conn), "prefs": get_prefs(conn, None)})
    return jsonify({
        "ok": True,
        "user": _public_user(user),
        "cart": cart_summary(conn),
        "prefs": get_prefs(conn, user["id"]),
        "subscription": get_subscription(conn, user["email"]),
    })


@bp.post("/forgot")
def forgot():
    data = _payload()
    account = str(data.get("account", "")).strip()
    if not account:
        return jsonify({"ok": False, "error": "请输入要找回的账号或邮箱"}), 400
    conn = get_db()
    user = conn.execute(
        "SELECT id FROM users WHERE username = ? OR lower(email) = lower(?)",
        (account, account),
    ).fetchone()
    if not user:
        return jsonify({"ok": False, "error": "没有找到这个账号，请检查后重试"}), 404
    return jsonify({
        "ok": True,
        "message": "演示环境未接入邮件服务：请直接使用演示账号 admin / 123456，或用注册时填写的密码登录。",
    })
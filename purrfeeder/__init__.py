from __future__ import annotations

import os
from pathlib import Path

from flask import Flask, g, jsonify, render_template, request, session

from .db import init_app as init_db_app, init_db
from .i18n import get_text

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DB = BASE_DIR / "data" / "purrfeeder.db"


def create_app(test_config: dict | None = None) -> Flask:
    app = Flask(
        __name__,
        template_folder=str(BASE_DIR / "templates"),
        static_folder=str(BASE_DIR / "static"),
        static_url_path="/static",
    )
    app.config.update(
        SECRET_KEY=os.environ.get("PURRFEEDER_SECRET", "purrfeeder-dev-secret-change-me"),
        DATABASE=os.environ.get("PURRFEEDER_DATABASE", str(DEFAULT_DB)),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        PERMANENT_SESSION_LIFETIME=60 * 60 * 24 * 7,
        JSON_AS_ASCII=False,
        MAX_CONTENT_LENGTH=2 * 1024 * 1024,
    )
    if test_config:
        app.config.update(test_config)

    Path(app.config["DATABASE"]).parent.mkdir(parents=True, exist_ok=True)
    init_db_app(app)
    with app.app_context():
        init_db()

    @app.before_request
    def load_request_context():
        arg_lang = request.args.get("lang")
        cookie_lang = request.cookies.get("lang")
        lang = arg_lang if arg_lang in ("zh", "en") else (
            cookie_lang if cookie_lang in ("zh", "en") else session.get("lang", "zh")
        )
        if lang not in ("zh", "en"):
            lang = "zh"
        if arg_lang in ("zh", "en"):
            session["lang"] = arg_lang
        g.lang = lang
        uid = session.get("user_id")
        if uid:
            from .db import get_db

            g.user_row = get_db().execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()
        else:
            g.user_row = None

    @app.after_request
    def set_lang_cookie(resp):
        if request.path.startswith("/static/"):
            return resp
        lang = getattr(g, "lang", None)
        if lang in ("zh", "en") and request.cookies.get("lang") != lang:
            resp.set_cookie("lang", lang, max_age=60 * 60 * 24 * 30, samesite="Lax")
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        return resp

    @app.context_processor
    def inject_globals():
        lang = getattr(g, "lang", "zh")
        return {"lang": lang, "t": get_text(lang)}

    from .api import bp as api_bp
    from .auth import bp as auth_bp
    from .views import bp as views_bp

    app.register_blueprint(views_bp)
    app.register_blueprint(api_bp)
    app.register_blueprint(auth_bp)

    @app.errorhandler(404)
    def not_found(error):
        if request.path.startswith("/api/"):
            return jsonify({"ok": False, "error": "接口不存在"}), 404
        return render_template("error.html", code=404, message="页面不存在"), 404

    @app.errorhandler(500)
    def server_error(error):
        if request.path.startswith("/api/"):
            return jsonify({"ok": False, "error": "服务器内部错误"}), 500
        return render_template("error.html", code=500, message="服务器开小差了，请稍后再试"), 500

    return app
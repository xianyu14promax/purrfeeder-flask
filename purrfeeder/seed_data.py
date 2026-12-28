"""Seed data for the PurrFeeder dynamic site.

Product ids and attributes match the original static site so the front-end
catalogue, filters and pricing stay consistent with the course deliverable.
"""
from __future__ import annotations

from werkzeug.security import generate_password_hash

CATEGORIES = [
    ("main", "喂食器主机", "Smart Feeders", 1),
    ("parts", "配件", "Accessories", 2),
    ("consumables", "耗材", "Food & Consumables", 3),
]

# (id, cat, name, name_en, price, origin_price, img, sales, newest, pet, multi, cap, tag, description)
_RAW_PRODUCTS = [
    (1, "main", "PurrFeeder 智能宠物喂食器", "PurrFeeder Smart Pet Feeder", 89, 109, "images/product_1.png", 3200, 3, "通用", "多宠", "5L 以上", "热销 No.1 · 早鸟价", "AI 识别每只宠物，远程记录进食量；5L 双重密封粮仓、静音电机与防卡粮结构。"),
    (2, "main", "PurrFeeder 智能喂食器 静音款", "PurrFeeder Silent Smart Feeder", 109, None, "images/product_1_silent.jpg", 2800, 5, "通用", "多宠", "3-5L", "", "低噪电机与吸音结构，运行声音低于 35 分贝，适合放在卧室。"),
    (3, "main", "PurrFeeder 智能喂食器 猫用款", "PurrFeeder Cat Smart Feeder", 99, None, "images/product_1_cat.jpg", 2500, 2, "猫", "单宠", "3L 以下", "", "小份量定时出粮，猫耳造型与防抢食单碗设计，适合单猫家庭。"),
    (4, "main", "PurrFeeder 智能喂食器 犬用款", "PurrFeeder Dog Smart Feeder", 119, None, "images/product_1_dog.jpg", 2100, 4, "狗", "单宠", "3-5L", "", "加大出粮口与宽体双碗，适合中型犬和进食速度快的狗狗。"),
    (5, "main", "PurrFeeder 智能喂食器 大容量款", "PurrFeeder Large Capacity Feeder", 129, None, "images/product_1_large.jpg", 1800, 1, "通用", "多宠", "5L 以上", "", "加高粮仓与更大储量，多宠家庭或长时间外出更省心。"),
    (6, "main", "智能自动猫狗喂食器 迷你版", "Mini Automatic Pet Feeder", 79, None, "images/product_1_cat.jpg", 1700, 6, "猫", "单宠", "3L 以下", "", "紧凑机身，小户型友好，适合单只猫或小型犬。"),
    (7, "main", "智能自动猫狗喂食器 Pro", "Automatic Pet Feeder Pro", 149, None, "images/product_1_large.jpg", 1600, 7, "通用", "多宠", "5L 以上", "", "大容量与双碗配置，支持多只宠物分餐。"),
    (8, "main", "智能自动猫狗喂食器 双碗版", "Automatic Pet Feeder Twin Bowl", 139, None, "images/product_1_dog.jpg", 1500, 8, "狗", "多宠", "5L 以上", "", "不锈钢双碗设计，减少抢食，适合两只宠物同时进食。"),
    (9, "main", "智能自动猫狗喂食器 轻量版", "Lightweight Automatic Pet Feeder", 89, None, "images/product_1_silent.jpg", 1400, 9, "猫", "单宠", "3-5L", "", "轻巧机身与静音出粮，搬家或旅行携带更方便。"),
    (10, "main", "智能自动猫狗喂食器 尊享版", "Automatic Pet Feeder Premium", 169, None, "images/product_1_large.jpg", 1300, 10, "通用", "多宠", "5L 以上", "", "旗舰配置，带称重记录、远程补喂与多重密封。"),
    (11, "main", "智能自动猫狗喂食器 基础版", "Automatic Pet Feeder Basic", 69, None, "images/product_1_dog.jpg", 1200, 11, "狗", "单宠", "3L 以下", "", "基础定时定量，操作简单，首次使用智能喂食器的入门选择。"),
    (12, "main", "智能自动猫狗喂食器 升级版", "Automatic Pet Feeder Plus", 109, None, "images/product_1_silent.jpg", 1100, 12, "通用", "多宠", "3-5L", "", "升级防潮粮仓与静音电机，兼顾单宠和多宠家庭。"),
    (13, "main", "智能自动猫狗喂食器 小型犬款", "Small Dog Automatic Feeder", 89, None, "images/product_1_dog.jpg", 1000, 13, "狗", "单宠", "3-5L", "", "小颗粒出粮口，适合小型犬和幼犬。"),
    (14, "main", "智能自动猫狗喂食器 双猫款", "Twin Cat Automatic Feeder", 149, None, "images/product_1_cat.jpg", 900, 14, "猫", "多宠", "5L 以上", "", "双猫分碗与独立定量，解决抢食和偷吃问题。"),
    (15, "main", "智能自动猫狗喂食器 入门款", "Entry-level Automatic Pet Feeder", 59, None, "images/product_1_cat.jpg", 800, 15, "通用", "单宠", "3L 以下", "", "入门价位，支持定时定量出粮，适合预算有限的新手。"),
    (16, "parts", "不锈钢双碗配件", "Stainless Steel Twin Bowl", 29, None, "images/product_2.png", 2600, 4, "通用", "多宠", "3L 以下", "多宠必备", "304 不锈钢双碗，可替换原装食盆，多宠分碗不抢食。"),
    (17, "parts", "陶瓷慢食碗", "Ceramic Slow Feeder Bowl", 19, None, "images/product_3.png", 2300, 8, "狗", "单宠", "3L 以下", "慢食护胃", "陶瓷慢食凸点设计，延长进食时间，减少狼吞虎咽。"),
    (18, "parts", "喂食器量杯勺", "Measuring Scoop", 9, None, "images/acc-scoop.png", 2100, 2, "通用", "单宠", "3L 以下", "", "精准取粮量勺，转换粮仓或日常补粮都不脏手。"),
    (19, "parts", "防潮干燥储粮桶", "Sealed Food Storage Bin", 19, None, "images/acc-bin.png", 1900, 6, "通用", "多宠", "3L 以下", "", "密封防潮储粮桶，搭配干燥剂保持粮食新鲜。"),
    (20, "parts", "清洁刷与量勺套装", "Cleaning Brush & Scoop Kit", 15, None, "images/product_4.png", 1500, 11, "通用", "单宠", "3L 以下", "", "拆洗喂食器的专用清洁刷与量勺套装。"),
    (21, "parts", "304 不锈钢食碗", "304 Stainless Steel Bowl", 12, None, "images/acc-bowl.png", 1300, 13, "猫", "单宠", "3L 以下", "", "食品级 304 不锈钢单碗，易清洗、不易滋生细菌。"),
    (22, "parts", "不锈钢双碗替换装", "Replacement Twin Bowl Set", 25, None, "images/product_2.png", 1100, 15, "通用", "多宠", "3L 以下", "", "双碗替换装，旧碗老化或想换新时直接替换。"),
    (23, "parts", "陶瓷碗替换装", "Replacement Ceramic Bowl", 15, None, "images/product_3.png", 900, 17, "狗", "多宠", "3L 以下", "", "陶瓷食盆替换装，重量更稳，不易被推动。"),
    (24, "consumables", "无谷全价猫粮 2kg", "Grain-free Cat Food 2kg", 39, None, "images/product_5.png", 3400, 5, "猫", "单宠", "3L 以下", "日常口粮", "无谷配方全价猫粮，颗粒大小适合搭配自动喂食器。"),
    (25, "consumables", "冻干混合狗粮 5kg", "Freeze-dried Dog Food 5kg", 55, None, "images/product_5.png", 2900, 9, "狗", "多宠", "5L 以上", "", "冻干搭配干粮，适口性好，大包装适合多狗家庭。"),
    (26, "consumables", "幼猫营养粮 1.5kg", "Kitten Nutrition Food 1.5kg", 24, None, "images/product_3.png", 2400, 12, "猫", "单宠", "3L 以下", "", "幼猫成长配方，小颗粒易咀嚼，营养均衡。"),
    (27, "consumables", "成犬低敏粮 3kg", "Adult Dog Hypoallergenic Food 3kg", 45, None, "images/product_5.png", 2000, 14, "狗", "多宠", "3-5L", "", "成犬低敏配方，减少常见过敏原，适合肠胃敏感的狗狗。"),
    (28, "consumables", "猫零食冻干 500g", "Freeze-dried Cat Treats 500g", 16, None, "images/product_5.png", 1700, 16, "猫", "多宠", "3L 以下", "", "纯肉冻干零食，可作训练奖励或拌粮增味。"),
    (29, "consumables", "犬用全价粮 1.5kg", "Complete Dog Food 1.5kg", 19, None, "images/product_3.png", 1400, 18, "狗", "单宠", "3L 以下", "", "犬用全价干粮，小包装方便尝试和日常搭配。"),
]


def build_products():
    products = []
    for (pid, cat, name, name_en, price, origin, img, sales, newest, pet, multi, cap, tag, desc) in _RAW_PRODUCTS:
        rating = 4.9 if pid == 1 else round(4.7 + (pid % 3) * 0.1, 1)
        badge = "早鸟价" if pid == 1 else ""
        featured = 1 if pid in (1, 16, 17, 24) else 0
        addon = 1 if pid in (16, 18, 19) else 0
        products.append({
            "id": pid, "category": cat, "name": name, "name_en": name_en,
            "price": float(price), "origin_price": origin, "img": img,
            "sales": sales, "newest": newest, "pet": pet, "multi": multi, "cap": cap,
            "rating": rating, "badge": badge, "tag": tag, "description": desc,
            "stock": 120 if pid == 1 else 100, "is_featured": featured, "is_addon": addon,
        })
    return products


PRODUCT_IMAGES = [
    (1, "images/detail-hero.png", "PurrFeeder 智能宠物喂食器场景图", 1),
    (1, "images/image@1x (9).png", "PurrFeeder 智能宠物喂食器近景图", 2),
    (1, "images/detail-demo.png", "防卡粮慢动作演示", 3),
]

PRODUCT_1_VARIANTS = [
    # color, size, label, sku, price, stock, default
    ("深青绿", "3L", "深青绿 · 3L", "PF-01-GREEN-3L", 89.0, 120, 1),
    ("深青绿", "6L", "深青绿 · 6L", "PF-01-GREEN-6L", 89.0, 80, 0),
    ("白色", "3L", "白色 · 3L", "PF-01-WHITE-3L", 89.0, 60, 0),
    ("白色", "6L", "白色 · 6L", "PF-01-WHITE-6L", 89.0, 45, 0),
]

PRODUCT_1_REVIEWS = [
    ("陈小姐", "陈", "三只英短 · 上海", 4.9, "三只猫一直不知道谁吃得多，装了两周终于抓到元凶——橘猫每天偷偷加餐两次。现在按体重分配，胖的那只已经瘦了 0.4kg。", "已购 3L 深青绿", 1),
    ("林先生", "林", "两只布偶 · 厦门", 4.8, "出差一周最放心这台。每天手机上看谁吃了、吃了几克，粮快没了会提醒，回来猫一点没瘦，碗里也没结块。", "已购 6L 白色", 0),
    ("周女士", "周", "一只缅因 · 杭州", 4.9, "密封做得很扎实，以前粮放半个月就有味道，现在一个月还是脆的。出粮声音很小，半夜不会被吵醒。", "已购 3L 白色", 0),
]

CATEGORY_REVIEW_TEXT = {
    "main": [
        "定时出粮很准，设置也简单，家里宠物很快就适应了。",
        "用了一周，粮仓密封不错，没出现卡粮，App 提醒也及时。",
    ],
    "parts": [
        "配件做工扎实，装到喂食器上很稳，清洗也方便。",
        "尺寸刚好匹配，换洗方便，多备一个很实用。",
    ],
    "consumables": [
        "颗粒大小适合喂食器，适口性不错，包装也没有受潮。",
        "回购第二次了，日期新鲜，家里的宠物爱吃。",
    ],
}

COUPONS = [
    ("PURR10", "percent", 10, "PURR10（9 折）", 0, 1, 0, 0),
    ("WELCOME", "fixed", 20, "WELCOME（立减 $20）", 0, 1, 0, 0),
]


def seed_database(db) -> None:
    """Insert seed data into an empty database connection."""
    if db.execute("SELECT COUNT(*) AS n FROM products").fetchone()["n"]:
        return

    db.executemany(
        "INSERT INTO categories(slug, name, name_en, sort_order) VALUES (?, ?, ?, ?)",
        CATEGORIES,
    )
    products = build_products()
    db.executemany(
        """INSERT INTO products
           (id, category, name, name_en, price, origin_price, img, sales, newest,
            pet, multi, cap, rating, badge, tag, description, stock, is_featured, is_addon)
           VALUES (:id, :category, :name, :name_en, :price, :origin_price, :img, :sales, :newest,
                   :pet, :multi, :cap, :rating, :badge, :tag, :description, :stock, :is_featured, :is_addon)""",
        products,
    )

    image_rows = list(PRODUCT_IMAGES)
    for p in products:
        if p["id"] != 1:
            image_rows.append((p["id"], p["img"], p["name"], 1))
    db.executemany(
        "INSERT INTO product_images(product_id, url, alt, sort_order) VALUES (?, ?, ?, ?)",
        image_rows,
    )

    variant_rows = []
    for p in products:
        if p["id"] == 1:
            for color, size, label, sku, price, stock, is_default in PRODUCT_1_VARIANTS:
                variant_rows.append((1, color, size, label, sku, price, stock, is_default))
        else:
            variant_rows.append((p["id"], "", "", "", f"PF-{p['id']:03d}", p["price"], p["stock"], 1))
    db.executemany(
        """INSERT INTO product_variants(product_id, color, size, label, sku, price, stock, is_default)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        variant_rows,
    )

    review_rows = []
    for author, avatar, location, rating, text, variant_label, featured in PRODUCT_1_REVIEWS:
        review_rows.append((1, author, avatar, location, rating, text, variant_label, featured))
    for p in products:
        if p["id"] == 1:
            continue
        texts = CATEGORY_REVIEW_TEXT[p["category"]]
        authors = [("王女士", "王", "加州 · 美国"), ("李先生", "李", "安大略省 · 加拿大")]
        for i, text in enumerate(texts):
            author, avatar, location = authors[i]
            review_rows.append((p["id"], author, avatar, location, p["rating"], text, "", 1 if i == 0 else 0))
    db.executemany(
        """INSERT INTO reviews(product_id, author, avatar, location, rating, text, variant_label, is_featured)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        review_rows,
    )

    db.executemany(
        """INSERT INTO coupons(code, type, value, label, min_subtotal, active, max_uses, used_count)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        COUPONS,
    )

    db.execute(
        """INSERT INTO users(username, name, email, password_hash, is_admin)
           VALUES (?, ?, ?, ?, 1)""",
        ("admin", "管理员", "admin@purrfeeder.com", generate_password_hash("123456")),
    )
    db.commit()
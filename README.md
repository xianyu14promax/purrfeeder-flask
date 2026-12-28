# PurrFeeder 智能宠物喂食器 · Flask 动态独立站

这是把原静态独立站（`首页`、`商品列表页`、`商品详情页`、`购物车页面`、`注册登录页`、`账户`、`政策`）重做成的 **Python + Flask + SQLite** 动态网站。

- **后端渲染**：7 个页面由 Flask + Jinja2 在服务端渲染，保留原站 CSS 与视觉风格。
- **前后端分离**：后端按 Blueprint 拆分页面路由、认证 API、业务 API 与服务层；前端页面通过 `fetch('/api/...')` 交互。
- **每个按钮/选项都能用**：商品列表页的分类标签、宠物/多宠/容量筛选、销量/价格/上新排序（含升降序切换）、关键词搜索、分页、加入购物车全部接后端；其它页面的加购、优惠码、支付方式、下单、登录注册、地址、退换、订阅、隐私模式等也都写入了数据库或会话。

## 快速启动

Windows PowerShell（在项目目录中执行）：

```powershell
cd PurrFeeder_Flask
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python app.py
```

浏览器打开 <http://127.0.0.1:5000>。也可以直接双击项目目录里的 `start.bat`（Windows 已带虚拟环境时一键启动并打开浏览器）。

- **演示账号**：`admin` / `123456`（登录页有「一键填入」按钮）
- **优惠码**：`PURR10`（9 折）、`WELCOME`（立减 $20）
- 换端口：`$env:PORT=5001; python app.py`
- 默认数据库文件：`data/purrfeeder.db`（首次启动自动建表并写入 29 个商品、评价、优惠码和演示账号）

## 页面与可交互功能

| 页面 | 路由 | 可交互内容 |
| --- | --- | --- |
| 首页 | `/` | 热销商品加购、KOL 实测卡片弹层、邮件订阅（写库）、早鸟 CTA |
| 商品列表页 | `/products` | 分类标签、宠物/多宠/容量筛选、销量/价格/上新排序+升降序、搜索（防抖并同步 URL）、分页、加购；所有筛选均走 `/api/products` |
| 商品详情页 | `/products/<id>` | 多规格颜色/容量选择、缩略图切换、加购、立即购买、配件加购、防卡粮/清洗/App 演示播放、隐私模式开关（持久化）；29 个商品都有通用详情页 |
| 购物车 | `/cart` | 数量增减、删除、优惠码应用/清除、加价购、支付方式偏好、提交订单写入数据库、下单成功弹窗 |
| 注册登录页 | `/login` | 登录、注册、演示账号一键填入、忘记密码提示、社交登录说明 |
| 账户页 | `/account` | 未登录引导；登录后查看订单与物流、提交退换/保修申请、保存地址与支付偏好、隐私模式、邮件订阅、Cookie 偏好、退出登录 |
| 政策页 | `/policy` | 物流、退换、隐私、Cookie、客服、条款六章节；重新设置 Cookie 偏好 |
| 404/500 | — | 友好错误页；`/api/*` 返回 JSON |

## 项目结构

```text
PurrFeeder_Flask/
├── app.py                     # 启动入口，暴露 app
├── requirements.txt           # 依赖（仅 Flask）
├── purrfeeder/
│   ├── __init__.py            # create_app 工厂、语言、错误处理
│   ├── views.py               # 页面 Blueprint（Jinja2 服务端渲染）
│   ├── auth.py                # /api/auth/* 认证 API（login/register/logout/me/forgot）
│   ├── api.py                 # /api/* 业务 API（商品/购物车/订单/退换/账户/订阅/埋点）
│   ├── services.py            # 业务逻辑与数据库读写（金额服务端重算）
│   ├── schema.sql             # SQLite 表结构
│   ├── seed_data.py           # 29 个商品、4 规格、评价、优惠码、admin 账号
│   ├── db.py                  # 数据库连接与 init-db 命令
│   └── i18n.py                # 中英文案
├── templates/                 # base/header/footer、7 个页面、error
├── static/
│   ├── css/                   # 每页从原站抽取的 page-*.css + 原 pf-fixes.css + pf-app.css
│   ├── js/                    # pf-store.js、pf-app.js 与页面脚本
│   └── images/                # 原站 21 张图片
├── tests/test_app.py          # unittest 自动化测试
├── start.bat                  # Windows 一键启动脚本（可选）
├── tools/extract_css.py       # 从原静态页抽取 CSS（可选的一次性工具，需传入原模板目录）
└── data/purrfeeder.db         # 运行后自动生成的数据库
```

## 前后端怎么分工

1. 浏览器请求页面（如 `/products?cat=main&pet=猫&sort=price&order=asc`）：`views.py` 调 `services.list_products()` 查询 SQLite，再把数据和分页填进 `templates/products.html`，由 Jinja2 返回完整 HTML（首屏直出，无 JS 也能看）。
2. 页面里的交互（筛选、排序、搜索、分页、加购）：前端 JS 调 `/api/products`、`/api/cart/items` 等 JSON 接口，拿到结果后局部更新页面，不用整页刷新。
3. 数据落库：
   - 游客用 Flask session 里的 `cart_token` 对应数据库购物车；登录/注册后自动合并游客购物车。
   - 登录态用签名 session cookie 保存 `user_id`；密码用 Werkzeug 哈希存储。
4. 安全与一致性：价格、优惠、库存都由后端按数据库重算，前端传的价格参数会被忽略；下单后扣库存、清购物车、写订单与订单明细；取消/修改数量也做归属校验。
5. 页面路由和 API 完全分文件：`views.py` 只负责渲染与跳转，`auth.py` 和 `api.py` 只返回 JSON，`services.py` 放共用业务逻辑。

## 主要 API

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/api/products` | 商品列表：`cat`、`pet`、`multi`、`cap`、`sort`、`order`、`q`、`page` |
| GET | `/api/products/<id>` | 商品详情（含规格、图片、评价、相关商品） |
| GET | `/api/cart` | 当前购物车摘要 |
| POST | `/api/cart/items` | 加入购物车 `{product_id, variant, qty}` |
| PATCH / DELETE | `/api/cart/items/<item_id>` | 修改数量 / 删除行 |
| POST / DELETE | `/api/cart/coupon` | 应用优惠码 / 清除优惠码 |
| POST | `/api/orders` | 提交订单（支持 `fName...` 表单字段或 `address` 对象） |
| GET | `/api/orders` | 当前登录用户订单 |
| GET / POST | `/api/returns` | 退换/保修申请 |
| GET / PUT | `/api/profile` | 读取/保存收货地址与支付偏好 |
| GET / PUT / POST | `/api/preferences` | 隐私模式、Cookie 偏好、支付偏好、语言 |
| GET / POST / DELETE | `/api/newsletter` | 订阅状态 / 订阅 / 退订 |
| POST | `/api/track` | 记录前端行为事件到 `events` 表 |
| POST | `/api/auth/login` | 登录 `{account, password}` |
| POST | `/api/auth/register` | 注册 `{name, email, password}` |
| POST | `/api/auth/logout` | 退出登录 |
| GET | `/api/auth/me` | 当前用户与会话状态 |
| POST | `/api/auth/forgot` | 忘记密码提示（演示环境不发邮件） |
| GET | `/api/health` | 健康检查 |

## 数据库表

`categories` 分类、`products` 商品、`product_images` 商品图、`product_variants` 规格、`reviews` 评价、`users` 用户、`user_prefs` 偏好、`addresses` 收货地址、`carts` 购物车、`cart_items` 购物车行、`coupons` 优惠码、`orders` 订单、`order_items` 订单明细、`returns` 退换/保修、`subscriptions` 邮件订阅、`events` 行为埋点。

## 运行测试

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

测试覆盖：7 个页面渲染与 404、静态资源、语言切换、商品筛选/排序/搜索/分页、购物车增删改与优惠码、下单与校验、登录注册、游客订单认领、退换申请、地址与偏好保存、订阅与埋点。

可选的浏览器端到端测试（需要本机 Edge 与 `pip install playwright`，不是运行网站必需）：

```powershell
.\.venv\Scripts\python.exe tests\e2e_browser.py
```

它会临时启动一个独立数据库的服务，在真实浏览器里点一遍：Cookie 同意、首页加购/KOL 弹层/订阅、商品列表筛选排序搜索分页加购、详情规格选择/演示播放/隐私开关、购物车优惠码/支付/下单、登录注册、账户退换/地址/订阅/退出、政策页 Cookie 设置。

## 部署提示

- 可通过环境变量配置：`PORT`（默认 5000）、`PURRFEEDER_SECRET`（生产务必改成随机串）、`PURRFEEDER_DATABASE`（数据库文件路径）。
- 正式部署可用 `waitress-serve --call "purrfeeder:create_app"` 或 `gunicorn` 等 WSGI 服务器；课程演示直接 `python app.py` 即可。

## 常见问题

- **想重置数据库**：停止服务后删除 `data\purrfeeder.db` 重新启动即可自动初始化；也可执行 `.\.venv\Scripts\flask.exe --app app init-db`。
- **`.venv` 文件夹是什么**：本机 Python 虚拟环境，双击 `start.bat` 直接用它运行；如果要把源码交给老师或上传 Git，可以不打包 `.venv`（已在 `.gitignore` 中），对方按「快速启动」重新创建即可。
- **商品列表首次显示 5 个**：与原站一致每页 5 个，分页、筛选和排序会重新请求后端。
- **为什么下单不会扣款**：课程演示站，支付方式只保存偏好并写入订单的 `payment_method` / `payment_name`，不接真实支付通道。
- **演示账号的订单**：未登录时用 `admin@purrfeeder.com` 下单，再登录 `admin` 会自动认领该邮箱的游客订单，账户页就能看到。
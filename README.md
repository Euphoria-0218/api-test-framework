# api-test-framework

pytest + requests 的接口自动化测试框架，带一个内置 mock 服务（HTTP + SQLite）作为被测对象，本地和 CI 都能直接跑。

## 环境

Python 3.8+，依赖见 `requirements.txt`：requests、pytest、PyYAML，allure-pytest 可选。

## 快速开始

```bash
python -m venv .venv
source .venv/bin/activate          # Windows 用 .venv\Scripts\activate
pip install -r requirements.txt

pytest                             # 全部用例，被测服务由 conftest 自动拉起
pytest -m smoke                    # 冒烟
pytest --alluredir=allure-results  # 生成 Allure 结果
```

单独起被测服务（调试用）：

```bash
python mock_service/app.py --port 8000 --db app.db
```

## 目录结构

```
.
├── conftest.py          # fixture 分层 + 数据驱动
├── config/              # 环境配置（dev/prod，TEST_ENV 切换）
├── core/                # http_client、response、assertions、db、data_factory
├── api/                 # 接口对象（auth / product / order）
├── data/                # YAML 用例数据
├── mock_service/        # 被测服务（12 个接口 + SQLite）
├── testcases/           # 40 条用例
└── .github/workflows/   # CI
```

更细的代码导读见 `docs/实现说明.md`。

## 实现说明

- 用例按四层断言：HTTP 状态码、业务码、关键字段、数据库落库。
- `core/http_client.py` 处理失败重试（连接错误、5xx）和 token 过期后的自动刷新。
- 参数校验类用例的数据放在 `data/*.yaml`，新增用例只加 YAML 不改代码。
- 每条用例产生的数据在 teardown 阶段由 `data_tracker` 清理。
- 默认用 SQLite，`core/db.py` 只暴露 `query` / `query_one` / `execute`，换 MySQL 不用改用例代码。

## 接口

| 域 | 路径 | 返回 |
|---|---|---|
| 系统 | `GET /api/health` | 200 |
| 认证 | `POST /api/auth/register` | 201 / 400 / 409 |
| | `POST /api/auth/login` | 200 / 401 / 404 |
| | `POST /api/auth/refresh` | 200 / 401 |
| | `POST /api/auth/logout` | 200 |
| | `GET /api/auth/me` | 200 / 401 |
| 商品 | `GET /api/products` | 200 |
| | `GET /api/products/{id}` | 200 / 404 |
| 订单 | `POST /api/orders` | 201 / 400 / 404 / 409 |
| | `GET /api/orders` | 200 |
| | `GET /api/orders/{id}` | 200 / 403 / 404 |
| | `POST /api/orders/{id}/cancel` | 200 / 403 / 404 / 409 |

业务码：`1001`/`1003` 注册参数、`1002` 用户名重复、`2001` 凭证错误、`2002` 用户不存在、
`3001` 未授权、`4001` 商品不存在、`5001` 订单参数、`5002` 缺货、`5003` 订单不存在、
`5004` 越权、`5005` 状态非法。

## CI

push 后 GitHub Actions 会执行 `pytest --alluredir` 并把结果存为 artifact，配置见 `.github/workflows/ci.yml`。

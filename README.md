# api-test-framework — 接口自动化测试框架

> 一个"真能跑"的 pytest + requests 接口自动化测试框架，内置被测服务（HTTP + SQLite），
> 覆盖 12 个接口、40 条用例，开箱即跑、CI 可复现。用于秋招/春招「测试开发」方向的求职作品。

---

## 一、它解决了什么问题

手工回归要逐条点接口、逐条核对返回和数据库，一轮 40 分钟起步，换个环境又得重来。
这个框架把重复的验证固化成**一条命令**：`pytest`，提交代码后 CI 自动执行并产出 Allure 报告。

## 二、整体架构

```
                        ┌─────────────────────────────────────────┐
                        │            testcases/（用例层）          │
                        │  test_auth / test_product / test_order   │
                        │  test_db_consistency                     │
                        └──────────────────┬──────────────────────┘
                                           │ 断言 / 数据驱动
                        ┌──────────────────▼──────────────────────┐
                        │      core/（框架核心，可复用）            │
                        │  http_client（会话/重试/自动刷新token）   │
                        │  response（统一响应） assertations（断言） │
                        │  db（落库校验） data_factory（造数）       │
                        └──────────────────┬──────────────────────┘
                                           │
                        ┌──────────────────▼──────────────────────┐
                        │      api/（接口对象层，Page Object）      │
                        │  AuthApi / ProductApi / OrderApi         │
                        │  ApiClient 门面聚合                      │
                        └──────────────────┬──────────────────────┘
                                           │ HTTP（requests）
                        ┌──────────────────▼──────────────────────┐
                        │   mock_service/（被测服务 SUT）          │
                        │  认证/商品/订单 12 个接口 + SQLite        │
                        └─────────────────────────────────────────┘

  数据与配置：config/（多环境）  data/*.yaml（数据驱动）  conftest.py（fixture 分层）
```

**分层职责**：

| 层 | 职责 | 对应简历措辞 |
|---|---|---|
| `testcases/` | 只写"验证什么"，不写"怎么发请求" | 用例按业务域组织 |
| `api/` | 把接口封装成对象，链式/语义化调用 | 接口封装为对象 |
| `core/` | 会话管理、重试、token 刷新、断言、DB、造数 | 断言/重试/自动刷新 |
| `mock_service/` | 可控的被测服务，能构造 401/缺货/越权 | 落库校验、异常场景 |

## 三、关键技术点（简历里每条都能对上代码）

| 简历表述 | 代码位置 | 说明 |
|---|---|---|
| pytest + requests 分层 | `core/http_client.py`、`api/`、`testcases/` | 三层解耦 |
| config 管理环境与账号 | `config/settings.py` + `environments.yaml` | `TEST_ENV` 切换 dev/prod |
| 接口封装为对象（链式调用） | `api/*.py` + `api/__init__.py` 门面 | Page Object 模式 |
| YAML 驱动，新增用例不改代码 | `data/*.yaml` + `conftest.pytest_generate_tests` | 加一行 YAML = 新用例 |
| conftest 按作用域提供 token 与 DB | `conftest.py` 的 session/function fixture | token 注入 client，DB 连 SQLite |
| 断言覆盖状态码+业务码+字段+DB 落库 | `core/assertions.py`、`test_db_consistency.py` | 4 层断言 |
| token 自动刷新 | `core/http_client.py` 的 401→refresh→retry | 见 `test_token_auto_refresh` |
| 失败重试 | `core/http_client.py` 的 HTTPAdapter+Retry | 连接/5xx 重试 |
| 测试数据自动清理 | `conftest.py` 的 `data_tracker` fixture | teardown 删行 |
| Allure 输出 | `core/allure_step.py`（可选依赖） | step/attach |
| GitHub Actions CI | `.github/workflows/ci.yml` | push 即跑 |

## 四、快速开始

```bash
# 1. 建虚拟环境并装依赖
python -m venv .venv
# Windows: .venv\Scripts\activate    Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt

# 2. 跑全部 40 条用例（被测服务由 conftest 自动启动，无需手动起服务）
pytest

# 3. 生成 Allure 报告（需本机另装 allure CLI 才能看 HTML；结果 JSON 始终会生成）
pytest --alluredir=allure-results
allure serve allure-results        # 可选：需要 allure 命令行工具

# 4. 只跑冒烟 / 认证模块
pytest -m smoke
pytest testcases/test_auth.py
```

> 单独启动被测服务（调试用）：`python mock_service/app.py --port 8000 --db app.db`

## 五、被测服务接口与业务码

| 域 | 方法 + 路径 | 说明 |
|---|---|---|
| 系统 | `GET /api/health` | 健康检查（200） |
| 认证 | `POST /api/auth/register` | 注册（201/400/409） |
| | `POST /api/auth/login` | 登录，签发 access/refresh（200/401/404） |
| | `POST /api/auth/refresh` | 刷新 token（200/401） |
| | `POST /api/auth/logout` | 登出，吊销 token（200） |
| | `GET /api/auth/me` | 当前用户（200/401） |
| 商品 | `GET /api/products` | 列表 + 分页 + 关键字（200） |
| | `GET /api/products/{id}` | 详情（200/404） |
| 订单 | `POST /api/orders` | 下单扣库存（201/400/404/409） |
| | `GET /api/orders` | 我的订单（200） |
| | `GET /api/orders/{id}` | 详情，仅本人（200/403/404） |
| | `POST /api/orders/{id}/cancel` | 取消回补库存（200/403/404/409） |

业务码：`1001/1003` 注册参数、`1002` 用户名重复、`2001` 凭证错误、`2002` 用户不存在、
`3001` 未授权、`4001` 商品不存在、`5001` 订单参数、`5002` 缺货、`5003` 订单不存在、
`5004` 越权、`5005` 状态非法。

## 六、设计取舍（面试高频追问，务必会讲）

1. **为什么内置被测服务，而不是打第三方公开 API？**
   第三方 API 不可控、无数据库可断言、还会被限流/改版。内置服务让测试**可重复、可断言、可构造异常场景**（401 过期、缺货、越权），CI 和面试现场都能稳定跑。
2. **为什么默认 SQLite 而不是 MySQL？**
   SQLite 零依赖开箱即跑；DB 层只暴露 `query/query_one/execute` 三个方法，切 MySQL 只需改 config 并装 pymysql，用例代码零改动。这是"抽象掉存储细节"的体现。
3. **为什么 token 刷新放在 HttpClient 而不是用例里？**
   401 处理是横切关注点，放框架层让用例专注业务；这也是面试能展开讲"封装与职责单一"的点。
4. **为什么用数据驱动（YAML）而不是把参数写死在用例里？**
   校验类用例（缺字段/弱密码/非法数量）结构相同、只有数据不同，抽到 YAML 后"新增用例不改代码"，也便于非技术同学维护。
5. **重试和自动刷新会不会互相干扰？**
   重试只针对连接错误/5xx；自动刷新只针对 401 且持有 refresh_token，且最多重试一次，避免死循环。

## 七、目录结构

```
api-test-framework/
├── conftest.py               # fixture 分层 + 数据驱动钩子
├── pytest.ini                # 测试配置
├── requirements.txt
├── .github/workflows/ci.yml  # CI
├── config/                   # 多环境配置
├── core/                     # 框架核心
├── api/                      # 接口对象层
├── data/                     # YAML 数据驱动
├── mock_service/             # 被测服务
├── testcases/                # 40 条用例
└── docs/学习指南.md           # 从零看懂这个项目
```

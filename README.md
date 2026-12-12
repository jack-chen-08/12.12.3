# 2896 · 客户标识归一化 + 报备单模型

真实可运行的最小项目：客户名归一化（`customer_key`）、报备单 ORM 模型、**真·部分唯一索引**、**`reported_at` 插入后不可变**。
本机测试跑 SQLite（内存库），生产 DDL 见 `migrations/0001_report_record.sql`（PostgreSQL 16）。

- Python 3.12.13 / SQLAlchemy 2.1.9 / pytest 9.1.1
- 测试结果：**91 passed**（真实日志：`docs/run/pytest.log`）

## 快速开始

```bash
cd /home/ubuntuuser/work/2896-report-normalize
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt   # 依赖只有 SQLAlchemy 2.x 与 pytest
.venv/bin/python -m pytest -v        # 91 passed（本机实测，见 docs/run/pytest.log）
.venv/bin/python examples/demo.py    # 插入 / AC3 冲突 / AC4 拒改，真实输出见 docs/run/demo.log
```

> 注意：本机系统 Python 未装 SQLAlchemy，必须用上面的虚拟环境跑；`.venv` 不随仓库分发。

## 目录结构

```
app/
  normalize.py   normalize_customer_name()：全角转半角、去空白、括号统一、大小写、后缀噪声
  models.py      ReportRecord ORM + 部分唯一索引 + ORM 不变量事件 + SQLite 触发器 DDL
  db.py          引擎/会话工厂、init_db（建表 + 索引 + 触发器）
  repo.py        create_report_record（归一化 -> customer_key）/ deactivate
tests/           AC1~AC4 用例 + 规则细节用例（91 个）
examples/
  samples_50.csv 50 条虚构样例（raw / expected_norm / note）
  demo.py        端到端演示脚本
migrations/
  0001_report_record.sql  PostgreSQL 16 DDL（表 / 部分唯一索引 / 不可变触发器）+ SQLite 等价附录
docs/run/
  pytest.log     真实 pytest -v 输出
  demo.log       demo.py 真实输出
```

## AC 逐条映射表

| AC | 要求 | 实现 | 用例 | 结果 |
|----|------|------|------|------|
| AC1 | 「示例科技（甲）有限公司」与「示例科技(甲)有限公司 」归一化结果相同 | `app/normalize.py`（NFKC 全角转半角 + 去空白 + 括号统一） | `tests/test_ac1_normalize.py::test_ac1_two_candidates_produce_identical_key`、`::test_ac1_expected_literal_value`、`::test_ac1_output_shape` | 3 passed |
| AC2 | 50 条虚构样例归一化全部通过 | `examples/samples_50.csv`（50 行，含空格/全角/括号/大小写/间隔点/后缀噪声） | `tests/test_ac2_samples.py`：`test_ac2_sample_count_is_exactly_50` + 50 个 `test_ac2_each_sample_normalizes_as_expected[...]` + `test_ac2_all_expected_values_are_canonical` | 52 passed |
| AC3 | 同一 key 两条 `is_active=true` 插入失败（部分唯一索引） | `Index(... unique=True, sqlite_where=text("is_active = 1"), postgresql_where=text("is_active"))`，真实 DDL 落在 SQLite/PG | `tests/test_ac3_partial_unique.py`（ORM 层冲突、索引 DDL 含 `WHERE is_active = 1`、跨 org/site 允许、停用后可再插、DBAPI 直插冲突） | 6 passed |
| AC4 | UPDATE 修改 `reported_at` 被拒绝 | ORM：`before_flush` 检查 `reported_at` history → `ImmutableReportedAtError`；DB：SQLite `BEFORE UPDATE OF reported_at` 触发器 `RAISE(ABORT)`（PG 侧为 plpgsql 触发器） | `tests/test_ac4_reported_at.py`（ORM 改值抛错、Core UPDATE 被触发器拦、DBAPI 直改抛 IntegrityError、触发器存在性、其他列可改、插入值落库） | 7 passed |

其余 23 个用例为归一化规则细节（全角空格、不换行空格、`【】`/`〔〕`、间隔点、股份/有限责任/集团后缀、幂等性、非法输入）。

## 归一化规则（`normalize_customer_name`，顺序固定）

| 步 | 规则 | 例子 |
|----|------|------|
| 1 | `unicodedata.normalize("NFKC")` 全角 → 半角（字母/数字/空格/括号） | `ＡＢＣ` → `ABC`；`　` → 空格 |
| 2 | 中文括号族 `（）【】〔〕〖〗` 统一为 ASCII `()` | `示例科技（甲）` → `示例科技(甲)` |
| 3 | 删除**所有**空白（首、尾、内部，含 U+3000 / U+00A0） | `示例科技 ( 甲 ) 有限公司` → `示例科技(甲)有限公司` |
| 4 | 删除间隔点噪声 `· • ・ ‧ ∙ ⋅` | `天工开物·设计` → `天工开物设计` |
| 5 | `casefold()` 大小写统一 | `ABC科技` → `abc科技`；`Straße` → `strasse` |
| 6 | 循环剥离尾部企业后缀 `股份有限公司 / 有限责任公司 / 集团有限公司 / 股份公司 / 有限公司 / 有限 / 公司`，保留主体 | `示例科技（甲）有限公司` → `示例科技(甲)` |
| 7 | 空串 / 纯后缀 / None / 非 str → `InvalidCustomerName`（不允许静默产生空 key） | `"有限公司"` → 抛错 |

设计取舍：

- 后缀剥离是**有限白名单**，不做模糊匹配，避免把主体里的字吃掉（如「XX有限公司」主体「XX」完整保留）。
- 括号只做形态统一，不删除括号内容——地域/业态括号（`(上海)`、`(集团)`）是判重时有意义的主体部分。
- `customer_key` 由 `normalize_customer_name(raw)` 生成并单独落列，`customer_name_norm` 保存同一结果，便于审计与后续换算法回填。

## 不变量实现细节

### AC3 · 部分唯一索引（真 DDL）

SQLite（`docs/run/demo.sqlite3` 可直接验证）：

```sql
CREATE UNIQUE INDEX uq_report_record_active_key
    ON report_record (org_id, site_id, customer_key)
    WHERE is_active = 1;
```

PostgreSQL 16（`migrations/0001_report_record.sql`）：

```sql
CREATE UNIQUE INDEX uq_report_record_active_key
    ON report_record (org_id, site_id, customer_key)
    WHERE is_active;
```

`test_ac3_index_is_a_real_partial_index` 直接读 `sqlite_master` 断言 `CREATE UNIQUE INDEX` 与 `WHERE is_active = 1` 存在；`test_ac3_db_level_rejects_duplicate_active_row` 绕过 ORM 用 DBAPI 直插，证明是索引而非 Python 代码在拦截。

### AC4 · `reported_at` 只写一次

- ORM 层：`@event.listens_for(Session, "before_flush")` 遍历 dirty 对象，`inspect(obj).attrs.reported_at.history.has_changes()` 为真即抛 `ImmutableReportedAtError`。
- 数据库层（SQLite）：`BEFORE UPDATE OF reported_at ... WHEN NEW.reported_at IS NOT OLD.reported_at` → `RAISE(ABORT, ...)`，由 `install_sqlite_guards()` 在 `init_db()` 时安装。
- 数据库层（PG16）：`report_record_block_reported_at_change()` + `BEFORE UPDATE OF reported_at` 触发器。

因此 Core `UPDATE` 语句（绕过 `before_flush`）与裸 DBAPI 更新也都会被拒；只改 `is_active` / `customer_name_raw` 等列不受影响（有正向用例）。

## 已知限制（如实说明）

1. 时区：SQLite 不持久化 tzinfo，读回为 naive datetime（用例按 UTC 语义比较）；PG 侧为 `timestamptz`，无此问题。
2. 后缀白名单目前覆盖常见中文企业后缀，未覆盖「厂 / 店 / 中心 / 事务所 / 合作社」等，扩展点在 `app/normalize.py::SUFFIXES`。
3. 同音字/繁简/别名（如「华为」vs「華為」）不在本版规则内——NFKC 不处理繁简；如需，应接别名表而非继续加规则。
4. PG 侧 DDL 已写好但**未在真实 PG 实例上执行过**（本机无 PG，测试全部跑 SQLite）；上线前需在 PG16 跑一次 `migrations/0001_report_record.sql` 并复跑 AC3/AC4 等价 SQL。
5. 未做：alembic 迁移框架、审计日志表、并发压测。

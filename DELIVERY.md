# DELIVERY · ClawHunt 2896

## 交付清单

| 项 | 路径 | 说明 |
|----|------|------|
| 归一化实现 | `app/normalize.py` | `normalize_customer_name()`，7 步规则，见 README 规则表 |
| ORM 模型 | `app/models.py` | `ReportRecord`（9 列）+ 部分唯一索引 + ORM 不变量事件 + SQLite 触发器 DDL |
| 引擎/建库 | `app/db.py` | `make_engine` / `init_db` / `create_sqlite` |
| DAO | `app/repo.py` | `create_report_record` / `deactivate` |
| 测试 | `tests/`（4 个文件 + 根 `conftest.py`） | 91 用例，全绿 |
| 样例 | `examples/samples_50.csv` | 50 条虚构样例，列：`case_id,customer_name_raw,expected_norm,note` |
| 演示 | `examples/demo.py` | 端到端：插入 → AC3 冲突 → AC4 拒改 |
| 迁移 DDL | `migrations/0001_report_record.sql` | PostgreSQL 16 主 DDL + SQLite 等价附录 + 回滚说明 |
| 真实运行日志 | `docs/run/pytest.log`、`docs/run/demo.log` | 本机原始输出，未修改 |
| 说明 | `README.md` | AC 逐条映射表 + 归一化规则 + 已知限制 |

## AC 完成情况

| AC | 状态 | 证据 |
|----|------|------|
| AC1 两条串归一化相同 | 完成 | `tests/test_ac1_normalize.py` 3 passed；两者均得 `示例科技(甲)`（硬编码断言） |
| AC2 50 条样例全通过 | 完成 | `examples/samples_50.csv` 50 行；`tests/test_ac2_samples.py` 52 passed（1 计数 + 50 逐条 + 1 幂等） |
| AC3 同 key 双 active 插入失败 | 完成 | 真 `CREATE UNIQUE INDEX ... WHERE is_active = 1`；ORM 层 `IntegrityError` + DBAPI 直插 `IntegrityError`，共 6 passed |
| AC4 UPDATE 改 reported_at 被拒 | 完成 | ORM `before_flush` 抛 `ImmutableReportedAtError`；SQLite `BEFORE UPDATE OF` 触发器 `RAISE(ABORT)`；Core UPDATE / DBAPI 更新均抛 `IntegrityError`，共 7 passed |

## 复现命令

```bash
cd /home/ubuntuuser/work/2896-report-normalize
python3 -m pytest -v        # 91 passed in ~0.5s
python3 examples/demo.py
```

## 如实说明 / 未做

- **未在真实 PostgreSQL 16 上执行过** `migrations/0001_report_record.sql`（本机无 PG 实例）。该文件为按 PG16 语法编写的等价 DDL，AC3/AC4 的语义在 SQLite 上已用真索引 + 真触发器验证。
- 未使用 alembic；未做并发压测、审计表、别名/繁简映射、批量导入接口。
- 后缀剥离为白名单（`SUFFIXES`），未覆盖「厂/店/中心/事务所」等，扩展即可。
- SQLite 不存 tzinfo，读回 naive（用例按 UTC 比较）；PG `timestamptz` 无此问题。

## 版本

- Python 3.12.13
- SQLAlchemy 2.1.9（requirements 约束 `>=2.0,<2.2`）
- pytest 9.1.1

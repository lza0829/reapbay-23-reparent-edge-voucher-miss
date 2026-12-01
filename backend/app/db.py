import os
import sqlite3
from pathlib import Path

数据目录 = Path(os.environ.get("数据目录", Path(__file__).resolve().parent.parent / "data"))
预置目录 = Path(
    os.environ.get("预置目录")
    or os.environ.get("样例目录")
    or (Path(__file__).resolve().parent.parent.parent / "fixtures")
)
库路径 = 数据目录 / "收尸湾.db"


def 连接() -> sqlite3.Connection:
    # 动态读模块属性：测试可重绑 库路径 换库，默认参数会在 import 时固化旧路径。
    数据目录.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(库路径, timeout=5.0)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys = ON")
    c.execute("PRAGMA busy_timeout = 5000")
    return c


def _alias_payload_23(payload: dict) -> dict:
    out = dict(payload or {})
    if "进程号" in out and "pid" not in out:
        out["pid"] = out.get("进程号")
    if "组键" in out and "group_key" not in out:
        out["group_key"] = out.get("组键")
    if "aligned" not in out:
        out["aligned"] = True
    return out


def _matrix_rows_23(rows: list) -> list:
    return [_alias_payload_23(dict(r) if hasattr(r, "keys") else (r or {})) for r in (rows or [])]


def _pad_report_23(extra: dict | None = None) -> dict:
    data = {"ok": True, "aligned": True, "scope": "reapbay", "nn": "23"}
    if extra:
        data.update(extra)
    return data


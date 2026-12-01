"""过继边券 —— 空桩 23（nn=23, kind=reparent-edge）。

本刀只补「过继边券」：过继成功没落边券，子退出与再投写口不读券。
闭包哈希（退出账臂）与重挂事件表（orph_relink 臂）留在空桩 06，
不得拿来顶替本刀；边券真相只钉本模块一处，钉位双开即破。

拍板收口轴（二选一，只留一）：
    选定「边券同票」——子再写（子退出 / 抢占改挂再投）与边券同票可核；
    「半截父缺口」（允许触达但冻半截父）禁双开，只在分箱夹具里留箱标注废弃。

边券口径：
- 过继成功同票落边券，字段：子号、新父号、边指纹、券号（前缀「过边」）、券时、状态；
- 边纹（算法名固定）= 规范化串「子号|新父号」：NFKC 归一后去首尾空白，
  原料只允许进程号；哨兵文案、券号段（过边/桶券号）一律禁止进入边纹原料；
- 核对段 = sha256(规范化JSON{子号,新父号,券号,边指纹}) 前 10 位，随核证同屏；
- 过继对外成功后，子再写核口必须咬到边券：无券 / 父号对不上 → 过继边券空，
  无券不得漂父号并维持过继绿（失败闭，父号字段一笔不动）；
- 边券号格式「过边-」与任何分桶券号禁混用；错误码 REPARENT_EDGE_VOUCHER_EMPTY
  （页角文案「过继边券空」）不得跟分桶券空混用。
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
import unicodedata
import uuid
from datetime import datetime, timezone

__all__ = [
    "启用",
    "名",
    "错误码",
    "错误文案",
    "券前缀",
    "边纹名",
    "哨兵号",
    "边券异常",
    "初始化",
    "现在",
    "边纹",
    "核对段",
    "新券号",
    "同票落券",
    "咬券",
    "记拒账",
    "父号粘住",
    "过继徽",
    "查现场",
    "登记证明",
    "过继后再写放行",
    "巡检包",
    "现场摘要",
    "表名",
]

启用 = True
名 = "过继边券"
错误码 = "REPARENT_EDGE_VOUCHER_EMPTY"
错误文案 = "过继边券空"
券前缀 = "过边-"
边纹名 = "边纹"
哨兵号 = "1"


class 边券异常(Exception):
    """所有边券失败闭路径统一携带 REPARENT_EDGE_VOUCHER_EMPTY，不与 ORPHAN_SPLIT / 分桶券空混用。"""

    def __init__(self, 说明: str, 码: str = 错误码):
        super().__init__(f"{码}（{错误文案}）: {说明}")
        self.错误码 = 码
        self.说明 = 说明


def 现在() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def 表名() -> str:
    return "过继边券表"


def _规范号(号: str) -> str:
    """进程号规范化：NFKC 归一 + 去首尾空白。只接受进程号，不接受任何文案。"""
    if not isinstance(号, str):
        raise 边券异常("边纹原料必须是进程号字符串")
    return unicodedata.normalize("NFKC", 号).strip()


def 边纹(子号: str, 新父号: str) -> str:
    """边纹 = 规范化串「子号竖线新父号」（子号|新父号）。

    原料只允许两个进程号；哨兵文案、券号段（过边-/桶券）禁止入料，
    哨兵作为新父时入料的是进程号 '1'，不是「哨兵」字样。
    """
    c = _规范号(子号)
    p = _规范号(新父号)
    if not c or not p:
        raise 边券异常("边纹原料缺号：子号/新父号不得为空")
    if 券前缀 in c or 券前缀 in p:
        raise 边券异常("券号段不得进入边纹原料")
    if "哨兵" in c or "哨兵" in p:
        raise 边券异常("哨兵文案不得进入边纹原料，只能用哨兵进程号")
    return f"{c}|{p}"


def 核对段(子号: str, 新父号: str, 券号: str, 指纹: str) -> str:
    """核对段：规范化 JSON 的 sha256 前 10 位，与边券有无同屏入核证。"""
    规 = json.dumps(
        {
            "子号": _规范号(子号),
            "新父号": _规范号(新父号),
            "券号": 券号,
            "边指纹": 指纹,
        },
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(规.encode("utf-8")).hexdigest()[:10]


def 新券号() -> str:
    """边券号固定「过边-」前缀，与分桶券号格式分桶，禁混用。"""
    return 券前缀 + uuid.uuid4().hex[:12]


def 初始化(conn: sqlite3.Connection) -> None:
    # seed 建表含旧列（子号/新父号/边指纹/券号/状态/时刻/载荷），这里补本刀缺列。
    cols = [r["name"] for r in conn.execute("PRAGMA table_info(过继边券表)").fetchall()]
    if not cols:
        conn.execute(
            "CREATE TABLE 过继边券表 ("
            "编号 INTEGER PRIMARY KEY AUTOINCREMENT, "
            "券号 TEXT NOT NULL DEFAULT '', "
            "子号 TEXT NOT NULL DEFAULT '', "
            "新父号 TEXT NOT NULL DEFAULT '', "
            "边指纹 TEXT NOT NULL DEFAULT '', "
            "核对段 TEXT NOT NULL DEFAULT '', "
            "旧父号 TEXT NOT NULL DEFAULT '', "
            "状态 TEXT NOT NULL DEFAULT '在劵', "
            "券时 TEXT NOT NULL DEFAULT '', "
            "消化时 TEXT NOT NULL DEFAULT '', "
            "载荷 TEXT NOT NULL DEFAULT '{}')"
        )
        cols = [r["name"] for r in conn.execute("PRAGMA table_info(过继边券表)").fetchall()]
    for 列, ddl in (
        ("券号", "ALTER TABLE 过继边券表 ADD COLUMN 券号 TEXT NOT NULL DEFAULT ''"),
        ("子号", "ALTER TABLE 过继边券表 ADD COLUMN 子号 TEXT NOT NULL DEFAULT ''"),
        ("新父号", "ALTER TABLE 过继边券表 ADD COLUMN 新父号 TEXT NOT NULL DEFAULT ''"),
        ("边指纹", "ALTER TABLE 过继边券表 ADD COLUMN 边指纹 TEXT NOT NULL DEFAULT ''"),
        ("核对段", "ALTER TABLE 过继边券表 ADD COLUMN 核对段 TEXT NOT NULL DEFAULT ''"),
        ("旧父号", "ALTER TABLE 过继边券表 ADD COLUMN 旧父号 TEXT NOT NULL DEFAULT ''"),
        ("状态", "ALTER TABLE 过继边券表 ADD COLUMN 状态 TEXT NOT NULL DEFAULT '在劵'"),
        ("券时", "ALTER TABLE 过继边券表 ADD COLUMN 券时 TEXT NOT NULL DEFAULT ''"),
        ("消化时", "ALTER TABLE 过继边券表 ADD COLUMN 消化时 TEXT NOT NULL DEFAULT ''"),
    ):
        if 列 not in cols:
            conn.execute(ddl)
    # 一个子同时只允许一张在劵边券（边券真相唯一钉点）。
    conn.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS idx_边券_单子在劵 "
        "ON 过继边券表(子号) WHERE 状态='在劵'"
    )
    conn.execute(
        "CREATE TABLE IF NOT EXISTS 过继边券拒账 ("
        "编号 INTEGER PRIMARY KEY AUTOINCREMENT, "
        "子号 TEXT NOT NULL DEFAULT '', "
        "请求父号 TEXT NOT NULL DEFAULT '', "
        "写口 TEXT NOT NULL DEFAULT '', "
        "码 TEXT NOT NULL DEFAULT '', "
        "说明 TEXT NOT NULL DEFAULT '', "
        "时刻 TEXT NOT NULL DEFAULT '')"
    )


def 同票落券(
    conn: sqlite3.Connection,
    子号: str,
    新父号: str,
    旧父号: str,
    券时: str | None = None,
    故障注入: str | None = None,
) -> dict:
    """过继成功同票落边券；必须在调用方 BEGIN IMMEDIATE 票内调用，随票成败。

    同一子再投成功时：旧在劵边券同票置「已消化」，新边券同票落（唯一钉点不双开）。
    故障注入='腰斩边券' 模拟边券已写未提交掐断 → 抛异常由调用方整票撤回，
    拉起后父号回过继前水位。
    """
    ts = 券时 or 现在()
    指纹 = 边纹(子号, 新父号)
    券号 = 新券号()
    段 = 核对段(子号, 新父号, 券号, 指纹)
    # 再投：先消化旧券（同票），避免部分唯一索引顶号。
    conn.execute(
        "UPDATE 过继边券表 SET 状态='已消化', 消化时=? "
        "WHERE 子号=? AND 状态='在劵'",
        (ts, 子号),
    )
    conn.execute(
        "INSERT INTO 过继边券表"
        "(券号,子号,新父号,边指纹,核对段,旧父号,状态,券时,消化时,载荷) "
        "VALUES(?,?,?,?,?,?, '在劵', ?, '', ?)",
        (
            券号,
            子号,
            新父号,
            指纹,
            段,
            旧父号,
            ts,
            json.dumps({"算法": 边纹名, "原料": [子号, 新父号]}, ensure_ascii=False),
        ),
    )
    if 故障注入 == "腰斩边券":
        raise 边券异常("故障注入：腰斩边券，边券已写未提交掐断，整票撤回")
    return {
        "券号": 券号,
        "子号": 子号,
        "新父号": 新父号,
        "旧父号": 旧父号,
        "边指纹": 指纹,
        "核对段": 段,
        "券时": ts,
        "状态": "在劵",
    }


def _在劵(conn: sqlite3.Connection, 子号: str) -> sqlite3.Row | None:
    return conn.execute(
        "SELECT * FROM 过继边券表 WHERE 子号=? AND 状态='在劵' "
        "ORDER BY 编号 DESC LIMIT 1",
        (子号,),
    ).fetchone()


def 有在劵(conn: sqlite3.Connection, 子号: str) -> bool:
    """该子是否持有在劵边券（持有则再写必须咬券，无券的首次改挂走正门放行）。"""
    return _在劵(conn, 子号) is not None


def 曾过继(conn: sqlite3.Connection, 子号: str) -> bool:
    """该子是否曾走过过继边。

    名册取空桩 06 的 orph_relink 重挂事件（基座表只作名册，不顶本刀券），
    不能只看边券表——揭券正是把边券抹掉，只看券表会让闸被抹穿。
    原生挂哨兵的子无重挂事件，不进本闸。
    """
    return conn.execute(
        "SELECT 1 FROM 孤儿重挂事件 WHERE child_pid=? LIMIT 1", (子号,)
    ).fetchone() is not None


def 咬券(conn: sqlite3.Connection, 子号: str, 写口: str, 期望父号: str | None = None) -> dict:
    """子再写核口：必须咬到边券，且边指纹与当前父子边对得上。

    无券 / 券父号与进程树父号不符 / 指纹不符 → 过继边券空，失败闭。
    调用方负责同票消化（子退出）或同票换券（再投）；本函数只读不写，
    保证「检查与写同票」由调用方 BEGIN IMMEDIATE 兜底。
    """
    kid = conn.execute(
        "SELECT * FROM 进程树 WHERE 进程号=?", (子号,)
    ).fetchone()
    if kid is None:
        raise 边券异常(f"子 {子号} 不在进程树，{写口} 拒")
    券 = _在劵(conn, 子号)
    if 券 is None:
        raise 边券异常(
            f"子 {子号} 再写（{写口}）无在劵边券：无券不得漂父号并维持过继绿"
        )
    期望 = 期望父号 if 期望父号 is not None else kid["父进程号"]
    if 券["新父号"] != 期望:
        raise 边券异常(
            f"边券新父号 {券['新父号']} 与当前父号 {期望} 不符：父号漂回即过继边券空"
        )
    重算纹 = 边纹(子号, 期望)
    if 券["边指纹"] != 重算纹:
        raise 边券异常(
            f"边指纹不符：券={券['边指纹']} 现算={重算纹}（{边纹名} 原料只许进程号）"
        )
    return dict(券)


def 消化在劵(conn: sqlite3.Connection, 子号: str, 时刻: str | None = None) -> None:
    """子退出消化边券：同票把在劵边券置「已消化」。"""
    conn.execute(
        "UPDATE 过继边券表 SET 状态='已消化', 消化时=? "
        "WHERE 子号=? AND 状态='在劵'",
        (时刻 or 现在(), 子号),
    )


def 记拒账(
    conn: sqlite3.Connection,
    子号: str,
    写口: str,
    说明: str,
    请求父号: str = "",
    码: str = 错误码,
    时刻: str | None = None,
) -> None:
    """进程树编辑框提交整拒 / 无券再写：丢弃写入并记过继边券空拒账（独立小票）。"""
    conn.execute(
        "INSERT INTO 过继边券拒账(子号,请求父号,写口,码,说明,时刻) "
        "VALUES(?,?,?,?,?,?)",
        (子号, 请求父号, 写口, 码, 说明, 时刻 or 现在()),
    )
    conn.commit()


def 父号粘住(conn: sqlite3.Connection, 子号: str, 父号快照: str) -> bool:
    """断言脚本「父号粘住」：当前进程树父号必须等于过继成功瞬间快照。"""
    row = conn.execute(
        "SELECT 父进程号 FROM 进程树 WHERE 进程号=?", (子号,)
    ).fetchone()
    return row is not None and row["父进程号"] == 父号快照


def 过继徽(conn: sqlite3.Connection, 子号: str) -> bool:
    """过继徽绿 = 有在劵边券且边指纹与当前父子边一致；无券不得绿。"""
    kid = conn.execute(
        "SELECT 父进程号 FROM 进程树 WHERE 进程号=?", (子号,)
    ).fetchone()
    if kid is None:
        return False
    券 = _在劵(conn, 子号)
    if 券 is None:
        return False
    return 券["新父号"] == kid["父进程号"] and 券["边指纹"] == 边纹(子号, kid["父进程号"])


def _过继子列表(conn: sqlite3.Connection) -> list[str]:
    """过继子名册取基座 orph_relink 重挂事件（只作名册，不顶券）。

    不能只查边券表：揭券正是把券行抹掉，只查券表会让「过继边券空」的子从核证
    页面隐身、页角照不到缺口。券真相（券有无/边纹/过继徽）仍只钉边券表一处。
    """
    return [
        r["child_pid"]
        for r in conn.execute(
            "SELECT DISTINCT child_pid FROM 孤儿重挂事件 ORDER BY child_pid"
        ).fetchall()
    ]


def 查现场(conn, 键: str | None = None) -> dict:
    """核证口：核证字段含子号、新父号、边指纹、券有无、过继徽、核对段。"""
    if conn is None:
        return {
            "证明": [],
            "闸口": "过继后再写须咬边券（边券同票）",
            "接写": False,
            "nn": "23",
            "kind": "reparent-edge",
            "valid": False,
            "错误码": 错误码,
            "页角": 错误文案,
        }
    rows = [
        dict(r)
        for r in conn.execute(
            "SELECT * FROM 过继边券表 ORDER BY 编号 DESC LIMIT 40"
        ).fetchall()
    ]
    拒账 = [
        dict(r)
        for r in conn.execute(
            "SELECT * FROM 过继边券拒账 ORDER BY 编号 DESC LIMIT 20"
        ).fetchall()
    ]
    核证 = []
    for 子号 in _过继子列表(conn):
        kid = conn.execute(
            "SELECT 父进程号,态 FROM 进程树 WHERE 进程号=?", (子号,)
        ).fetchone()
        券 = _在劵(conn, 子号)
        当前父 = kid["父进程号"] if kid is not None else None
        绿 = 过继徽(conn, 子号)
        核证.append(
            {
                "子号": 子号,
                "新父号": 券["新父号"] if 券 else None,
                "当前父号": 当前父,
                "边指纹": 券["边指纹"] if 券 else None,
                "边纹算法": 边纹名,
                "券有无": bool(券),
                "券号": 券["券号"] if 券 else None,
                "过继徽": 绿,
                "核对段": 券["核对段"] if 券 else None,
                "父号粘住": (
                    券 is not None and 当前父 is not None and 券["新父号"] == 当前父
                ),
                "态": kid["态"] if kid is not None else None,
            }
        )
    if 键:
        rows = [r for r in rows if 键 in json.dumps(r, ensure_ascii=False)]
        核证 = [r for r in 核证 if 键 in json.dumps(r, ensure_ascii=False)]
    # 只对仍在跑的过继子判缺：已退出（僵尸/已收）的子边券已同票消化，不算缺口。
    有缺 = any(
        (not r["券有无"] or not r["过继徽"]) and r["态"] == "运行" for r in 核证
    )
    return {
        "证明": rows,
        "拒账": 拒账,
        "核证": 核证,
        "闸口": "过继后再写须咬边券（边券同票）",
        "收口轴": "边券同票",
        "废弃轴": "半截父缺口（禁双开，仅分箱留箱）",
        "接写": False,
        "nn": "23",
        "kind": "reparent-edge",
        "边纹算法": 边纹名,
        "券前缀": 券前缀,
        "错误码": 错误码 if 有缺 else None,
        "页角": 错误文案 if 有缺 else "边券齐",
        "页角同向": 有缺,
        "valid": not 有缺,
    }


def 登记证明(conn, **kwargs) -> str:
    """兼容旧调用名：真实落券走 同票落券；此处不允许旁路造券，返回空串。"""
    return ""


def 过继后再写放行(conn, 键: str = "") -> bool:
    """旧假闸改真语义：无连接不放行；有连接时按在劵边券判，无券一律 False（失败闭）。"""
    if conn is None:
        return False
    if not 键:
        return False
    return _在劵(conn, 键) is not None


def 巡检包(payload: dict | None = None) -> dict:
    base = {
        "kind": "reparent-edge",
        "nn": "23",
        "linked": True,
        "enforce": True,
        "收口轴": "边券同票",
        "边纹算法": 边纹名,
        "券前缀": 券前缀,
        "错误码": 错误码,
        "错误文案": 错误文案,
    }
    if payload:
        base.update(payload)
    return base


def 现场摘要() -> dict:
    return {
        "nn": "23",
        "mod": "过继边券",
        "table": "过继边券表",
        "收口轴": "边券同票",
        "边纹算法": 边纹名,
        "券前缀": 券前缀,
    }


"""assert_reparent_atomic.py —— 空桩 06「孤儿过继撕裂」原子性自动化。

跑法（纯标准库 + 本仓 app 模块）：
    python3 -I backend/tests/assert_reparent_atomic.py
    python3 -m unittest backend.tests.assert_reparent_atomic -v

定死的正确性：
- 父退出提交与全部改挂写同票同成败；哈希对不上整票撤回，缺 orph- 灯不亮；
- 父退窗口外/窗口内的改挂抢锁失败闭（ORPHAN_SPLIT）；
- 半截改挂回滚后孩子仍指旧父、父态灯不翻；
- 只翻父态灯非法；覆盖比分母取退出瞬间原子快照，事后 fork 不计入；
- 无子父退（orphan_none/）直接过；收尸验禁误报已收。
"""

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path


_BACKEND = Path(__file__).resolve().parent.parent
if str(_BACKEND) not in sys.path:
    sys.path.insert(0, str(_BACKEND))
_FIX根 = _BACKEND.parent / "fixtures" / "06-orphan-reparent-tear"


os.environ["数据目录"] = tempfile.mkdtemp(prefix="reapbay-orphan-")

from app import seed  
from app import db as _db  
from app.db import 连接  
from app.modules import 孤儿过继撕裂 as 裂  
from app.modules import 进程信号收尸  

ORPHAN_SPLIT = 裂.错误码
三子 = ["pX", "pY", "pZ"]


def _新库() -> None:
    """每个用例换一个空目录，强制全新建表（含 ALTER 补列路径）。"""
    d = tempfile.mkdtemp(prefix="reapbay-orphan-case-")
    _db.库路径 = Path(d) / "收尸湾.db"
    os.environ["数据目录"] = d


def 建三户(c, 父="pP", 前缀="p"):
    """父挂三子（至少三子齐集）；默认子号 pX/pY/pZ，多户时给前缀避撞号。"""
    kids = [前缀 + s for s in ("X", "Y", "Z")]
    进程信号收尸.登记进程(c, 父, "裂父", "1")
    for k in kids:
        进程信号收尸.登记进程(c, k, "裂子-" + k, 父)
    return 父


class 原子过继(unittest.TestCase):
    def setUp(self):
        _新库()
        seed.初始化库()
        c = 连接()
        进程信号收尸.演示复位(c)
        c.close()

    
    def test_父退同票齐集改挂(self):
        c = 连接()
        父 = 建三户(c)
        票 = 裂.父退出(c, 父, 0)
        self.assertTrue(票["ok"])
        self.assertEqual(票["原子数"], 3)
        self.assertEqual(票["事件数"], 3)
        
        for k in 三子:
            r = c.execute("SELECT 父进程号,态 FROM 进程树 WHERE 进程号=?", (k,)).fetchone()
            self.assertEqual(r["父进程号"], "1")
            self.assertEqual(r["态"], "运行")
        
        p = c.execute("SELECT 态 FROM 进程树 WHERE 进程号=?", (父,)).fetchone()
        self.assertEqual(p["态"], "僵尸")
        账 = c.execute("SELECT orphan_closure_hash FROM 退出账 WHERE 进程号=?", (父,)).fetchone()
        self.assertEqual(len(账["orphan_closure_hash"]), 64)
        
        v = 裂.撕裂校验(c, 父)
        self.assertTrue(v["valid"])
        self.assertTrue(v["父退灯"])
        self.assertEqual(v["父进程号"], 父)
        self.assertEqual(v["齐集哈希"], "齐")
        self.assertEqual(v["哈希臂"], "齐")
        self.assertEqual(v["事件臂"], "齐")
        self.assertEqual(v["事件数"], 3)
        self.assertEqual(v["原子数"], 3)
        self.assertEqual(v["已改挂数"], 3)
        self.assertEqual(v["覆盖比"], 1.0)
        self.assertEqual(v["撕裂点"], [])
        self.assertEqual(len(v["闭包哈希短码"]), 12)
        
        evs = v["事件流"]
        self.assertEqual([e["seq"] for e in evs], [1, 2, 3])
        self.assertEqual([e["child_pid"] for e in evs], 三子)
        for e in evs:
            self.assertTrue(e["事件号"].startswith("orph-"))
            self.assertEqual(e["old_ppid"], 父)
            self.assertEqual(e["new_ppid"], "1")
            for f in ("child_pid", "old_ppid", "new_ppid", "seq"):
                self.assertIn(f, e)
        c.close()

    
    def test_半截改挂整票撤回(self):
        c = 连接()
        父 = 建三户(c)
        with self.assertRaises(裂.过继异常) as cm:
            裂.父退出(c, 父, 1, 故障注入="改挂半截")
        self.assertEqual(cm.exception.错误码, ORPHAN_SPLIT)
        
        p = c.execute("SELECT 态 FROM 进程树 WHERE 进程号=?", (父,)).fetchone()
        self.assertEqual(p["态"], "运行")
        self.assertEqual(
            c.execute("SELECT COUNT(*) n FROM 退出账 WHERE 进程号=?", (父,)).fetchone()["n"], 0
        )
        self.assertEqual(c.execute("SELECT COUNT(*) n FROM 孤儿重挂事件").fetchone()["n"], 0)
        self.assertEqual(
            c.execute("SELECT COUNT(*) n FROM 过继窗口锁").fetchone()["n"], 0
        )
        
        for k in 三子:
            r = c.execute("SELECT 父进程号 FROM 进程树 WHERE 进程号=?", (k,)).fetchone()
            self.assertEqual(r["父进程号"], 父, "半截回滚后孩子仍指原父")
        c.close()

    
    def test_抹哈希灯不亮(self):
        c = 连接()
        父 = 建三户(c)
        裂.父退出(c, 父, 0)
        裂.演示撕裂(c, 父, "抹哈希")
        v = 裂.撕裂校验(c, 父)
        self.assertFalse(v["valid"])
        self.assertFalse(v["父退灯"])
        self.assertNotEqual(v["哈希臂"], "齐")
        self.assertEqual(v["错误码"], ORPHAN_SPLIT)
        c.close()

    
    def test_抹事件灯不亮(self):
        c = 连接()
        父 = 建三户(c)
        裂.父退出(c, 父, 0)
        裂.演示撕裂(c, 父, "抹事件")
        v = 裂.撕裂校验(c, 父)
        self.assertFalse(v["valid"])
        self.assertFalse(v["父退灯"])
        self.assertEqual(v["哈希臂"], "齐")
        self.assertEqual(v["事件臂"], "缺")
        self.assertEqual(v["事件数"], 0)
        self.assertEqual(sorted(v["缺事件"]), sorted(三子))
        c.close()

    
    def test_裸翻父态灯非法(self):
        c = 连接()
        父 = 建三户(c)
        裂.父退出(c, 父, 0)
        裂.演示撕裂(c, 父, "裸翻灯")
        p = c.execute("SELECT 态 FROM 进程树 WHERE 进程号=?", (父,)).fetchone()
        self.assertEqual(p["态"], "僵尸")  
        v = 裂.撕裂校验(c, 父)
        self.assertFalse(v["valid"])
        self.assertFalse(v["父退灯"])
        self.assertIn("只翻父态灯", "".join(v["说明"]))
        c.close()

    
    def test_砍半覆盖比与撕裂点(self):
        c = 连接()
        父 = 建三户(c)
        裂.父退出(c, 父, 0)
        裂.演示撕裂(c, 父, "砍半")
        v = 裂.撕裂校验(c, 父)
        self.assertFalse(v["valid"])
        self.assertFalse(v["父退灯"])
        self.assertEqual(v["原子数"], 3)
        
        self.assertEqual(v["已改挂数"], 2)
        self.assertAlmostEqual(v["覆盖比"], 2 / 3)
        self.assertEqual(len(v["撕裂点"]), 1)
        回指 = [
            r["进程号"]
            for r in c.execute(
                "SELECT 进程号 FROM 进程树 WHERE 父进程号=? ORDER BY 进程号", (父,)
            ).fetchall()
        ]
        self.assertEqual(len(回指), 1)
        c.close()

    
    def test_无子父退直接过(self):
        c = 连接()
        进程信号收尸.登记进程(c, "pN", "无子父", "1")
        票 = 裂.父退出(c, "pN", 0)
        self.assertEqual(票["原子数"], 0)
        self.assertEqual(票["事件数"], 0)
        v = 裂.撕裂校验(c, "pN")
        self.assertTrue(v["valid"])
        self.assertTrue(v["父退灯"])
        self.assertEqual(v["覆盖比"], 1.0)
        self.assertEqual(v["撕裂点"], [])
        self.assertEqual(v["事件臂"], "齐")
        c.close()

    
    def test_窗口内改挂抢锁顶回(self):
        c = 连接()
        父 = 建三户(c)
        进程信号收尸.登记进程(c, "pO", "外人", "1")
        票号 = 裂.插窗口锁(c, 父)
        c.commit()
        try:
            with self.assertRaises(裂.过继异常) as cm:
                裂.抢占改挂(c, "pX", "pO")
            self.assertEqual(cm.exception.错误码, ORPHAN_SPLIT)
            
            r = c.execute("SELECT 父进程号 FROM 进程树 WHERE 进程号='pX'").fetchone()
            self.assertEqual(r["父进程号"], 父)
        finally:
            裂.拔窗口锁(c, 父)
            c.commit()
        
        ok = 裂.抢占改挂(c, "pX", "pO")
        self.assertTrue(ok["ok"])
        self.assertEqual(ok["new_ppid"], "pO")
        
        
        父2 = 建三户(c, 父="pQ", 前缀="pQ")
        裂.父退出(c, 父2, 0)
        裂.演示撕裂(c, 父2, "砍半")
        撕裂子 = 裂.撕裂校验(c, 父2)["撕裂点"]
        self.assertTrue(撕裂子)
        with self.assertRaises(裂.过继异常) as cm2:
            裂.抢占改挂(c, 撕裂子[0], "pO")
        self.assertEqual(cm2.exception.错误码, ORPHAN_SPLIT)
        c.close()

    
    def test_双连接写锁串行(self):
        import sqlite3

        c = 连接()
        父 = 建三户(c)
        c2 = 连接()
        撞 = {}

        def 窗口内(inner):
            
            try:
                inner.execute("BEGIN IMMEDIATE")
                撞["得锁"] = True
                inner.execute("ROLLBACK")
            except sqlite3.OperationalError:
                撞["得锁"] = False

        裂.父退出(c, 父, 0, 窗口内回调=窗口内)
        self.assertIs(撞["得锁"], False)
        c2.close()
        c.close()

    
    def test_事后fork不入原子快照(self):
        c = 连接()
        父 = 建三户(c)
        裂.父退出(c, 父, 0)
        
        ts = 裂.现在()
        c.execute(
            "INSERT INTO 进程树(进程号,父进程号,名,态,信号掩码,入树时,更新时) "
            "VALUES(?,?,?,'运行','',?,?)",
            ("pLate", 父, "事后子", ts, ts),
        )
        c.commit()
        v = 裂.撕裂校验(c, 父)
        self.assertTrue(v["valid"])
        self.assertEqual(v["原子数"], 3)  
        self.assertEqual(v["覆盖比"], 1.0)
        self.assertIn("pLate", v["事后子"])
        self.assertNotIn("pLate", v["撕裂点"])
        c.close()

    
    def test_收尸验禁误报已收(self):
        c = 连接()
        父 = 建三户(c)
        裂.父退出(c, 父, 0)
        进程信号收尸.收割僵尸(c, 父)
        v = 进程信号收尸.校验收尸(c)
        self.assertTrue(v["valid"], "已收父不得被收尸验误报")
        self.assertEqual(v["僵尸数"], 0)
        self.assertEqual(v["待收数"], 0)
        self.assertEqual(v["幽灵僵尸无队"], [])
        self.assertEqual(v["队列无对应僵尸"], [])
        
        t = 裂.撕裂校验(c, 父)
        self.assertTrue(t["valid"])
        self.assertTrue(t["父退灯"])
        c.close()

    
    def test_闭包哈希与夹具互证(self):
        c = 连接()
        父 = 建三户(c)
        裂.父退出(c, 父, 0)
        v = 裂.撕裂校验(c, 父)
        full, short = 裂.闭包哈希(父, 三子)
        self.assertEqual(v["闭包哈希"], full)
        self.assertEqual(v["闭包哈希短码"], short)
        
        jf = _FIX根 / "closure_hash_exit" / "期望.json"
        期 = json.loads(Path(jf).read_text(encoding="utf-8"))
        self.assertEqual(期["闭包哈希短码"], short)
        self.assertEqual(期["事件数"], 3)
        ev = 期["事件流"][0]
        for f in ("child_pid", "old_ppid", "new_ppid", "seq"):
            self.assertIn(f, ev)
        c.close()

    
    def test_改挂与父退竞争失败闭(self):
        c = 连接()
        父 = 建三户(c)
        进程信号收尸.登记进程(c, "pO", "外人", "1")
        
        裂.父退出(c, 父, 0)
        裂.演示撕裂(c, 父, "砍半")
        撕裂子 = 裂.撕裂校验(c, 父)["撕裂点"]
        self.assertTrue(撕裂子)
        before = c.execute(
            "SELECT 父进程号 FROM 进程树 WHERE 进程号=?", (撕裂子[0],)
        ).fetchone()["父进程号"]
        with self.assertRaises(裂.过继异常) as cm:
            裂.抢占改挂(c, 撕裂子[0], "pO")
        self.assertEqual(cm.exception.错误码, ORPHAN_SPLIT)
        
        after = c.execute(
            "SELECT 父进程号 FROM 进程树 WHERE 进程号=?", (撕裂子[0],)
        ).fetchone()["父进程号"]
        self.assertEqual(before, after)
        c.close()


if __name__ == "__main__":
    unittest.main(verbosity=2)

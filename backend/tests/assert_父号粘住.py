"""assert_父号粘住.py —— 空桩 23「过继边券」自动化（断言脚本：父号粘住）。

跑法（纯标准库 + 本仓 app 模块）：
    python3 -I backend/tests/assert_父号粘住.py
    PYTHONPATH=backend python3 -I -m unittest discover -s backend/tests -p 'assert_父号粘住.py'

钉死的正确性（只盯过继落成后的子再写闸）：
- 过继成功同票落边券：子号/新父号/边纹(子号|新父号)/券时齐，券号「过边-」前缀；
- 过继对外成功后子再写核口必须咬券：子退出 / 子再投无券或父号漂回 → 过继边券空，
  无券不得漂父号并维持过继绿（失败闭，父号字段一笔不动）；
- 揭券（删在劵边券）后再退子：拒且父号不漂、过继徽灭；坏例夹具后缀「漂父」对照；
- 好例夹具后缀「粘父」：过继成功瞬间父号快照入夹具，全用例比对快照；
- 哨兵页只读旁注：哨兵号 '1' 可作新父进程号，哨兵文案/券号段不得进入边纹原料；
  哨兵号不得顶替边券（过继到哨兵仍要落券，不能拿 '1' 当券）；
- 邻子边券贴甲（乙券给甲用）必须顶回；甲乙互塞退子，被塞入方父号停过继前；
- 腰斩边券：已写未提交掐断整票撤回，拉起父号回过继前水位；
- 进程树父号列只读：编辑框提交整拒并记过继边券空拒账；
- 错误码 REPARENT_EDGE_VOUCHER_EMPTY 不与 ORPHAN_SPLIT / 分桶券空混用。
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
_FIX根 = _BACKEND.parent / "fixtures" / "23-reparent-edge-voucher"

os.environ["数据目录"] = tempfile.mkdtemp(prefix="reapbay-edge-")

from app import seed
from app.db import 连接, 库路径
from app.modules import 孤儿过继撕裂 as 裂
from app.modules import 进程信号收尸
from app.modules import 过继边券 as 券


def _新库() -> None:
    d = tempfile.mkdtemp(prefix="reapbay-edge-case-")
    import app.db as _db
    _db.库路径 = Path(d) / "收尸湾.db"
    os.environ["数据目录"] = d


def 建户(c, 父="pP", 子=("pX", "pY", "pZ"), 外人=("pO",)):
    进程信号收尸.登记进程(c, 父, "裂父", "1")
    for k in 子:
        进程信号收尸.登记进程(c, k, "裂子-" + k, 父)
    for o in 外人:
        进程信号收尸.登记进程(c, o, "外人-" + o, "1")


class 父号粘住(unittest.TestCase):
    def setUp(self):
        _新库()
        seed.初始化库()
        c = 连接()
        进程信号收尸.演示复位(c)
        c.close()

    def _父号(self, c, pid):
        return c.execute(
            "SELECT 父进程号 FROM 进程树 WHERE 进程号=?", (pid,)
        ).fetchone()["父进程号"]

    # ---------- 好例：过继后再退子（路径标签 粘父） ----------

    def test_过继成功同票落边券_粘父(self):
        c = 连接()
        建户(c)
        票 = 裂.父退出(c, "pP", 0)
        self.assertEqual(票["边券数"], 3)
        for k in ("pX", "pY", "pZ"):
            r = c.execute(
                "SELECT * FROM 过继边券表 WHERE 子号=? AND 状态='在劵'", (k,)
            ).fetchone()
            self.assertIsNotNone(r, "过继成功必须同票落边券")
            self.assertTrue(r["券号"].startswith("过边-"), "边券号前缀必须是「过边-」")
            self.assertEqual(r["新父号"], "1")
            self.assertEqual(r["边指纹"], 券.边纹(k, "1"))
            self.assertEqual(r["边指纹"], f"{k}|1", "边纹=规范化串 子号|新父号")
            self.assertTrue(r["券时"])
            self.assertEqual(r["核对段"], 券.核对段(k, "1", r["券号"], r["边指纹"]))
            # 父号粘住：进程树父号与边券新父号同向
            self.assertTrue(券.父号粘住(c, k, "1"))
            self.assertEqual(self._父号(c, k), "1")
            self.assertTrue(券.过继徽(c, k))
        c.close()

    def test_好例过继后再退子_券消化父号不漂_粘父(self):
        c = 连接()
        建户(c)
        裂.父退出(c, "pP", 0)
        快照 = {k: self._父号(c, k) for k in ("pX", "pY", "pZ")}
        # 子 pX 再写核口（退出）：必须咬券，同票消化
        票 = 裂.父退出(c, "pX", 0)
        self.assertEqual(票["子退出券消化"][:2], "过边")
        券行 = c.execute(
            "SELECT 状态,消化时 FROM 过继边券表 WHERE 子号='pX' ORDER BY 编号 DESC LIMIT 1"
        ).fetchone()
        self.assertEqual(券行["状态"], "已消化")
        self.assertTrue(券行["消化时"])
        self.assertEqual(self._父号(c, "pX"), 快照["pX"], "好例退子后父号粘住不漂旧")
        # 其余兄弟券仍在
        self.assertTrue(券.有在劵(c, "pY"))
        self.assertTrue(券.过继徽(c, "pY"))
        c.close()

    def test_揭券后再退子_拒且父号不漂_漂父(self):
        c = 连接()
        建户(c)
        裂.父退出(c, "pP", 0)
        快照 = self._父号(c, "pX")
        # 揭券：删掉 pX 的在劵边券（模拟边券未落/被抹）
        c.execute("DELETE FROM 过继边券表 WHERE 子号='pX' AND 状态='在劵'")
        c.commit()
        self.assertFalse(券.过继徽(c, "pX"), "无券过继徽必须灭，不得维持过继绿")
        with self.assertRaises(券.边券异常) as cm:
            裂.父退出(c, "pX", 0)
        self.assertEqual(cm.exception.错误码, 券.错误码)
        self.assertIn(券.错误文案, str(cm.exception))
        # 失败闭：父号停在过继刚成水位，不漂回旧父 pP
        self.assertEqual(self._父号(c, "pX"), 快照)
        self.assertNotEqual(self._父号(c, "pX"), "pP")
        态 = c.execute("SELECT 态 FROM 进程树 WHERE 进程号='pX'").fetchone()["态"]
        self.assertEqual(态, "运行", "被拒后子态不得翻僵尸")
        c.close()

    def test_揭券后再投_按拍中边券臂收口_漂父(self):
        c = 连接()
        建户(c)
        裂.父退出(c, "pP", 0)
        快照 = self._父号(c, "pX")
        c.execute("DELETE FROM 过继边券表 WHERE 子号='pX' AND 状态='在劵'")
        c.commit()
        # 边券同票拍板臂：揭券后的再投同样必须咬券，无券 → 过继边券空整拒，
        # 不许走「无券正门补券」旁路（那等于无券也能漂父号）。
        with self.assertRaises(券.边券异常) as cm:
            裂.抢占改挂(c, "pX", "pO")
        self.assertEqual(cm.exception.错误码, 券.错误码)
        self.assertEqual(self._父号(c, "pX"), 快照, "坏例再投被拒父号停过继刚成水位")
        self.assertFalse(券.有在劵(c, "pX"), "被拒不得补发边券")
        # 退回旧父 pP（已僵尸）走撕裂态 ORPHAN_SPLIT 顶回，错码不混用
        with self.assertRaises(裂.过继异常) as cm2:
            裂.抢占改挂(c, "pY", "pP")
        self.assertEqual(cm2.exception.错误码, 裂.错误码)
        self.assertEqual(self._父号(c, "pY"), 快照, "被顶回父号不漂")
        c.close()

    def test_持券再投咬券_同票换券父号粘新父(self):
        c = 连接()
        建户(c)
        裂.父退出(c, "pP", 0)
        r = 裂.抢占改挂(c, "pX", "pO")
        self.assertEqual(r["new_ppid"], "pO")
        self.assertEqual(self._父号(c, "pX"), "pO")
        # 旧券消化、新券在劵，单子在劵唯一索引不破
        状态 = [
            dict(x)
            for x in c.execute(
                "SELECT 状态,新父号 FROM 过继边券表 WHERE 子号='pX' ORDER BY 编号"
            ).fetchall()
        ]
        self.assertEqual([x["状态"] for x in 状态], ["已消化", "在劵"])
        self.assertEqual(状态[-1]["新父号"], "pO")
        self.assertEqual(状态[-1]["新父号"], self._父号(c, "pX"))
        self.assertTrue(券.过继徽(c, "pX"))
        # 再再投仍须咬券
        r2 = 裂.抢占改挂(c, "pX", "1")
        self.assertEqual(r2["边指纹"], "pX|1")
        self.assertTrue(券.过继徽(c, "pX"))
        c.close()

    def test_父号漂回时咬券失败闭(self):
        c = 连接()
        建户(c)
        裂.父退出(c, "pP", 0)
        快照 = self._父号(c, "pX")
        # 手改进程树父号漂回旧父（模拟半截父缺口，本刀禁止双开）
        c.execute("UPDATE 进程树 SET 父进程号='pP' WHERE 进程号='pX'")
        c.commit()
        with self.assertRaises(券.边券异常) as cm:
            裂.父退出(c, "pX", 0)
        self.assertEqual(cm.exception.错误码, 券.错误码)
        self.assertEqual(self._父号(c, "pX"), "pP", "失败闭不写字段")
        # 再投口：漂回僵尸旧父先撞撕裂态闸（ORPHAN_SPLIT），同样失败闭、父号不漂
        with self.assertRaises((券.边券异常, 裂.过继异常)):
            裂.抢占改挂(c, "pX", "pO")
        self.assertEqual(self._父号(c, "pX"), "pP")
        c.close()

    def test_邻子边券贴甲_顶回(self):
        c = 连接()
        建户(c)
        裂.父退出(c, "pP", 0)
        # 乙(pY)的券贴到甲(pX)名下不可能（券按子号钉），改用手抹 pX 券后
        # 任何再写都不得拿 pY 的券顶替
        c.execute("DELETE FROM 过继边券表 WHERE 子号='pX' AND 状态='在劵'")
        c.commit()
        with self.assertRaises(券.边券异常):
            券.咬券(c, "pX", 写口="邻券顶替测试")
        # 邻子 pY 自己的券仍绿，互不串
        self.assertTrue(券.过继徽(c, "pY"))
        c.close()

    def test_哨兵号不得顶替边券(self):
        c = 连接()
        建户(c)
        裂.父退出(c, "pP", 0)
        # 过继到哨兵仍落了真券，'1' 只是新父进程号不是券
        r = c.execute(
            "SELECT 券号,边指纹 FROM 过继边券表 WHERE 子号='pX' AND 状态='在劵'"
        ).fetchone()
        self.assertTrue(r["券号"].startswith("过边-"))
        self.assertNotEqual(r["券号"], "1")
        self.assertEqual(r["边指纹"], "pX|1")
        # 哨兵文案禁入边纹原料
        with self.assertRaises(券.边券异常):
            券.边纹("pX", "哨兵")
        with self.assertRaises(券.边券异常):
            券.边纹("过边-xxx", "1")
        c.close()

    def test_腰斩边券_整票撤回父号回过继前(self):
        c = 连接()
        建户(c)
        with self.assertRaises(券.边券异常) as cm:
            裂.父退出(c, "pP", 0, 故障注入="腰斩边券")
        self.assertEqual(cm.exception.错误码, 券.错误码)
        # 整票撤回：父仍运行、子仍指旧父、无券、无退出账、无事件
        self.assertEqual(
            c.execute("SELECT 态 FROM 进程树 WHERE 进程号='pP'").fetchone()["态"],
            "运行",
        )
        for k in ("pX", "pY", "pZ"):
            self.assertEqual(self._父号(c, k), "pP", "腰斩拉起父号回过继前")
        self.assertEqual(
            c.execute("SELECT COUNT(*) n FROM 过继边券表").fetchone()["n"], 0
        )
        self.assertEqual(
            c.execute("SELECT COUNT(*) n FROM 退出账").fetchone()["n"], 0
        )
        c.close()

    def test_再投腰斩_父号停过继刚成水位(self):
        c = 连接()
        建户(c)
        裂.父退出(c, "pP", 0)
        快照 = self._父号(c, "pX")  # 1
        with self.assertRaises(券.边券异常):
            裂.抢占改挂(c, "pX", "pO", 故障注入="腰斩边券")
        self.assertEqual(self._父号(c, "pX"), 快照, "再投腰斩父号退回过继刚成水位")
        # 旧券仍在劵（同票撤回，消化也回滚）
        self.assertTrue(券.过继徽(c, "pX"))
        c.close()

    def test_进程树父号列编辑框提交整拒(self):
        c = 连接()
        建户(c)
        裂.父退出(c, "pP", 0)
        快照 = self._父号(c, "pX")
        # 模拟路由 /进程树/父号编辑：直接丢弃 + 记拒账
        券.记拒账(
            c, "pX", "进程树父号编辑框", "整拒测试", 请求父号="pP"
        )
        self.assertEqual(self._父号(c, "pX"), 快照)
        拒 = c.execute(
            "SELECT * FROM 过继边券拒账 ORDER BY 编号 DESC LIMIT 1"
        ).fetchone()
        self.assertEqual(拒["码"], 券.错误码)
        self.assertEqual(拒["子号"], "pX")
        self.assertEqual(拒["请求父号"], "pP")
        # 禁止下拉选哨兵顶替：请求改成哨兵号同样整拒
        券.记拒账(c, "pX", "进程树父号编辑框", "哨兵顶替整拒", 请求父号="1")
        self.assertEqual(self._父号(c, "pX"), 快照)
        c.close()

    def test_错码不与分桶券空混用(self):
        self.assertEqual(券.错误码, "REPARENT_EDGE_VOUCHER_EMPTY")
        self.assertNotEqual(券.错误码, 裂.错误码)
        self.assertTrue(券.新券号().startswith("过边-"))
        self.assertNotIn("桶", 券.券前缀)

    def test_边纹规范化与核对段(self):
        self.assertEqual(券.边纹("pX", "1"), "pX|1")
        self.assertEqual(券.边纹(" pX ", " 1 "), "pX|1", "NFKC+strip 规范化")
        段 = 券.核对段("pX", "1", "过边-abc", "pX|1")
        self.assertEqual(len(段), 10)
        self.assertTrue(all(ch in "0123456789abcdef" for ch in 段))
        with self.assertRaises(券.边券异常):
            券.边纹("", "1")

    def test_核证口字段齐(self):
        c = 连接()
        建户(c)
        裂.父退出(c, "pP", 0)
        v = 券.查现场(c)
        self.assertTrue(v["valid"])
        self.assertEqual(v["收口轴"], "边券同票")
        self.assertIn("半截父缺口", v["废弃轴"])
        self.assertEqual(v["页角"], "边券齐")
        行 = {r["子号"]: r for r in v["核证"]}
        for k in ("pX", "pY", "pZ"):
            r = 行[k]
            for f in ("子号", "新父号", "边指纹", "券有无", "过继徽", "核对段"):
                self.assertIn(f, r, "核证字段必须含六件套")
            self.assertTrue(r["券有无"])
            self.assertTrue(r["过继徽"])
            self.assertEqual(r["新父号"], "1")
            self.assertEqual(r["边指纹"], f"{k}|1")
        c.close()

    def test_收尸验联动边券缺口(self):
        c = 连接()
        建户(c)
        裂.父退出(c, "pP", 0)
        self.assertTrue(进程信号收尸.校验收尸(c)["valid"])
        c.execute("DELETE FROM 过继边券表 WHERE 子号='pY'")
        c.commit()
        v = 进程信号收尸.校验收尸(c)
        self.assertFalse(v["valid"])
        self.assertIn("pY", v["过继边券缺口"])
        self.assertEqual(v["过继边券错码"], 券.错误码)
        c.close()

    def test_好例夹具互证_粘父快照(self):
        f = _FIX根 / "好例_过继后再退子_粘父" / "期望.json"
        期 = json.loads(Path(f).read_text(encoding="utf-8"))
        c = 连接()
        建户(c)
        裂.父退出(c, "pP", 0)
        for k, 父 in 期["父号快照"].items():
            self.assertEqual(self._父号(c, k), 父, "父号粘住对照好例夹具快照")
            r = c.execute(
                "SELECT 边指纹 FROM 过继边券表 WHERE 子号=? AND 状态='在劵'", (k,)
            ).fetchone()
            self.assertEqual(r["边指纹"], 期["边指纹"][k])
        c.close()

    def test_坏例夹具互证_漂父对照(self):
        f = _FIX根 / "坏例_揭券后再投_漂父" / "期望.json"
        期 = json.loads(Path(f).read_text(encoding="utf-8"))
        c = 连接()
        建户(c)
        裂.父退出(c, "pP", 0)
        快照 = self._父号(c, 期["焦点子"])
        self.assertEqual(快照, 期["过继刚成父号快照"])
        c.execute(
            "DELETE FROM 过继边券表 WHERE 子号=? AND 状态='在劵'", (期["焦点子"],)
        )
        c.commit()
        with self.assertRaises(券.边券异常):
            裂.父退出(c, 期["焦点子"], 0)
        self.assertEqual(self._父号(c, 期["焦点子"]), 快照, "坏例只许对照漂回，实际不许漂")
        c.close()


if __name__ == "__main__":
    unittest.main(verbosity=2)

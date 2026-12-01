"""边券双线程对撞.py —— 空桩 23「过继边券」并发收口脚本。

跑法（纯标准库）：
    python3 -I backend/tests/边券双线程对撞.py

口径（边券同票收口轴，双线程演，禁单线程）：
- 子退出（咬券+消化）与子再投（咬券+换券）两线并发抢同一子的边券；
- BEGIN IMMEDIATE 串行化：一个赢一个失败闭，赢者整票齐，输者父号不漂、券不半截；
- 败方父号必须停在「过继刚成水位」；在劵边券始终恰好一张且边纹与父子边一致；
- 甲乙互塞：两线分别把对方的子塞给自己，被塞入方父号停过继前。

退出码：0 = 对撞收口如期；1 = 闸口漏人 / 出现半截券 / 父号漂。
"""

import json
import os
import sys
import tempfile
import threading
import time
from pathlib import Path

_BACKEND = Path(__file__).resolve().parent.parent
if str(_BACKEND) not in sys.path:
    sys.path.insert(0, str(_BACKEND))

os.environ.setdefault("数据目录", tempfile.mkdtemp(prefix="reapbay-edge-race-"))

from app import seed
from app.db import 连接
from app.modules import 孤儿过继撕裂 as 裂
from app.modules import 进程信号收尸
from app.modules import 过继边券 as 券


def 建户(c):
    进程信号收尸.登记进程(c, "pP", "裂父", "1")
    for k in ("pX", "pY"):
        进程信号收尸.登记进程(c, k, "裂子-" + k, "pP")
    进程信号收尸.登记进程(c, "pO", "外人", "1")
    进程信号收尸.登记进程(c, "pQ", "外人二", "1")


def 父号(c, pid):
    return c.execute(
        "SELECT 父进程号 FROM 进程树 WHERE 进程号=?", (pid,)
    ).fetchone()["父进程号"]


def 在劵数(c, pid):
    return c.execute(
        "SELECT COUNT(*) n FROM 过继边券表 WHERE 子号=? AND 状态='在劵'", (pid,)
    ).fetchone()["n"]


def 对撞_退出斗再投() -> dict:
    """确定性交错：一方持 BEGIN IMMEDIATE 写锁不放手，竞争方把 busy_timeout
    调到 300ms，必撞 SQLITE_BUSY 失败闭（不依赖启动栅栏的概率重叠）。
    正反向各演一次：退出持锁 / 再投持锁，分别核败方父号与券无半截。
    """
    报告项 = []

    def 一轮(持方: str) -> dict:
        seed.初始化库()
        c = 连接()
        进程信号收尸.演示复位(c)
        建户(c)
        裂.父退出(c, "pP", 0)
        水位 = 父号(c, "pX")  # '1'
        c.close()

        持锁 = threading.Event()
        结局 = {}

        def 退子线(竞争: bool):
            cc = 连接()
            if 竞争:
                cc.execute("PRAGMA busy_timeout=300")  # 竞争方等不起，撞 BUSY 即失败闭
            try:
                if 竞争:
                    持锁.wait()
                cc.execute("BEGIN IMMEDIATE")
                if not 竞争:
                    持锁.set()
                    time.sleep(0.8)  # 持锁方占住写窗，逼竞争方超时
                券.咬券(cc, "pX", 写口="子退出(对撞)")
                券.消化在劵(cc, "pX")
                cc.execute("UPDATE 进程树 SET 态='僵尸' WHERE 进程号='pX'")
                cc.execute("COMMIT")
                结局["退出"] = "赢"
            except Exception as e:  # noqa: BLE001
                try:
                    cc.execute("ROLLBACK")
                except Exception:
                    pass
                结局["退出"] = f"输({getattr(e, '错误码', type(e).__name__)})"
            finally:
                cc.close()

        def 再投线(竞争: bool):
            cc = 连接()
            if 竞争:
                cc.execute("PRAGMA busy_timeout=300")
            try:
                if 竞争:
                    持锁.wait()
                cc.execute("BEGIN IMMEDIATE")
                if not 竞争:
                    持锁.set()
                    time.sleep(0.8)
                券.咬券(cc, "pX", 写口="子再投(对撞)")
                券.同票落券(cc, "pX", "pO", "1")
                cc.execute("UPDATE 进程树 SET 父进程号='pO' WHERE 进程号='pX'")
                cc.execute("COMMIT")
                结局["再投"] = "赢"
            except Exception as e:  # noqa: BLE001
                try:
                    cc.execute("ROLLBACK")
                except Exception:
                    pass
                结局["再投"] = f"输({getattr(e, '错误码', type(e).__name__)})"
            finally:
                cc.close()

        if 持方 == "退出持锁":
            t1 = threading.Thread(target=退子线, args=(False,))
            t2 = threading.Thread(target=再投线, args=(True,))
        else:
            t1 = threading.Thread(target=再投线, args=(False,))
            t2 = threading.Thread(target=退子线, args=(True,))
        t1.start(); t2.start(); t1.join(); t2.join()

        c = 连接()
        当前父 = 父号(c, "pX")
        在劵 = 在劵数(c, "pX")
        态 = c.execute("SELECT 态 FROM 进程树 WHERE 进程号='pX'").fetchone()["态"]
        徽 = 券.过继徽(c, "pX")
        c.close()
        赢 = [k for k, v in 结局.items() if v == "赢"]
        输 = [k for k, v in 结局.items() if v != "赢"]
        轮 = {
            "持方": 持方,
            "结局": 结局,
            "恰好一赢": len(赢) == 1 and len(输) == 1,
            "败方失败闭": all("输(" in v for k, v in 结局.items() if k in 输),
            "无半截券": 在劵 <= 1,
            "当前父号": 当前父,
            "在劵券": 在劵,
            "子态": 态,
            "过继刚成水位": 水位,
        }
        # 败方父号必须停在过继刚成水位（退出持锁→父仍1；再投持锁→父被合法改 pO 且有券）
        if 持方 == "退出持锁":
            轮["败方父号不漂"] = 当前父 == 水位 and 态 == "僵尸" and 在劵 == 0
        else:
            轮["败方父号不漂"] = 当前父 == "pO" and 在劵 == 1 and 徽
        return 轮

    报告项.append(一轮("退出持锁"))
    报告项.append(一轮("再投持锁"))
    齐 = all(
        r["恰好一赢"] and r["败方失败闭"] and r["无半截券"] and r["败方父号不漂"]
        for r in 报告项
    )
    return {"场景": "子退出 vs 子再投 交错对撞（确定性持锁，正反向）", "各轮": 报告项, "收口": 齐}


def 对撞_甲乙互塞() -> dict:
    seed.初始化库()
    c = 连接()
    进程信号收尸.演示复位(c)
    建户(c)
    裂.父退出(c, "pP", 0)
    c.close()

    闸 = threading.Barrier(2)
    结局 = {}

    def 塞pX():
        cc = 连接()
        闸.wait()
        try:
            裂.抢占改挂(cc, "pX", "pQ")
            结局["甲塞pX"] = "赢"
        except Exception as e:  # noqa: BLE001
            结局["甲塞pX"] = f"输({getattr(e, '错误码', type(e).__name__)})"
        finally:
            cc.close()

    def 塞pY():
        cc = 连接()
        闸.wait()
        try:
            裂.抢占改挂(cc, "pY", "pO")
            结局["乙塞pY"] = "赢"
        except Exception as e:  # noqa: BLE001
            结局["乙塞pY"] = f"输({getattr(e, '错误码', type(e).__name__)})"
        finally:
            cc.close()

    t1 = threading.Thread(target=塞pX)
    t2 = threading.Thread(target=塞pY)
    t1.start(); t2.start()
    t1.join(); t2.join()

    c = 连接()
    报告 = {
        "场景": "甲乙互塞退子（不同子同票对撞）",
        "结局": 结局,
        "pX": {"父号": 父号(c, "pX"), "在劵券": 在劵数(c, "pX"), "徽": 券.过继徽(c, "pX")},
        "pY": {"父号": 父号(c, "pY"), "在劵券": 在劵数(c, "pY"), "徽": 券.过继徽(c, "pY")},
    }
    # 不同子互不阻塞：两笔都该成，各自父号与边券同向，被塞入方无半截
    报告["双票齐"] = (
        结局["甲塞pX"] == "赢"
        and 结局["乙塞pY"] == "赢"
        and 报告["pX"]["父号"] == "pQ"
        and 报告["pY"]["父号"] == "pO"
        and 报告["pX"]["在劵券"] == 1
        and 报告["pY"]["在劵券"] == 1
        and 报告["pX"]["徽"]
        and 报告["pY"]["徽"]
    )
    c.close()
    return 报告


def main() -> int:
    r1 = 对撞_退出斗再投()
    r2 = 对撞_甲乙互塞()
    print(json.dumps({"对撞一": r1, "对撞二": r2}, ensure_ascii=False, indent=2))
    ok = r1["收口"] and r2["双票齐"]
    if not ok:
        print("对撞收口失败闭：出现双开/半截券/父号漂", file=sys.stderr)
        return 1
    print("双线程对撞收口如期：交错败方失败闭、父号停过继刚成水位，边券无半截。")
    return 0


if __name__ == "__main__":
    sys.exit(main())

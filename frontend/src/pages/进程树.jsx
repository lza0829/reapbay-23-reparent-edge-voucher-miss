import React, { useEffect, useState } from "react";
import { 取, 递 } from "../api.js";
import Table from "../Table.jsx";

// 进程树父号列只读：改父号只许走过继边券同票口（/orphan/exit、/orphan/relink）。
// 编辑框提交事件直接丢弃，后端整拒并记「过继边券空」，父号字段一笔不动。
export default function 进程树() {
  const [rows, setRows] = useState([]);
  const [err, setErr] = useState("");
  const [拒讯, set拒讯] = useState("");
  const [编辑号, set编辑号] = useState("");
  const [请求父, set请求父] = useState("");
  const reload = () => 取("/进程树").then(setRows).catch((e) => setErr(String(e.message || e)));
  useEffect(() => {
    reload();
  }, []);
  const 加 = async () => {
    const n = String(Math.floor(Math.random() * 900) + 100);
    await 递("/进程树", { 进程号: n, 名: "demo-" + n, 父进程号: "1" });
    reload();
  };
  // 编辑框提交：不写进程树，直接走整拒口
  const 提交整拒 = async () => {
    if (!编辑号) return;
    try {
      const r = await 递("/进程树/父号编辑", { 进程号: 编辑号, 父进程号: 请求父 });
      set拒讯(
        `整拒 ${r.错误码}（${r.页角}）：父号未漂=${r.父号未漂}，当前父号=${r.当前父号}`
      );
      setErr("");
    } catch (e) {
      setErr(String(e.message || e));
    }
    set请求父("");
    reload();
  };
  return (
    <div>
      <h1 className="题">进程树</h1>
      <p className="述">
        哨兵进程号固定为 1。父号列只读——手改父号一律整拒；过继走同票边券口。
        脚注：边纹算法名「边纹」= 规范化串 子号|新父号，与核证新父号同向。
      </p>
      {err && <pre className="码">{err}</pre>}
      {拒讯 && <pre className="码" style={{ color: "var(--bad)" }}>{拒讯}</pre>}
      <div className="行">
        <button className="主钮" onClick={加}>
          登记演示进程
        </button>
        <button className="次" onClick={reload}>
          刷新
        </button>
      </div>
      <div className="行">
        <input
          value={编辑号}
          onChange={(e) => set编辑号(e.target.value)}
          placeholder="要手改的进程号"
        />
        {/* 禁止下拉选哨兵顶替：普通输入框，且提交即整拒 */}
        <input
          value={请求父}
          onChange={(e) => set请求父(e.target.value)}
          placeholder="请求父号（提交整拒，不写入）"
        />
        <button className="次" onClick={提交整拒}>
          提交父号编辑（整拒演示）
        </button>
      </div>
      <Table
        columns={[
          { key: "进程号", title: "进程号" },
          { key: "名", title: "名" },
          {
            key: "父进程号",
            // 只读列：纯文本渲染，无输入控件
            title: "父进程号（只读）",
            render: (r) => r.父进程号 || "—",
          },
          {
            key: "态",
            title: "态",
            className: (r) => (r.态 === "僵尸" ? "僵" : r.态 === "已收" ? "收" : "跑"),
          },
          { key: "信号掩码", title: "信号掩码", render: (r) => r.信号掩码 || "∅" },
          { key: "入树时", title: "入树时" },
          { key: "更新时", title: "更新时" },
        ]}
        rows={rows}
      />
      <p className="述" style={{ marginTop: "0.6rem", fontSize: "0.8rem" }}>
        脚注 · 边纹：子号|新父号（NFKC+strip，原料只许进程号；哨兵文案、券号段「过边-」禁入料）。
        哨兵页父号旁注只读，点选不写边指纹。
      </p>
    </div>
  );
}

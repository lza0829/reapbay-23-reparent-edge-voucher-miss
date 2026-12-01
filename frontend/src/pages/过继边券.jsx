import React, { useEffect, useState } from "react";
import { 取 } from "../api.js";
import Table from "../Table.jsx";

// 空桩 23 过继边券核证：边券真相只钉 过继边券表 一处。
// 核证字段含子号、新父号、边指纹、券有无、过继徽、核对段（六件套）。
export default function 页过继边券() {
  const [rows, setRows] = useState(null);
  const [拒账, set拒账] = useState([]);
  const [err, setErr] = useState("");
  const reload = () => {
    Promise.all([取("/核证/过继边券"), 取("/核证/过继边券/拒账")])
      .then(([v, r]) => {
        setRows(v);
        set拒账(r);
      })
      .catch((e) => setErr(String(e.message || e)));
  };
  useEffect(() => {
    reload();
  }, []);

  const 核证列 = [
    { key: "子号", title: "子号" },
    {
      key: "新父号",
      title: "新父号",
      render: (r) => r.新父号 ?? "—",
      className: (r) => (r.父号粘住 ? "通" : "拒"),
    },
    { key: "当前父号", title: "当前父号（进程树同向）" },
    {
      key: "边指纹",
      title: "边指纹（算法：边纹）",
      render: (r) => r.边指纹 ?? "缺",
      className: (r) => (r.边指纹 ? "通" : "拒"),
    },
    {
      key: "券有无",
      title: "券有无",
      render: (r) => (r.券有无 ? "有" : "无（过继边券空）"),
      className: (r) => (r.券有无 ? "通" : "拒"),
    },
    {
      key: "过继徽",
      title: "过继徽",
      render: (r) => (r.过继徽 ? "绿" : "灭"),
      className: (r) => (r.过继徽 ? "通" : "拒"),
    },
    { key: "核对段", title: "核对段", render: (r) => r.核对段 ?? "—" },
    { key: "券号", title: "券号（过边-）", render: (r) => r.券号 ?? "—" },
  ];

  const 券列 = [
    { key: "券号", title: "券号" },
    { key: "子号", title: "子号" },
    { key: "新父号", title: "新父号" },
    { key: "边指纹", title: "边指纹" },
    { key: "核对段", title: "核对段" },
    { key: "状态", title: "状态" },
    { key: "券时", title: "券时" },
    { key: "消化时", title: "消化时", render: (r) => r.消化时 || "—" },
  ];

  const 拒列 = [
    { key: "时刻", title: "时刻" },
    { key: "子号", title: "子号" },
    { key: "请求父号", title: "请求父号" },
    { key: "写口", title: "写口" },
    { key: "码", title: "码", className: () => "拒" },
    { key: "说明", title: "说明" },
  ];

  return (
    <div>
      <h1 className="题">过继边券核证</h1>
      <p className="述">
        收口轴「边券同票」：过继成功同票落边券，子退出/再投必须咬券，无券失败闭、父号不漂。
        「半截父缺口」轴禁双开，仅分箱留箱。边纹 = 规范化串 子号|新父号，原料只许进程号。
      </p>
      {err && <pre className="码">{err}</pre>}
      <div className="行">
        <button className="次" onClick={reload}>
          刷新
        </button>
        {/* 页角过继边券空与边券有无同向 */}
        <span
          className={rows ? (rows.页角同向 ? "表 拒" : "表 通") : ""}
          style={{ alignSelf: "center", fontWeight: 600 }}
        >
          页角 · {rows ? rows.页角 : "—"}
        </span>
        <span className="表" style={{ alignSelf: "center" }}>
          错码 {rows ? rows.错误码 || "（无缺）" : "—"}
        </span>
      </div>

      <h2 className="节题">核证（子号/新父号/边指纹/券有无/过继徽/核对段）</h2>
      <Table columns={核证列} rows={rows?.核证 || []} empty="无边券" />

      <h2 className="节题">
        过继边券表（唯一钉点 · 脚注：边纹算法名「边纹」= 子号|新父号）
      </h2>
      <Table columns={券列} rows={rows?.证明 || []} empty="无券行" />

      <h2 className="节题">整拒拒账（进程树父号编辑框提交等）</h2>
      <Table columns={拒列} rows={拒账} empty="无拒账" />

      <h2 className="节题">分箱</h2>
      <Table
        columns={[
          { key: "箱", title: "箱" },
          { key: "路径标签", title: "路径标签" },
          { key: "夹具后缀", title: "夹具后缀" },
          { key: "口径", title: "口径" },
        ]}
        rows={[
          {
            箱: "边券同票箱（选定）",
            路径标签: "过继后再退子",
            夹具后缀: "粘父",
            口径: "好例：退子咬券消化，父号粘住",
          },
          {
            箱: "边券同票箱（选定）",
            路径标签: "揭券后再投",
            夹具后缀: "漂父",
            口径: "坏例：无券整拒，父号停过继刚成水位",
          },
          {
            箱: "半截父缺口箱（废弃）",
            路径标签: "—",
            夹具后缀: "—",
            口径: "禁双开，只留箱不实现",
          },
          {
            箱: "哨兵另册",
            路径标签: "—",
            夹具后缀: "另册",
            口径: "'1' 是进程号不是券，哨兵文案禁入边纹",
          },
        ]}
      />
    </div>
  );
}

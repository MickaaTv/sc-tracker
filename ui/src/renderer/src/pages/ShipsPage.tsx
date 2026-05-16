import React, { useState } from "react";
import { useApi } from "../hooks/useApi";
import DataTable, { Column } from "../components/DataTable";
import ShipDetailPanel, { ShipDetail } from "../components/ShipDetailPanel";

interface Props { endpoint: string; title: string; }

export default function ShipsPage({ endpoint, title }: Props) {
  const { data, loading, error } = useApi<ShipDetail[]>(endpoint);
  const [selected, setSelected] = useState<ShipDetail | null>(null);

  const columns: Column<ShipDetail>[] = [
    {
      key: "display_name", header: "Name",
      sortValue: (r) => r.display_name ?? r.name ?? r.class_name,
      render: (r) => <strong style={{ color: "var(--text)" }}>{r.display_name || r.name || r.class_name}</strong>,
    },
    {
      key: "class_name", header: "Class", sortValue: (r) => r.class_name, width: 180,
      render: (r) => <span style={{ color: "var(--text2)", fontFamily: "monospace", fontSize: 12 }}>{r.class_name}</span>,
    },
    {
      key: "sub_type", header: "Type", sortValue: (r) => r.sub_type ?? "", width: 140,
      render: (r) => r.sub_type
        ? <span className="badge badge-blue">{r.sub_type.replace("Vehicle_", "")}</span>
        : <span style={{ color: "var(--text2)" }}>—</span>,
    },
    { key: "size", header: "Taille", sortValue: (r) => r.size ?? 0, width: 60 },
    {
      key: "mass", header: "Masse", sortValue: (r) => r.mass ?? 0, width: 90,
      render: (r) => r.mass ? `${(r.mass / 1000).toFixed(0)} t` : "—",
    },
    {
      key: "hardpoints", header: "Slots", sortValue: (r) => r.hardpoints?.length ?? 0, width: 55,
      render: (r) => {
        const n = r.hardpoints?.length ?? 0;
        return n > 0
          ? <span className="badge badge-blue">{n}</span>
          : <span style={{ color: "var(--text2)" }}>—</span>;
      },
    },
  ];

  if (loading) return <Spinner />;
  if (error)   return <Err msg={error} />;

  return (
    <div style={{ display: "flex", height: "100%", overflow: "hidden" }}>
      {/* Table */}
      <div style={{ flex: 1, minWidth: 0, display: "flex", flexDirection: "column", overflow: "hidden" }}>
        <PageHeader title={title} count={data?.length} />
        <DataTable
          rows={data ?? []}
          columns={columns}
          rowKey={(r) => r.class_name}
          searchKeys={["display_name", "name", "class_name", "sub_type"]}
          onRowClick={(r) => setSelected(prev => prev?.class_name === r.class_name ? null : r)}
          selectedKey={selected?.class_name}
        />
      </div>

      {/* Detail panel */}
      {selected && (
        <ShipDetailPanel ship={selected} onClose={() => setSelected(null)} />
      )}
    </div>
  );
}

function Spinner() {
  return <div style={{ padding: 40, color: "var(--text2)", textAlign: "center" }}>Loading…</div>;
}
function Err({ msg }: { msg: string }) {
  return <div style={{ padding: 40, color: "var(--red)", textAlign: "center" }}>Error: {msg}</div>;
}
function PageHeader({ title, count }: { title: string; count?: number }) {
  return (
    <div style={{ padding: "16px 20px", borderBottom: "1px solid var(--border)", display: "flex", alignItems: "center", gap: 12, flexShrink: 0 }}>
      <h1 style={{ fontSize: 16, fontWeight: 700 }}>{title}</h1>
      {count != null && <span className="badge badge-blue">{count.toLocaleString()}</span>}
    </div>
  );
}

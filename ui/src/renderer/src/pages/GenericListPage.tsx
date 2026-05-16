import React, { useMemo } from "react";
import { useApi } from "../hooks/useApi";
import DataTable, { Column } from "../components/DataTable";

interface Props {
  endpoint: string;
  title: string;
  columns: Column<Record<string, unknown>>[];
  searchKeys?: string[];
  rowKey?: (r: Record<string, unknown>) => string;
}

export default function GenericListPage({ endpoint, title, columns, searchKeys, rowKey }: Props) {
  const { data, loading, error } = useApi<Record<string, unknown>[]>(endpoint);

  if (loading) return <div style={{ padding: 40, color: "var(--text2)", textAlign: "center" }}>Loading…</div>;
  if (error)   return <div style={{ padding: 40, color: "var(--red)",   textAlign: "center" }}>Error: {error}</div>;

  return (
    <div style={{ display: "flex", flexDirection: "column", height: "100%" }}>
      <div style={{ padding: "16px 20px", borderBottom: "1px solid var(--border)", display: "flex", alignItems: "center", gap: 12 }}>
        <h1 style={{ fontSize: 16, fontWeight: 700 }}>{title}</h1>
        <span className="badge badge-blue">{data?.length?.toLocaleString()}</span>
      </div>
      <DataTable
        rows={data ?? []}
        columns={columns}
        rowKey={rowKey ?? ((r) => String(r.class_name ?? r.name ?? Math.random()))}
        searchKeys={searchKeys as never[]}
      />
    </div>
  );
}

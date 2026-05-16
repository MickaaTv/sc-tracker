import React, { useState, useMemo } from "react";
import { useApi } from "../hooks/useApi";
import DataTable, { Column } from "../components/DataTable";

interface WeaponStats {
  fire_rate?: number;
  fire_modes?: string[];
  pellet_count?: number;
  ammo_count?: number;
  max_restocks?: number;
}

interface Weapon {
  class_name: string;
  display_name: string;
  display_type: string;
  manufacturer: string;
  ammo_type: string;
  stats: WeaponStats;
}

const AMMO_COLORS: Record<string, string> = {
  Ballistic: "#8b949e",
  Energy:    "#58a6ff",
  Laser:     "#e3b341",
  Explosive: "#f85149",
  Multi:     "#bc8cff",
};

function AmmoTypeBadge({ type }: { type: string }) {
  const color = AMMO_COLORS[type] ?? "var(--text2)";
  return (
    <span style={{
      background: color + "22", color, border: `1px solid ${color}55`,
      borderRadius: 4, padding: "1px 7px", fontSize: 11, fontWeight: 600,
    }}>
      {type}
    </span>
  );
}

const columns: Column<Weapon>[] = [
  {
    key: "display_name",
    header: "Name",
    sortValue: (r) => r.display_name,
    render: (r) => <strong>{r.display_name}</strong>,
  },
  {
    key: "display_type",
    header: "Type",
    sortValue: (r) => r.display_type,
    width: 90,
    render: (r) => <span className="badge badge-blue">{r.display_type || "—"}</span>,
  },
  {
    key: "manufacturer",
    header: "Mfr",
    sortValue: (r) => r.manufacturer,
    width: 70,
  },
  {
    key: "ammo_type",
    header: "Ammo",
    sortValue: (r) => r.ammo_type,
    width: 100,
    render: (r) => <AmmoTypeBadge type={r.ammo_type} />,
  },
  {
    key: "fire_rate",
    header: "RPM",
    sortValue: (r) => r.stats.fire_rate ?? 0,
    width: 70,
    render: (r) => <span style={{ color: "var(--text2)" }}>{r.stats.fire_rate ?? "—"}</span>,
  },
  {
    key: "fire_modes",
    header: "Modes",
    sortValue: (r) => (r.stats.fire_modes ?? []).join(","),
    width: 120,
    render: (r) => (
      <span style={{ color: "var(--text2)", fontSize: 11 }}>
        {(r.stats.fire_modes ?? []).join(" / ") || "—"}
      </span>
    ),
  },
  {
    key: "ammo_count",
    header: "Mag",
    sortValue: (r) => r.stats.ammo_count ?? 0,
    width: 60,
    render: (r) => <span style={{ color: "var(--text2)" }}>{r.stats.ammo_count ?? "—"}</span>,
  },
  {
    key: "max_restocks",
    header: "Spare",
    sortValue: (r) => r.stats.max_restocks ?? 0,
    width: 60,
    render: (r) => <span style={{ color: "var(--text2)" }}>{r.stats.max_restocks ?? "—"}</span>,
  },
  {
    key: "pellet_count",
    header: "Pellets",
    sortValue: (r) => r.stats.pellet_count ?? 1,
    width: 65,
    render: (r) => {
      const p = r.stats.pellet_count ?? 1;
      return <span style={{ color: p > 1 ? "var(--accent)" : "var(--text2)" }}>{p}</span>;
    },
  },
  {
    key: "class_name",
    header: "Class",
    sortValue: (r) => r.class_name,
    render: (r) => <span style={{ fontFamily: "monospace", fontSize: 11, color: "var(--text2)" }}>{r.class_name}</span>,
  },
];

export default function WeaponsPage() {
  const { data, loading, error } = useApi<Weapon[]>("/weapons/stats");
  const [typeFilter, setTypeFilter] = useState("all");

  const types = useMemo(() => {
    if (!data) return [];
    const s = new Set(data.map((w) => w.display_type).filter(Boolean));
    return Array.from(s).sort();
  }, [data]);

  const rows = useMemo(() => {
    if (!data) return [];
    return typeFilter === "all" ? data : data.filter((w) => w.display_type === typeFilter);
  }, [data, typeFilter]);

  if (loading) return <div style={{ padding: 40, color: "var(--text2)", textAlign: "center" }}>Loading DCB data… (first load takes ~10s)</div>;
  if (error)   return <div style={{ padding: 40, color: "var(--red)", textAlign: "center" }}>Error: {error}</div>;

  return (
    <div style={{ display: "flex", flexDirection: "column", height: "100%" }}>
      <div style={{ padding: "14px 20px", borderBottom: "1px solid var(--border)", display: "flex", alignItems: "center", gap: 12, flexWrap: "wrap" }}>
        <h1 style={{ fontSize: 16, fontWeight: 700 }}>FPS Weapons</h1>
        <div style={{ display: "flex", gap: 4, flexWrap: "wrap" }}>
          <button
            onClick={() => setTypeFilter("all")}
            style={{
              padding: "4px 12px", borderRadius: 20, fontSize: 12,
              background: typeFilter === "all" ? "var(--accent2)" : "var(--bg3)",
              color: typeFilter === "all" ? "#fff" : "var(--text2)",
              border: "1px solid", borderColor: typeFilter === "all" ? "var(--accent2)" : "var(--border)",
            }}
          >All</button>
          {types.map((t) => (
            <button
              key={t}
              onClick={() => setTypeFilter(t)}
              style={{
                padding: "4px 12px", borderRadius: 20, fontSize: 12,
                background: typeFilter === t ? "var(--accent2)" : "var(--bg3)",
                color: typeFilter === t ? "#fff" : "var(--text2)",
                border: "1px solid", borderColor: typeFilter === t ? "var(--accent2)" : "var(--border)",
              }}
            >{t}</button>
          ))}
        </div>
        <span style={{ marginLeft: "auto", color: "var(--text2)", fontSize: 12 }}>{rows.length} weapons</span>
      </div>
      <DataTable rows={rows} columns={columns} rowKey={(r) => r.class_name} searchKeys={["display_name", "class_name", "manufacturer", "display_type"]} />
    </div>
  );
}

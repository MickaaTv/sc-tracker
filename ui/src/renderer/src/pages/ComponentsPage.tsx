import React, { useState, useMemo } from "react";
import { useApi } from "../hooks/useApi";
import DataTable, { Column } from "../components/DataTable";

type Category = "powerplant" | "cooler" | "shield" | "quantumdrive" | "thruster" | "fuel_intake" | "fuel_tank";

const CATEGORIES: { id: Category; label: string; icon: string }[] = [
  { id: "powerplant",  label: "Power Plants",   icon: "⚡" },
  { id: "cooler",      label: "Coolers",         icon: "❄️" },
  { id: "shield",      label: "Shields",         icon: "🛡️" },
  { id: "quantumdrive",label: "Quantum Drives",  icon: "🌀" },
  { id: "thruster",    label: "Thrusters",       icon: "🔥" },
  { id: "fuel_intake", label: "Fuel Intakes",    icon: "🌬️" },
  { id: "fuel_tank",   label: "Fuel Tanks",      icon: "🛢️" },
];

interface Entry {
  class_name: string;
  size: number;
  manufacturer: string;
  stats: Record<string, number | string>;
}

interface StatsData {
  powerplant: Entry[];
  cooler: Entry[];
  shield: Entry[];
  quantumdrive: Entry[];
  thruster: Entry[];
  fuel_intake: Entry[];
  fuel_tank: Entry[];
}

const STAT_COLS: Record<Category, { key: string; header: string; unit?: string; decimals?: number }[]> = {
  powerplant:  [
    { key: "power_output",        header: "Power Output (EU/s)" },
    { key: "coolant_consumption", header: "Coolant Cons." },
    { key: "em_signature",        header: "EM Sig." },
    { key: "ir_signature",        header: "IR Sig." },
  ],
  cooler: [
    { key: "cooling_rate",        header: "Cooling Rate" },
    { key: "power_consumption",   header: "Power Cons." },
    { key: "em_signature",        header: "EM Sig." },
    { key: "ir_signature",        header: "IR Sig." },
  ],
  shield: [
    { key: "max_shield_health",   header: "HP" },
    { key: "max_shield_regen",    header: "Regen/s" },
    { key: "decay_ratio",         header: "Decay Ratio", decimals: 2 },
    { key: "downed_regen_delay",  header: "Down Delay", decimals: 1 },
    { key: "damaged_regen_delay", header: "Dmg Delay", decimals: 1 },
    { key: "em_signature",        header: "EM Sig." },
  ],
  quantumdrive: [
    { key: "jump_range",              header: "Jump Range (Mm)", decimals: 0 },
    { key: "quantum_speed",           header: "Speed (m/s)" },
    { key: "spool_up_time",           header: "Spool (s)", decimals: 1 },
    { key: "quantum_fuel_requirement",header: "Fuel/Mm", decimals: 4 },
    { key: "em_signature",            header: "EM Sig." },
  ],
  thruster: [
    { key: "thrust_capacity",              header: "Thrust (N)" },
    { key: "fuel_burn_rate_per_10k_newton",header: "Fuel/10kN", decimals: 4 },
    { key: "thruster_type",                header: "Type" },
    { key: "em_signature",                 header: "EM Sig." },
  ],
  fuel_intake: [
    { key: "fuel_push_rate", header: "Push Rate" },
    { key: "minimum_rate",   header: "Min Rate", decimals: 3 },
  ],
  fuel_tank: [
    { key: "capacity",   header: "Capacity" },
    { key: "fuel_type",  header: "Fuel Type" },
    { key: "em_signature", header: "EM Sig." },
  ],
};

function fmt(v: number | string | undefined, decimals = 0): string {
  if (v == null || v === "") return "—";
  if (typeof v === "string") return v;
  if (!isFinite(v)) return "∞";
  return decimals > 0 ? v.toFixed(decimals) : Math.round(v).toLocaleString();
}

export default function ComponentsPage() {
  const { data, loading, error } = useApi<StatsData>("/components/stats");
  const [cat, setCat] = useState<Category>("powerplant");
  const [sizeFilter, setSizeFilter] = useState<string>("all");

  const rows = useMemo(() => data?.[cat] ?? [], [data, cat]);
  const sizes = useMemo(() => {
    const s = new Set(rows.map((r) => r.size));
    return Array.from(s).sort((a, b) => a - b);
  }, [rows]);

  const filtered = useMemo(() =>
    sizeFilter === "all" ? rows : rows.filter((r) => String(r.size) === sizeFilter),
    [rows, sizeFilter]
  );

  const statCols = STAT_COLS[cat];

  const columns: Column<Entry>[] = [
    { key: "class_name",   header: "Class",        sortValue: (r) => r.class_name, render: (r) => <span style={{ color: "var(--accent)", fontFamily: "monospace", fontSize: 12 }}>{r.class_name}</span> },
    { key: "manufacturer", header: "Mfr",          sortValue: (r) => r.manufacturer, width: 80 },
    { key: "size",         header: "Size",          sortValue: (r) => r.size, width: 55,
      render: (r) => <span className="badge">{r.size || "—"}</span> },
    ...statCols.map(({ key, header, decimals }) => ({
      key,
      header,
      sortValue: (r: Entry) => {
        const v = r.stats[key];
        return typeof v === "number" ? v : 0;
      },
      render: (r: Entry) => {
        const v = r.stats[key];
        return <span style={{ color: "var(--text2)" }}>{fmt(v, decimals)}</span>;
      },
    })),
  ];

  if (loading) return <div style={{ padding: 40, color: "var(--text2)", textAlign: "center" }}>Loading DCB data… (first load takes ~10s)</div>;
  if (error)   return <div style={{ padding: 40, color: "var(--red)", textAlign: "center" }}>Error: {error}</div>;

  return (
    <div style={{ display: "flex", flexDirection: "column", height: "100%" }}>
      <div style={{ padding: "14px 20px", borderBottom: "1px solid var(--border)", display: "flex", alignItems: "center", gap: 12, flexWrap: "wrap" }}>
        <h1 style={{ fontSize: 16, fontWeight: 700 }}>Components</h1>
        <div style={{ display: "flex", gap: 4, flexWrap: "wrap" }}>
          {CATEGORIES.map((c) => (
            <button
              key={c.id}
              onClick={() => { setCat(c.id); setSizeFilter("all"); }}
              style={{
                padding: "4px 12px",
                borderRadius: 20,
                background: cat === c.id ? "var(--accent2)" : "var(--bg3)",
                color: cat === c.id ? "#fff" : "var(--text2)",
                border: "1px solid",
                borderColor: cat === c.id ? "var(--accent2)" : "var(--border)",
                fontSize: 12,
                transition: "all .15s",
              }}
            >{c.icon} {c.label}</button>
          ))}
        </div>
        <div style={{ marginLeft: "auto", display: "flex", alignItems: "center", gap: 8 }}>
          <label style={{ color: "var(--text2)", fontSize: 12 }}>Size</label>
          <select value={sizeFilter} onChange={(e) => setSizeFilter(e.target.value)}>
            <option value="all">All</option>
            {sizes.map((s) => <option key={s} value={String(s)}>S{s}</option>)}
          </select>
          <span style={{ color: "var(--text2)", fontSize: 12 }}>{filtered.length} items</span>
        </div>
      </div>
      <DataTable rows={filtered} columns={columns} rowKey={(r) => r.class_name} searchKeys={["class_name", "manufacturer"]} />
    </div>
  );
}

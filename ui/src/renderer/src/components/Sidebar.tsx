import React from "react";

export type Page =
  | "ships"
  | "vehicles"
  | "components"
  | "weapons"
  | "suits"
  | "consumables"
  | "commodities"
  | "blueprints"
  | "refinery";

interface NavItem {
  id: Page;
  label: string;
  icon: string;
  count?: number;
}

interface Props {
  current: Page;
  onChange: (p: Page) => void;
  counts: Record<string, number>;
  apiOnline: boolean;
  onRefresh: () => void;
  refreshing: boolean;
}

const ITEMS: NavItem[] = [
  { id: "ships",       label: "Ships",        icon: "🚀" },
  { id: "vehicles",    label: "Vehicles",      icon: "🚗" },
  { id: "components",  label: "Components",    icon: "⚙️" },
  { id: "weapons",     label: "FPS Weapons",   icon: "🔫" },
  { id: "suits",       label: "Suits",         icon: "🥋" },
  { id: "consumables", label: "Consumables",   icon: "💊" },
  { id: "commodities", label: "Commodities",   icon: "📦" },
  { id: "blueprints",  label: "Blueprints",    icon: "📋" },
  { id: "refinery",    label: "Refinery",      icon: "⛏️" },
];

const COUNT_MAP: Record<Page, string> = {
  ships:       "ships",
  vehicles:    "vehicles",
  components:  "ship_components",
  weapons:     "fps_weapons",
  suits:       "suits",
  consumables: "consumables",
  commodities: "commodities",
  blueprints:  "",
  refinery:    "",
};

export default function Sidebar({ current, onChange, counts, apiOnline, onRefresh, refreshing }: Props) {
  return (
    <aside style={{
      width: "var(--sidebar-w)",
      minWidth: "var(--sidebar-w)",
      background: "var(--bg2)",
      borderRight: "1px solid var(--border)",
      display: "flex",
      flexDirection: "column",
      height: "100%",
    }}>
      <div style={{
        padding: "16px 16px 12px",
        borderBottom: "1px solid var(--border)",
        display: "flex",
        alignItems: "center",
        gap: 8,
      }}>
        <span style={{ fontSize: 18 }}>🌌</span>
        <span style={{ fontWeight: 700, fontSize: 14, color: "var(--text)" }}>SC Tracker</span>
        <span style={{
          marginLeft: "auto",
          width: 8, height: 8,
          borderRadius: "50%",
          background: apiOnline ? "var(--green)" : "var(--red)",
          flexShrink: 0,
        }} title={apiOnline ? "API online" : "API offline"} />
      </div>

      <nav style={{ flex: 1, padding: "8px 0", overflowY: "auto" }}>
        {ITEMS.map((item) => {
          const n = counts[COUNT_MAP[item.id]];
          const active = current === item.id;
          return (
            <button
              key={item.id}
              onClick={() => onChange(item.id)}
              style={{
                width: "100%",
                display: "flex",
                alignItems: "center",
                gap: 10,
                padding: "7px 16px",
                background: active ? "var(--bg3)" : "transparent",
                borderLeft: active ? "2px solid var(--accent)" : "2px solid transparent",
                color: active ? "var(--text)" : "var(--text2)",
                transition: "all .15s",
                textAlign: "left",
              }}
            >
              <span style={{ fontSize: 14 }}>{item.icon}</span>
              <span style={{ flex: 1 }}>{item.label}</span>
              {n != null && (
                <span style={{
                  fontSize: 11,
                  color: active ? "var(--accent)" : "var(--text2)",
                  background: "var(--bg)",
                  borderRadius: 10,
                  padding: "1px 6px",
                  minWidth: 24,
                  textAlign: "center",
                }}>{n.toLocaleString()}</span>
              )}
            </button>
          );
        })}
      </nav>

      <div style={{ padding: "12px 16px", borderTop: "1px solid var(--border)" }}>
        <button
          onClick={onRefresh}
          disabled={refreshing}
          style={{
            width: "100%",
            padding: "7px 0",
            background: refreshing ? "var(--bg3)" : "var(--accent2)",
            color: "var(--text)",
            borderRadius: 6,
            fontWeight: 600,
            opacity: refreshing ? .6 : 1,
            transition: "opacity .2s",
          }}
        >
          {refreshing ? "Refreshing…" : "↺ Refresh data"}
        </button>
      </div>
    </aside>
  );
}

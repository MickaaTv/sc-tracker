import React, { useState, useEffect, useCallback } from "react";
import Sidebar, { Page } from "./components/Sidebar";
import ShipsPage from "./pages/ShipsPage";
import ComponentsPage from "./pages/ComponentsPage";
import WeaponsPage from "./pages/WeaponsPage";
import GenericListPage from "./pages/GenericListPage";
import RefineryPage from "./pages/RefineryPage";
import BlueprintsPage from "./pages/BlueprintsPage";
import { Column } from "./components/DataTable";

const BASE = "http://127.0.0.1:8765";

const SUIT_COLS: Column<Record<string, unknown>>[] = [
  { key: "name",         header: "Name",        sortValue: (r) => String(r.name ?? r.class_name ?? ""), render: (r) => <strong>{String(r.name || r.class_name || "?")}</strong> },
  { key: "manufacturer", header: "Mfr",         sortValue: (r) => String(r.manufacturer ?? ""), width: 90 },
  { key: "type",         header: "Type",         sortValue: (r) => String(r.type ?? ""), width: 110 },
  { key: "class_name",   header: "Class",        render: (r) => <span style={{ fontFamily: "monospace", fontSize: 11, color: "var(--text2)" }}>{String(r.class_name ?? "")}</span> },
];

const CONSUMABLE_COLS: Column<Record<string, unknown>>[] = [
  { key: "name",       header: "Name",    sortValue: (r) => String(r.name ?? r.class_name ?? ""), render: (r) => <strong>{String(r.name || r.class_name || "?")}</strong> },
  { key: "type",       header: "Type",    sortValue: (r) => String(r.type ?? ""), width: 130 },
  { key: "class_name", header: "Class",   render: (r) => <span style={{ fontFamily: "monospace", fontSize: 11, color: "var(--text2)" }}>{String(r.class_name ?? "")}</span> },
];

const COMMODITY_COLS: Column<Record<string, unknown>>[] = [
  { key: "name",  header: "Name",  sortValue: (r) => String(r.name ?? ""), render: (r) => <strong>{String(r.name ?? "?")}</strong> },
  { key: "code",  header: "Code",  sortValue: (r) => String(r.code ?? ""), width: 80 },
  { key: "kind",  header: "Kind",  sortValue: (r) => String(r.kind ?? ""), width: 100 },
  { key: "buy",   header: "Buy",   sortValue: (r) => Number(r.buy ?? 0),   width: 80, render: (r) => r.buy != null ? `${Number(r.buy).toLocaleString()} aUEC` : "—" },
  { key: "sell",  header: "Sell",  sortValue: (r) => Number(r.sell ?? 0),  width: 80, render: (r) => r.sell != null ? `${Number(r.sell).toLocaleString()} aUEC` : "—" },
];

// ── Refresh diff modal ────────────────────────────────────────────────────────

interface RefreshResult {
  prev: Record<string, number>;
  next: Record<string, number>;
}

const COUNT_LABELS: Record<string, string> = {
  ships:           "Ships",
  vehicles:        "Vehicles (Ground)",
  fps_weapons:     "FPS Weapons",
  suits:           "Suits",
  consumables:     "Consumables",
  commodities:     "Commodities",
  ship_components: "Ship Components",
  usables:         "Usables",
  blueprints:      "Blueprints",
};

function RefreshDiffModal({ result, onClose }: { result: RefreshResult; onClose: () => void }) {
  const keys = Array.from(new Set([...Object.keys(result.prev), ...Object.keys(result.next)]))
    .filter((k) => COUNT_LABELS[k])
    .sort((a, b) => COUNT_LABELS[a].localeCompare(COUNT_LABELS[b]));

  const anyChange = keys.some((k) => (result.next[k] ?? 0) !== (result.prev[k] ?? 0));

  return (
    <div
      onClick={onClose}
      style={{
        position: "fixed", inset: 0, background: "rgba(0,0,0,.55)",
        zIndex: 200, display: "flex", alignItems: "center", justifyContent: "center",
      }}
    >
      <div
        onClick={(e) => e.stopPropagation()}
        style={{
          background: "var(--bg2)", border: "1px solid var(--border)",
          borderRadius: 10, padding: "24px 28px", minWidth: 380, position: "relative",
          boxShadow: "0 8px 32px rgba(0,0,0,.4)",
        }}
      >
        <button
          onClick={onClose}
          style={{
            position: "absolute", top: 12, right: 14, background: "none",
            color: "var(--text2)", fontSize: 16, lineHeight: 1, padding: "2px 4px",
          }}
        >✕</button>

        <h2 style={{ fontSize: 15, fontWeight: 700, marginBottom: 4 }}>↺ Refresh terminé</h2>
        <p style={{ color: "var(--text2)", fontSize: 12, marginBottom: 16 }}>
          {anyChange ? "Nouvelles données détectées." : "Aucun changement détecté."}
        </p>

        <table style={{ width: "100%", borderCollapse: "collapse" }}>
          <thead>
            <tr style={{ borderBottom: "1px solid var(--border)" }}>
              {["Catégorie", "Avant", "Après", "Nouveau"].map((h) => (
                <th key={h} style={{
                  padding: "5px 10px", fontSize: 11, fontWeight: 600,
                  color: "var(--text2)", textTransform: "uppercase", letterSpacing: ".04em",
                  textAlign: h === "Catégorie" ? "left" : "right",
                }}>{h}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {keys.map((k) => {
              const prev = result.prev[k] ?? 0;
              const next = result.next[k] ?? 0;
              const delta = next - prev;
              return (
                <tr key={k} style={{ borderBottom: "1px solid var(--border)" }}>
                  <td style={{ padding: "7px 10px", fontWeight: delta !== 0 ? 600 : 400 }}>
                    {COUNT_LABELS[k]}
                  </td>
                  <td style={{ padding: "7px 10px", textAlign: "right", color: "var(--text2)" }}>
                    {prev.toLocaleString()}
                  </td>
                  <td style={{ padding: "7px 10px", textAlign: "right", fontWeight: 600 }}>
                    {next.toLocaleString()}
                  </td>
                  <td style={{
                    padding: "7px 10px", textAlign: "right", fontWeight: 700,
                    color: delta > 0 ? "var(--green)" : delta < 0 ? "var(--red)" : "var(--text2)",
                  }}>
                    {delta > 0 ? `+${delta}` : delta === 0 ? "—" : String(delta)}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>

        <div style={{ marginTop: 16, display: "flex", justifyContent: "flex-end" }}>
          <button
            onClick={onClose}
            style={{
              padding: "6px 18px", background: "var(--accent2)", color: "#fff",
              borderRadius: 6, fontWeight: 600, fontSize: 13,
            }}
          >OK</button>
        </div>
      </div>
    </div>
  );
}

// ── App ───────────────────────────────────────────────────────────────────────

export default function App() {
  const [page, setPage] = useState<Page>("ships");
  const [counts, setCounts] = useState<Record<string, number>>({});
  const [apiOnline, setApiOnline] = useState(false);
  const [refreshing, setRefreshing] = useState(false);
  const [refreshResult, setRefreshResult] = useState<RefreshResult | null>(null);

  useEffect(() => {
    fetch(`${BASE}/`)
      .then((r) => r.json())
      .then((d) => { setCounts(d.counts ?? {}); setApiOnline(true); })
      .catch(() => setApiOnline(false));
  }, []);

  const handleRefresh = useCallback(async () => {
    setRefreshing(true);
    const prev = { ...counts };
    try {
      const r = await fetch(`${BASE}/refresh`, { method: "POST" });
      const d = await r.json();
      const next = d.counts ?? {};
      setCounts(next);
      setRefreshResult({ prev, next });
    } catch {}
    setRefreshing(false);
  }, [counts]);

  function renderPage() {
    switch (page) {
      case "ships":       return <ShipsPage key="ships"    endpoint="/ships"    title="Ships" />;
      case "vehicles":    return <ShipsPage key="vehicles" endpoint="/vehicles" title="Vehicles" />;
      case "components":  return <ComponentsPage />;
      case "weapons":     return <WeaponsPage />;
      case "suits":       return <GenericListPage endpoint="/suits"       title="Suits & Armour" columns={SUIT_COLS}     searchKeys={["name","class_name","manufacturer","type"]} />;
      case "consumables": return <GenericListPage endpoint="/consumables" title="Consumables"  columns={CONSUMABLE_COLS} searchKeys={["name","class_name","type"]} />;
      case "commodities": return <GenericListPage endpoint="/commodities" title="Commodities"  columns={COMMODITY_COLS} searchKeys={["name","code","kind"]} />;
      case "blueprints":  return <BlueprintsPage />;
      case "refinery":    return <RefineryPage />;
    }
  }

  return (
    <div style={{ display: "flex", height: "100vh" }}>
      <Sidebar
        current={page}
        onChange={setPage}
        counts={counts}
        apiOnline={apiOnline}
        onRefresh={handleRefresh}
        refreshing={refreshing}
      />
      <main style={{ flex: 1, display: "flex", flexDirection: "column", overflow: "hidden", background: "var(--bg)" }}>
        {renderPage()}
      </main>
      {refreshResult && (
        <RefreshDiffModal result={refreshResult} onClose={() => setRefreshResult(null)} />
      )}
    </div>
  );
}

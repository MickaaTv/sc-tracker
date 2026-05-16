import React, { useState, useMemo, useEffect } from "react";
import { useApi } from "../hooks/useApi";

const BASE = "http://127.0.0.1:8765";

interface Ingredient {
  slot: string;
  material: string;
  quantity: number;
  min_quality: number;
}

interface Blueprint {
  id: string;
  name: string;
  category: string;
  sub_category: string;
  craft_time: string;
  craft_time_s: number;
  ingredients: Ingredient[];
  missions: string[];
  systems: string[];
  owned: boolean;
}

const SYSTEM_COLORS: Record<string, string> = {
  Stanton: "#58a6ff",
  Pyro:    "#e3943b",
  Both:    "#3fb950",
};

function SystemBadge({ system }: { system: string }) {
  const color = SYSTEM_COLORS[system] ?? "var(--text2)";
  return (
    <span style={{
      background: color + "22", color, border: `1px solid ${color}55`,
      borderRadius: 4, padding: "1px 6px", fontSize: 11, fontWeight: 700, whiteSpace: "nowrap",
    }}>{system}</span>
  );
}

function IngredientsCell({ ingredients }: { ingredients: Ingredient[] }) {
  if (!ingredients.length) return <span style={{ color: "var(--text2)" }}>—</span>;
  return (
    <div style={{ display: "flex", flexWrap: "wrap", gap: 4 }}>
      {ingredients.map((ing, i) => (
        <span key={i} style={{
          background: "var(--bg3)", borderRadius: 4, padding: "2px 6px",
          fontSize: 11, whiteSpace: "nowrap",
        }}>
          <span style={{ color: "var(--text)", fontWeight: 600 }}>{ing.material}</span>
          <span style={{ color: "var(--text2)" }}> ×{ing.quantity}</span>
          {ing.min_quality > 0 && <span style={{ color: "var(--accent)", fontSize: 10 }}> Q{ing.min_quality}</span>}
        </span>
      ))}
    </div>
  );
}

export default function BlueprintsPage() {
  const { data, loading, error } = useApi<Blueprint[]>("/blueprints");

  // Owned state managed locally for instant updates
  const [owned, setOwned] = useState<Record<string, boolean>>({});

  useEffect(() => {
    if (!data) return;
    const initial: Record<string, boolean> = {};
    data.forEach((b) => { if (b.owned) initial[b.id] = true; });
    setOwned(initial);
  }, [data]);

  const [search, setSearch]             = useState("");
  const [filterCat, setFilterCat]       = useState("All");
  const [filterSystem, setFilterSystem] = useState("All");
  const [filterOwned, setFilterOwned]   = useState<"all" | "owned" | "missing">("all");

  const toggleOwned = async (id: string) => {
    const next = !owned[id];
    setOwned((prev) => next ? { ...prev, [id]: true } : Object.fromEntries(Object.entries(prev).filter(([k]) => k !== id)));
    await fetch(`${BASE}/blueprints/owned`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ id, owned: next }),
    });
  };

  const categories = useMemo(() => {
    if (!data) return [];
    return ["All", ...Array.from(new Set(data.map((b) => b.category))).sort()];
  }, [data]);

  const systems = useMemo(() => {
    if (!data) return [];
    const all = new Set<string>();
    data.forEach((b) => b.systems.forEach((s) => all.add(s)));
    return ["All", ...Array.from(all).sort()];
  }, [data]);

  const filtered = useMemo(() => {
    if (!data) return [];
    const q = search.toLowerCase();
    return data.filter((b) => {
      const isOwned = !!owned[b.id];
      if (filterCat !== "All" && b.category !== filterCat) return false;
      if (filterSystem !== "All" && !b.systems.includes(filterSystem)) return false;
      if (filterOwned === "owned"   && !isOwned) return false;
      if (filterOwned === "missing" &&  isOwned) return false;
      if (q && !b.name.toLowerCase().includes(q)
            && !b.category.toLowerCase().includes(q)
            && !b.sub_category.toLowerCase().includes(q)
            && !b.missions.some((m) => m.toLowerCase().includes(q))) return false;
      return true;
    });
  }, [data, owned, search, filterCat, filterSystem, filterOwned]);

  const ownedCount = Object.keys(owned).length;

  if (loading) return <div style={{ padding: 40, color: "var(--text2)", textAlign: "center" }}>Chargement des blueprints…</div>;
  if (error)   return <div style={{ padding: 40, color: "var(--red)",   textAlign: "center" }}>Erreur : {error}</div>;

  return (
    <div style={{ display: "flex", flexDirection: "column", height: "100%", overflow: "hidden" }}>

      {/* Header */}
      <div style={{ padding: "16px 20px", borderBottom: "1px solid var(--border)", display: "flex", alignItems: "center", gap: 12, flexWrap: "wrap" }}>
        <h1 style={{ fontSize: 16, fontWeight: 700 }}>Blueprints</h1>
        <span style={{ background: "var(--bg3)", color: "var(--accent)", borderRadius: 10, padding: "1px 8px", fontSize: 12, fontWeight: 600 }}>
          {filtered.length} / {data?.length ?? 0}
        </span>
        <span style={{ background: "#3fb95022", color: "var(--green)", borderRadius: 10, padding: "1px 8px", fontSize: 11, fontWeight: 600, border: "1px solid #3fb95055" }}>
          ✓ {ownedCount} possédés
        </span>
      </div>

      {/* Filters */}
      <div style={{ padding: "10px 20px", borderBottom: "1px solid var(--border)", display: "flex", gap: 8, flexWrap: "wrap", alignItems: "center" }}>
        <input
          value={search} onChange={(e) => setSearch(e.target.value)}
          placeholder="Rechercher…"
          style={{ background: "var(--bg3)", border: "1px solid var(--border)", borderRadius: 6, color: "var(--text)", padding: "5px 10px", fontSize: 13, width: 180 }}
        />
        <select value={filterCat} onChange={(e) => setFilterCat(e.target.value)}
          style={{ background: "var(--bg3)", border: "1px solid var(--border)", borderRadius: 6, color: "var(--text)", padding: "5px 8px", fontSize: 12 }}>
          {categories.map((c) => <option key={c}>{c}</option>)}
        </select>
        <select value={filterSystem} onChange={(e) => setFilterSystem(e.target.value)}
          style={{ background: "var(--bg3)", border: "1px solid var(--border)", borderRadius: 6, color: "var(--text)", padding: "5px 8px", fontSize: 12 }}>
          {systems.map((s) => <option key={s}>{s}</option>)}
        </select>
        <div style={{ display: "flex", gap: 4 }}>
          {(["all", "owned", "missing"] as const).map((v) => (
            <button key={v} onClick={() => setFilterOwned(v)} style={{
              padding: "4px 10px", borderRadius: 4, fontSize: 12, fontWeight: 600, cursor: "pointer",
              border: "1px solid var(--border)",
              background: filterOwned === v ? "var(--accent)" : "transparent",
              color: filterOwned === v ? "#fff" : "var(--text2)",
            }}>
              {v === "all" ? "Tous" : v === "owned" ? "✓ Possédés" : "○ Manquants"}
            </button>
          ))}
        </div>
      </div>

      {/* Table */}
      <div style={{ flex: 1, overflowY: "auto" }}>
        <table style={{ width: "100%", borderCollapse: "collapse" }}>
          <thead style={{ position: "sticky", top: 0, background: "var(--bg2)", zIndex: 1 }}>
            <tr style={{ borderBottom: "2px solid var(--border)" }}>
              {[["", 38], ["Nom", null], ["Catégorie", 160], ["Système", 110], ["Temps", 80], ["Ingrédients", null], ["Missions", 200]].map(([h, w]) => (
                <th key={String(h)} style={{ padding: "7px 10px", textAlign: "left", fontSize: 11, fontWeight: 600, color: "var(--text2)", textTransform: "uppercase", letterSpacing: ".04em", width: w ? Number(w) : undefined }}>{h}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {filtered.map((b) => {
              const isOwned = !!owned[b.id];
              return (
                <tr key={b.id} style={{ borderBottom: "1px solid var(--border)", background: isOwned ? "#3fb95008" : undefined }}>
                  <td style={{ padding: "6px 10px" }}>
                    <button onClick={() => toggleOwned(b.id)} title={isOwned ? "Possédé — retirer" : "Marquer comme possédé"} style={{
                      width: 28, height: 28, borderRadius: 6, cursor: "pointer",
                      background: isOwned ? "var(--green)" : "var(--bg3)",
                      border: `1px solid ${isOwned ? "var(--green)" : "var(--border)"}`,
                      color: isOwned ? "#fff" : "var(--text2)", fontSize: 14,
                      display: "flex", alignItems: "center", justifyContent: "center",
                    }}>{isOwned ? "✓" : "○"}</button>
                  </td>
                  <td style={{ padding: "6px 10px" }}>
                    <div style={{ fontWeight: 600, fontSize: 13 }}>{b.name}</div>
                    {b.sub_category && <div style={{ fontSize: 11, color: "var(--text2)" }}>{b.sub_category}</div>}
                  </td>
                  <td style={{ padding: "6px 10px", color: "var(--text2)", fontSize: 12 }}>{b.category}</td>
                  <td style={{ padding: "6px 10px" }}>
                    <div style={{ display: "flex", gap: 4, flexWrap: "wrap" }}>
                      {b.systems.length ? b.systems.map((s) => <SystemBadge key={s} system={s} />) : <span style={{ color: "var(--text2)", fontSize: 11 }}>—</span>}
                    </div>
                  </td>
                  <td style={{ padding: "6px 10px", fontSize: 12, color: "var(--text2)", whiteSpace: "nowrap" }}>{b.craft_time}</td>
                  <td style={{ padding: "6px 10px" }}><IngredientsCell ingredients={b.ingredients} /></td>
                  <td style={{ padding: "6px 10px" }}>
                    <div style={{ display: "flex", flexDirection: "column", gap: 2 }}>
                      {b.missions.length
                        ? b.missions.slice(0, 3).map((m, i) => <span key={i} style={{ fontSize: 11, color: "var(--text2)" }}>{m}</span>)
                        : <span style={{ fontSize: 11, color: "var(--text2)" }}>—</span>}
                      {b.missions.length > 3 && <span style={{ fontSize: 10, color: "var(--accent)" }}>+{b.missions.length - 3} autres</span>}
                    </div>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
        {filtered.length === 0 && (
          <div style={{ padding: 40, textAlign: "center", color: "var(--text2)" }}>Aucun résultat</div>
        )}
      </div>
    </div>
  );
}

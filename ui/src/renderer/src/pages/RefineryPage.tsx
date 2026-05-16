import React, { useState } from "react";
import { useApi } from "../hooks/useApi";

interface Station {
  code: string;
  name: string;
  planet: string;
  system: string;
  lagrange: string;
}

interface Method {
  id: string;
  name: string;
  yield_pct: number;
  cost_pct: number;
  time_pct: number;
  note?: string;
}

interface OreLocation { place: string; pct: number; system: string; }
interface OrePair { raw: string; refined: string; tier: string; note?: string; locations: OreLocation[]; }
interface OrePairs { ship?: OrePair[]; roc?: OrePair[]; fps?: OrePair[]; }

const TIER_COLORS: Record<string, string> = {
  S: "#e3b341",
  A: "#3fb950",
  B: "#58a6ff",
  C: "#8b949e",
};

function pctCell(val: number) {
  const color = val > 0 ? "var(--green)" : val < 0 ? "var(--red)" : "var(--text2)";
  return <span style={{ color }}>{val > 0 ? `+${val}%` : val === 0 ? "—" : `${val}%`}</span>;
}

function TierBadge({ tier }: { tier: string }) {
  const color = TIER_COLORS[tier] ?? "var(--text2)";
  return (
    <span style={{ background: color + "22", color, border: `1px solid ${color}55`, borderRadius: 4, padding: "1px 7px", fontSize: 12, fontWeight: 700 }}>
      {tier}
    </span>
  );
}

function MethodsTable({ data }: { data: Method[] }) {
  return (
    <table style={{ width: "100%", borderCollapse: "collapse" }}>
      <thead>
        <tr style={{ borderBottom: "1px solid var(--border)" }}>
          {["Method", "Yield", "Cost", "Time", "Note"].map((h) => (
            <th key={h} style={{ padding: "6px 10px", textAlign: "left", fontSize: 11, color: "var(--text2)", fontWeight: 600, textTransform: "uppercase", letterSpacing: ".05em" }}>{h}</th>
          ))}
        </tr>
      </thead>
      <tbody>
        {data.map((m) => (
          <tr key={m.id} style={{ borderBottom: "1px solid var(--border)" }}>
            <td style={{ padding: "8px 10px", fontWeight: 600 }}>{m.name}</td>
            <td style={{ padding: "8px 10px" }}>{pctCell(m.yield_pct)}</td>
            <td style={{ padding: "8px 10px" }}>{pctCell(m.cost_pct)}</td>
            <td style={{ padding: "8px 10px" }}>{pctCell(m.time_pct)}</td>
            <td style={{ padding: "8px 10px", color: "var(--text2)", fontSize: 12 }}>{m.note ?? "—"}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function OresTable({ ores }: { ores: OrePair[] }) {
  const [expanded, setExpanded] = useState<string | null>(null);
  return (
    <table style={{ width: "100%", borderCollapse: "collapse" }}>
      <thead>
        <tr style={{ borderBottom: "1px solid var(--border)" }}>
          {["Tier", "Raw Ore", "Refined", "Locations", "Notes"].map((h) => (
            <th key={h} style={{ padding: "6px 10px", textAlign: "left", fontSize: 11, color: "var(--text2)", fontWeight: 600, textTransform: "uppercase", letterSpacing: ".05em" }}>{h}</th>
          ))}
        </tr>
      </thead>
      <tbody>
        {ores.map((o) => (
          <React.Fragment key={o.raw}>
            <tr
              style={{ borderBottom: "1px solid var(--border)", cursor: "pointer" }}
              onClick={() => setExpanded(expanded === o.raw ? null : o.raw)}
            >
              <td style={{ padding: "8px 10px" }}><TierBadge tier={o.tier} /></td>
              <td style={{ padding: "8px 10px", fontFamily: "monospace", fontSize: 12, color: "var(--text2)" }}>{o.raw}</td>
              <td style={{ padding: "8px 10px", fontWeight: 600 }}>{o.refined}</td>
              <td style={{ padding: "8px 10px" }}>
                <span style={{ color: "var(--accent)", fontSize: 12 }}>{o.locations.length} location{o.locations.length !== 1 ? "s" : ""} ▾</span>
              </td>
              <td style={{ padding: "8px 10px", color: "var(--text2)", fontSize: 12 }}>{o.note ?? "—"}</td>
            </tr>
            {expanded === o.raw && (
              <tr style={{ borderBottom: "1px solid var(--border)", background: "var(--bg2)" }}>
                <td colSpan={5} style={{ padding: "8px 20px 12px" }}>
                  <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
                    {o.locations.map((loc) => (
                      <div key={loc.place} style={{ background: "var(--bg3)", borderRadius: 6, padding: "6px 10px", fontSize: 12 }}>
                        <div style={{ fontWeight: 600 }}>{loc.place}</div>
                        <div style={{ color: "var(--text2)", fontSize: 11 }}>{loc.system} · {loc.pct}%</div>
                      </div>
                    ))}
                  </div>
                </td>
              </tr>
            )}
          </React.Fragment>
        ))}
      </tbody>
    </table>
  );
}

const SYSTEM_COLORS: Record<string, string> = {
  Stanton: "#58a6ff",
  Pyro:    "#e3943b",
  Nyx:     "#a371f7",
};

function StationsSection({ stations }: { stations: Station[] }) {
  const bySystem: Record<string, Record<string, Station[]>> = {};
  for (const s of stations) {
    if (!bySystem[s.system]) bySystem[s.system] = {};
    if (!bySystem[s.system][s.planet]) bySystem[s.system][s.planet] = [];
    bySystem[s.system][s.planet].push(s);
  }

  const SYSTEM_ORDER = ["Stanton", "Pyro", "Nyx"];

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 20 }}>
      {SYSTEM_ORDER.filter((sys) => bySystem[sys]).map((system) => {
        const planets = bySystem[system];
        const regularPlanets = Object.entries(planets).filter(([p]) => p !== "Jump Points").sort(([a], [b]) => a.localeCompare(b));
        const jpStations = planets["Jump Points"] ?? [];
        return (
          <div key={system}>
            <div style={{ fontSize: 12, fontWeight: 700, color: SYSTEM_COLORS[system] ?? "var(--text2)", marginBottom: 10, textTransform: "uppercase", letterSpacing: ".06em" }}>
              {system}
            </div>
            <div style={{ display: "flex", flexWrap: "wrap", gap: 12 }}>
              {regularPlanets.map(([planet, stns]) => (
                <div key={planet} style={{ background: "var(--bg2)", border: "1px solid var(--border)", borderRadius: 8, padding: "10px 14px", minWidth: 160 }}>
                  <div style={{ fontSize: 11, fontWeight: 700, color: "var(--text2)", marginBottom: 8, textTransform: "uppercase", letterSpacing: ".05em" }}>
                    {planet}
                  </div>
                  <div style={{ display: "flex", flexDirection: "column", gap: 4 }}>
                    {stns.map((s) => (
                      <div key={s.code} style={{ display: "flex", alignItems: "center", gap: 8 }}>
                        <span style={{ fontFamily: "monospace", fontSize: 12, fontWeight: 700, color: s.lagrange === "GROUND" || s.lagrange === "ORBIT" ? "var(--green)" : "var(--accent)", minWidth: 54 }}>
                          {s.code}
                        </span>
                        {s.name && <span style={{ fontSize: 11, color: "var(--text2)" }}>{s.name}</span>}
                      </div>
                    ))}
                  </div>
                </div>
              ))}
              {jpStations.length > 0 && (
                <div style={{ background: "var(--bg2)", border: "1px solid var(--border)", borderRadius: 8, padding: "10px 14px", minWidth: 180 }}>
                  <div style={{ fontSize: 11, fontWeight: 700, color: "var(--text2)", marginBottom: 8, textTransform: "uppercase", letterSpacing: ".05em" }}>
                    Jump Points
                  </div>
                  <div style={{ display: "flex", flexDirection: "column", gap: 4 }}>
                    {jpStations.map((s) => (
                      <div key={s.code} style={{ fontSize: 12, color: "var(--text2)" }}>{s.name}</div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </div>
        );
      })}
    </div>
  );
}

export default function RefineryPage() {
  const methods = useApi<Method[]>("/methods");
  const orePairs = useApi<OrePairs>("/ores");
  const stations = useApi<Station[]>("/refinery-stations");
  const [tab, setTab] = useState<"ship" | "roc" | "fps">("ship");

  const shipOres = orePairs.data?.ship ?? [];
  const rocOres  = orePairs.data?.roc  ?? [];
  const fpsOres  = orePairs.data?.fps  ?? [];

  return (
    <div style={{ display: "flex", flexDirection: "column", height: "100%", overflowY: "auto" }}>
      <div style={{ padding: "16px 20px", borderBottom: "1px solid var(--border)" }}>
        <h1 style={{ fontSize: 16, fontWeight: 700 }}>Refinery</h1>
      </div>

      <div style={{ padding: "20px", display: "flex", flexDirection: "column", gap: 32 }}>
        <section>
          <h2 style={{ fontSize: 13, fontWeight: 700, color: "var(--text2)", marginBottom: 12, textTransform: "uppercase", letterSpacing: ".05em" }}>
            Refining Methods
          </h2>
          {methods.loading
            ? <p style={{ color: "var(--text2)" }}>Loading…</p>
            : methods.error
            ? <p style={{ color: "var(--red)" }}>Error: {methods.error}</p>
            : <MethodsTable data={methods.data ?? []} />
          }
        </section>

        <section>
          <div style={{ display: "flex", alignItems: "center", gap: 16, marginBottom: 12 }}>
            <h2 style={{ fontSize: 13, fontWeight: 700, color: "var(--text2)", textTransform: "uppercase", letterSpacing: ".05em" }}>
              Ore Pairs
            </h2>
            <div style={{ display: "flex", gap: 4 }}>
              {([
                ["ship", `Ship Mining (${shipOres.length})`],
                ["roc",  `ROC Mining (${rocOres.length})`],
                ["fps",  `FPS Mining (${fpsOres.length})`],
              ] as const).map(([t, label]) => (
                <button
                  key={t}
                  onClick={() => setTab(t)}
                  style={{
                    padding: "3px 12px", borderRadius: 4, border: "1px solid var(--border)",
                    background: tab === t ? "var(--accent)" : "transparent",
                    color: tab === t ? "#fff" : "var(--text2)", cursor: "pointer", fontSize: 12, fontWeight: 600,
                  }}
                >
                  {label}
                </button>
              ))}
            </div>
          </div>
          {orePairs.loading
            ? <p style={{ color: "var(--text2)" }}>Loading…</p>
            : orePairs.error
            ? <p style={{ color: "var(--red)" }}>Error: {orePairs.error}</p>
            : <OresTable ores={tab === "ship" ? shipOres : tab === "roc" ? rocOres : fpsOres} />
          }
        </section>

        <section>
          <h2 style={{ fontSize: 13, fontWeight: 700, color: "var(--text2)", marginBottom: 14, textTransform: "uppercase", letterSpacing: ".05em" }}>
            Stations avec raffinerie ({stations.data?.length ?? "…"})
          </h2>
          {stations.loading
            ? <p style={{ color: "var(--text2)" }}>Loading…</p>
            : stations.error
            ? <p style={{ color: "var(--red)" }}>Error: {stations.error}</p>
            : <StationsSection stations={stations.data ?? []} />
          }
        </section>
      </div>
    </div>
  );
}

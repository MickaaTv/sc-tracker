import React, { useState, useEffect, useRef } from "react";

const API = "http://127.0.0.1:8765";

export interface Hardpoint {
  name: string;
  type: string;
  min_size: number;
  max_size: number;
  flags: string[];
  default_item: string | null;
}

export interface ShipDetail {
  class_name: string;
  display_name?: string;
  name?: string;
  sub_type?: string;
  size?: number;
  mass?: number;
  source?: string;
  hardpoints?: Hardpoint[];
}

interface Component {
  name?: string;
  class_name?: string;
  size?: number;
  grade?: string;
  manufacturer?: string;
  stats?: Record<string, number>;
  [key: string]: unknown;
}

// ── Hardpoint categories ──────────────────────────────────────────────────────

const CATEGORIES = [
  { name: "Combat",     color: "#f85149", types: new Set(["Turret", "TurretBase", "WeaponGun", "WeaponMining", "MissileLauncher", "MiningModifier"]) },
  { name: "Systems",    color: "#58a6ff", types: new Set(["PowerPlant", "Cooler", "Shield", "QuantumDrive", "Radar", "Ping"]) },
  { name: "Propulsion", color: "#d29922", types: new Set(["MainThruster", "ManneuveringThruster", "FuelIntake", "FuelTank", "QuantumFuelTank"]) },
  { name: "Support",    color: "#3fb950", types: new Set(["Cargo", "Seat", "Armor", "SelfDestruct", "CommsController", "CoolerController", "PowerController", "FlightController", "LandingSystem"]) },
] as const;

const HP_TO_STATS: Record<string, string> = {
  PowerPlant: "powerplant", Cooler: "cooler", Shield: "shield",
  QuantumDrive: "quantumdrive", MainThruster: "thruster", ManneuveringThruster: "thruster",
  FuelIntake: "fuel_intake", FuelTank: "fuel_tank", Radar: "radar",
  Ping: "ping", WeaponMining: "mining_laser",
};

const HIDDEN_TYPES = new Set(["Door", "Paints", "Paint"]);

function categorize(hardpoints: Hardpoint[]) {
  const result: Array<{ name: string; color: string; slots: Hardpoint[] }> = [];
  for (const cat of CATEGORIES) {
    const slots = hardpoints.filter((hp) => cat.types.has(hp.type as never));
    if (slots.length) result.push({ name: cat.name, color: cat.color, slots });
  }
  const known = new Set(CATEGORIES.flatMap((c) => [...c.types]));
  const other = hardpoints.filter((hp) => !known.has(hp.type as never) && !HIDDEN_TYPES.has(hp.type));
  if (other.length) result.push({ name: "Autre", color: "#8b949e", slots: other });
  return result;
}

function colorOf(type: string): string {
  for (const c of CATEGORIES) if (c.types.has(type as never)) return c.color;
  return "#8b949e";
}

// ── Image hook (via local API proxy) ─────────────────────────────────────────

function useShipImage(ship: ShipDetail): string | null {
  const [url, setUrl] = useState<string | null>(null);
  useEffect(() => {
    setUrl(null);
    let cancelled = false;
    const dn = encodeURIComponent(ship.display_name || ship.name || "");
    const cn = encodeURIComponent(ship.class_name);
    fetch(`${API}/ship-image?class_name=${cn}&display_name=${dn}`)
      .then((r) => r.json())
      .then((d: { image: string | null }) => { if (!cancelled) setUrl(d.image); })
      .catch(() => {});
    return () => { cancelled = true; };
  }, [ship.class_name]);
  return url;
}

// ── Component fetch ───────────────────────────────────────────────────────────

async function fetchComponents(hpType: string, minSize: number, maxSize: number): Promise<Component[]> {
  const statsCat = HP_TO_STATS[hpType];
  if (statsCat) {
    // Rich stats from DCB
    const r = await fetch(`${API}/components/stats?category=${statsCat}`);
    const data: Record<string, Component[]> = await r.json();
    const items = data[statsCat] ?? [];
    return items.filter((c) => {
      const s = c.size ?? 0;
      return s >= minSize && s <= maxSize;
    });
  }
  // Fallback: by-type endpoint
  const r = await fetch(`${API}/components/by-type`);
  const data: Record<string, Array<{ name: string; class_name: string; size: number }>> = await r.json();
  const items = data[hpType] ?? [];
  return items
    .filter((c) => c.size >= minSize && c.size <= maxSize)
    .map((c) => ({ name: c.name, class_name: c.class_name, size: c.size }));
}

// ── Main panel ───────────────────────────────────────────────────────────────

interface Props {
  ship: ShipDetail;
  onClose: () => void;
}

type Loadout = Record<string, string>;   // hardpoint.name → component class_name

export default function ShipDetailPanel({ ship, onClose }: Props) {
  const imageUrl = useShipImage(ship);
  const [imgError, setImgError] = useState(false);
  const [loadout, setLoadout] = useState<Loadout>({});
  const [pickerSlot, setPickerSlot] = useState<Hardpoint | null>(null);
  const [pickerItems, setPickerItems] = useState<Component[]>([]);
  const [pickerLoading, setPickerLoading] = useState(false);
  const pickerRef = useRef<HTMLDivElement>(null);

  const hardpoints = ship.hardpoints ?? [];
  const groups = categorize(hardpoints);
  const shipName = ship.display_name || ship.name || ship.class_name;

  useEffect(() => { setImgError(false); setLoadout({}); setPickerSlot(null); }, [ship.class_name]);

  function openPicker(hp: Hardpoint) {
    if (pickerSlot?.name === hp.name) { setPickerSlot(null); return; }
    setPickerSlot(hp);
    setPickerItems([]);
    setPickerLoading(true);
    fetchComponents(hp.type, hp.min_size, hp.max_size)
      .then((items) => { setPickerItems(items); })
      .catch(() => {})
      .finally(() => setPickerLoading(false));
    // Scroll picker into view after render
    setTimeout(() => pickerRef.current?.scrollIntoView({ behavior: "smooth", block: "nearest" }), 80);
  }

  function selectComponent(hp: Hardpoint, comp: Component) {
    const key = comp.class_name ?? comp.name ?? "";
    setLoadout((prev) => ({ ...prev, [hp.name]: key }));
    setPickerSlot(null);
  }

  return (
    <div style={{ width: 460, flexShrink: 0, height: "100%", display: "flex", flexDirection: "column", background: "var(--bg2)", borderLeft: "1px solid var(--border)", overflow: "hidden" }}>

      {/* Header */}
      <div style={{ padding: "12px 16px", borderBottom: "1px solid var(--border)", background: "var(--bg)", display: "flex", alignItems: "center", justifyContent: "space-between", flexShrink: 0 }}>
        <div>
          <div style={{ fontWeight: 700, fontSize: 14 }}>{shipName}</div>
          <div style={{ color: "var(--text2)", fontSize: 11, marginTop: 1, fontFamily: "monospace" }}>{ship.class_name}</div>
        </div>
        <button onClick={onClose} style={{ width: 26, height: 26, borderRadius: 6, background: "var(--bg3)", border: "1px solid var(--border)", color: "var(--text2)", fontSize: 15, display: "flex", alignItems: "center", justifyContent: "center" }}>×</button>
      </div>

      <div style={{ flex: 1, overflowY: "auto" }}>

        {/* Hologram zone */}
        <div style={{ position: "relative", height: 200, display: "flex", alignItems: "center", justifyContent: "center", background: "linear-gradient(180deg, rgba(88,166,255,0.07) 0%, var(--bg) 100%)", borderBottom: "1px solid var(--border)", overflow: "hidden" }}>
          <div style={{ position: "absolute", inset: 0, zIndex: 2, pointerEvents: "none", backgroundImage: "repeating-linear-gradient(0deg, transparent, transparent 2px, rgba(0,0,0,.12) 2px, rgba(0,0,0,.12) 4px)" }} />
          <div style={{ position: "absolute", inset: 0, zIndex: 1, pointerEvents: "none", boxShadow: "inset 0 0 60px rgba(88,166,255,0.08)" }} />
          {/* Corner brackets */}
          {[{top:8,left:8},{top:8,right:8},{bottom:8,left:8},{bottom:8,right:8}].map((pos, i) => (
            <div key={i} style={{ position: "absolute", width: 14, height: 14, zIndex: 3, borderTop: i < 2 ? "1px solid rgba(88,166,255,0.45)" : undefined, borderBottom: i >= 2 ? "1px solid rgba(88,166,255,0.45)" : undefined, borderLeft: i % 2 === 0 ? "1px solid rgba(88,166,255,0.45)" : undefined, borderRight: i % 2 === 1 ? "1px solid rgba(88,166,255,0.45)" : undefined, ...pos }} />
          ))}
          {imageUrl && !imgError ? (
            <img src={imageUrl} alt={shipName} onError={() => setImgError(true)}
              style={{ maxWidth: "90%", maxHeight: "90%", objectFit: "contain", filter: "hue-rotate(190deg) saturate(0.55) brightness(1.35) contrast(1.1)", mixBlendMode: "screen", position: "relative", zIndex: 0 }} />
          ) : (
            <HologramPlaceholder />
          )}
        </div>

        {/* Stats strip */}
        <div style={{ display: "flex", borderBottom: "1px solid var(--border)", background: "var(--bg)", flexShrink: 0 }}>
          {[
            { label: "Taille", value: ship.size != null ? `S${ship.size}` : "—" },
            { label: "Masse",  value: ship.mass != null ? `${(ship.mass / 1000).toFixed(0)} t` : "—" },
            { label: "Type",   value: ship.sub_type?.replace("Vehicle_", "") ?? "—" },
            { label: "Source", value: ship.source ?? "—" },
          ].map(({ label, value }, i, a) => (
            <div key={label} style={{ flex: 1, textAlign: "center", padding: "9px 6px", borderRight: i < a.length - 1 ? "1px solid var(--border)" : undefined }}>
              <div style={{ color: "var(--text2)", fontSize: 10, textTransform: "uppercase", letterSpacing: "0.05em" }}>{label}</div>
              <div style={{ fontWeight: 600, fontSize: 12, marginTop: 3 }}>{value}</div>
            </div>
          ))}
        </div>

        {/* Hardpoints */}
        <div style={{ padding: "14px 14px 6px" }}>
          {hardpoints.length === 0 ? (
            <div style={{ textAlign: "center", color: "var(--text2)", fontSize: 12, padding: "24px 0" }}>Aucun hardpoint — vaisseau DCB uniquement</div>
          ) : (
            groups.map((g) => (
              <div key={g.name} style={{ marginBottom: 16 }}>
                <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 8, fontSize: 10, fontWeight: 700, textTransform: "uppercase", letterSpacing: "0.08em", color: g.color }}>
                  <span style={{ flex: 1, height: 1, background: `${g.color}33` }} />
                  {g.name}
                  <span style={{ flex: 1, height: 1, background: `${g.color}33` }} />
                </div>
                <div style={{ display: "flex", flexWrap: "wrap", gap: 6 }}>
                  {g.slots.map((hp) => (
                    <HardpointSlot
                      key={hp.name} hp={hp} color={g.color}
                      selected={loadout[hp.name]}
                      isActive={pickerSlot?.name === hp.name}
                      onClick={() => openPicker(hp)}
                    />
                  ))}
                </div>
              </div>
            ))
          )}
        </div>

        {/* Component picker */}
        {pickerSlot && (
          <div ref={pickerRef} style={{ margin: "0 14px 20px", borderRadius: 8, border: "1px solid var(--border)", background: "var(--bg)", overflow: "hidden" }}>
            <div style={{ padding: "10px 14px", borderBottom: "1px solid var(--border)", display: "flex", alignItems: "center", justifyContent: "space-between", background: `${colorOf(pickerSlot.type)}14` }}>
              <span style={{ fontSize: 12, fontWeight: 700, color: colorOf(pickerSlot.type) }}>
                {pickerSlot.type} · S{pickerSlot.min_size}{pickerSlot.min_size !== pickerSlot.max_size ? `–${pickerSlot.max_size}` : ""}
              </span>
              <button onClick={() => setPickerSlot(null)} style={{ color: "var(--text2)", fontSize: 14, padding: "0 4px" }}>×</button>
            </div>
            <div style={{ maxHeight: 260, overflowY: "auto" }}>
              {pickerLoading ? (
                <div style={{ padding: "16px", textAlign: "center", color: "var(--text2)", fontSize: 12 }}>Chargement…</div>
              ) : pickerItems.length === 0 ? (
                <div style={{ padding: "16px", textAlign: "center", color: "var(--text2)", fontSize: 12 }}>Aucun composant compatible</div>
              ) : (
                pickerItems.map((comp, i) => (
                  <ComponentRow
                    key={comp.class_name ?? i}
                    comp={comp}
                    isSelected={loadout[pickerSlot.name] === (comp.class_name ?? comp.name)}
                    onClick={() => selectComponent(pickerSlot, comp)}
                  />
                ))
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

// ── Sub-components ────────────────────────────────────────────────────────────

function HologramPlaceholder() {
  return (
    <div style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: 10, opacity: 0.45 }}>
      <svg width="130" height="76" viewBox="0 0 130 76" fill="none">
        <path d="M65,6 L100,70 L30,70 Z" stroke="rgba(88,166,255,0.7)" strokeWidth="1.5" fill="rgba(88,166,255,0.04)" />
        <path d="M34,66 L6,60 L18,52 L32,52" stroke="rgba(88,166,255,0.5)" strokeWidth="1.2" fill="none" />
        <path d="M96,66 L124,60 L112,52 L98,52" stroke="rgba(88,166,255,0.5)" strokeWidth="1.2" fill="none" />
        <circle cx="65" cy="28" r="5" stroke="rgba(88,166,255,0.6)" strokeWidth="1" fill="none" />
        <line x1="42" y1="70" x2="88" y2="70" stroke="rgba(88,166,255,0.8)" strokeWidth="2" />
        <line x1="65" y1="6" x2="65" y2="70" stroke="rgba(88,166,255,0.15)" strokeWidth="1" strokeDasharray="4,3" />
      </svg>
      <span style={{ fontSize: 10, letterSpacing: "0.12em", color: "rgba(88,166,255,0.5)" }}>NO IMAGERY</span>
    </div>
  );
}

function HardpointSlot({ hp, color, selected, isActive, onClick }: {
  hp: Hardpoint; color: string; selected?: string; isActive: boolean; onClick: () => void;
}) {
  const [hovered, setHovered] = useState(false);
  const sizeLabel = hp.min_size === hp.max_size ? `S${hp.max_size}` : `S${hp.min_size}–${hp.max_size}`;
  const active = isActive || hovered;

  return (
    <div
      onClick={onClick}
      onMouseEnter={() => setHovered(true)}
      onMouseLeave={() => setHovered(false)}
      title={hp.name}
      style={{
        minWidth: 118, cursor: "pointer", borderRadius: 6, padding: "7px 10px",
        background: isActive ? `${color}18` : hovered ? `${color}10` : "var(--bg3)",
        border: `1px solid ${active ? color : selected ? `${color}66` : "var(--border)"}`,
        transition: "border-color .12s, background .12s",
        display: "flex", flexDirection: "column", gap: 3,
      }}
    >
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 6 }}>
        <span style={{ fontSize: 11, fontWeight: 600, color: "var(--text)" }}>{hp.type}</span>
        <span style={{ fontSize: 10, fontWeight: 700, padding: "1px 5px", borderRadius: 4, background: `${color}22`, color, border: `1px solid ${color}44` }}>{sizeLabel}</span>
      </div>
      <span style={{ fontSize: 10, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap", color: selected ? "var(--text)" : `${color}66`, fontStyle: selected ? "normal" : "italic" }}>
        {selected || hp.default_item || "empty"}
      </span>
    </div>
  );
}

function ComponentRow({ comp, isSelected, onClick }: {
  comp: Component; isSelected: boolean; onClick: () => void;
}) {
  const [hovered, setHovered] = useState(false);
  const cn   = String(comp.class_name ?? "");
  // Derive a display name: prefer explicit name, else prettify class_name
  const name = comp.name
    ? String(comp.name)
    : cn.replace(/^[a-z]+_/, "").replace(/_/g, " ").replace(/\bscitem\b/i, "").trim() || cn;

  // Stats: prefer nested stats object, else flat numeric fields
  const flatStats = comp.stats ?? {};
  const statEntries = Object.entries(flatStats).filter(([, v]) => typeof v === "number").slice(0, 3) as [string, number][];

  return (
    <div
      onClick={onClick}
      onMouseEnter={() => setHovered(true)}
      onMouseLeave={() => setHovered(false)}
      style={{
        padding: "9px 14px", borderBottom: "1px solid var(--border)", cursor: "pointer",
        background: isSelected ? "rgba(88,166,255,0.1)" : hovered ? "var(--bg3)" : undefined,
        display: "flex", alignItems: "center", gap: 10,
        transition: "background .1s",
      }}
    >
      {/* Selection indicator */}
      <div style={{ width: 6, height: 6, borderRadius: "50%", flexShrink: 0, background: isSelected ? "var(--accent)" : "transparent", border: `1px solid ${isSelected ? "var(--accent)" : "var(--border)"}` }} />

      <div style={{ flex: 1, minWidth: 0 }}>
        <div style={{ fontWeight: isSelected ? 700 : 400, fontSize: 12, color: "var(--text)", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{name}</div>
        {cn && cn !== name && (
          <div style={{ fontSize: 10, color: "var(--text2)", fontFamily: "monospace", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{cn}</div>
        )}
      </div>

      {/* Key stats */}
      <div style={{ display: "flex", gap: 8, flexShrink: 0 }}>
        {comp.size != null && (
          <span style={{ fontSize: 10, color: "var(--accent)", fontWeight: 600 }}>S{String(comp.size)}</span>
        )}
        {comp.grade != null && (
          <span style={{ fontSize: 10, color: "var(--text2)" }}>G{String(comp.grade)}</span>
        )}
        {statEntries.map(([k, v]) => (
          <span key={k} style={{ fontSize: 10, color: "var(--text2)" }}>
            {k.replace(/_/g, " ")}: {v.toFixed(0)}
          </span>
        ))}
      </div>
    </div>
  );
}

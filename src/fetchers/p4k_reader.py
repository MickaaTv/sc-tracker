"""
Read vehicles directly from Data.p4k (SC 4.8+).
Extracts: name, sub-type, size, mass, hardpoints (component slots).
"""
import ctypes
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Optional
from src.fetchers.dcb_utils import find_p4k, NPC_EXCLUDE_EXACT, NPC_EXCLUDE_PATTERNS

VEH_XML_PREFIX = "Data/Scripts/Entities/Vehicles/Implementations/Xml/"

# Catégories basées sur le subType
SHIP_SUBTYPES   = {"Vehicle_Spaceship"}
VEH_SUBTYPES    = {"Vehicle_GroundVehicle", "Vehicle_Hover"}

# Re-export from dcb_utils so api/main.py can import from either location
_NPC_EXCLUDE_EXACT    = NPC_EXCLUDE_EXACT
_NPC_EXCLUDE_PATTERNS = NPC_EXCLUDE_PATTERNS

# ItemPort flags à ignorer (non-éditables = composants fixes du jeu)
_SKIP_FLAGS = {"invisible", "uneditable"}

# Types de composants intéressants (dans l'ordre d'affichage)
COMPONENT_DISPLAY_ORDER = [
    "PowerPlant", "Cooler", "Shield", "QuantumDrive",
    "MainThruster", "ManneuveringThruster", "Radar", "Ping",
    "WeaponGun", "WeaponMining", "MiningModifier",
    "Turret", "TurretBase",
    "Seat", "Armor", "Cargo", "FuelIntake", "FuelTank",
    "QuantumFuelTank", "SelfDestruct", "CommsController",
    "CoolerController", "PowerController", "FlightController",
    "LandingSystem",
]


def _find_p4k() -> Optional[Path]:
    return find_p4k()


def _parse_cryxmlb(raw: bytes) -> ET.Element:
    """Parse un fichier CryXmlB binaire en ElementTree."""
    from scdatatools.engine.cryxml.defs import (
        CryXMLBHeader, CryXMLBNode, CryXMLBAttribute, CryXMLBNodeIndex,
    )
    hdr = CryXMLBHeader.from_buffer_copy(raw[:ctypes.sizeof(CryXMLBHeader)])
    ns  = ctypes.sizeof(CryXMLBNode)
    as_ = ctypes.sizeof(CryXMLBAttribute)
    is_ = ctypes.sizeof(CryXMLBNodeIndex)

    nodes = (CryXMLBNode * hdr.node_count).from_buffer_copy(
        raw[hdr.node_table_offset: hdr.node_table_offset + hdr.node_count * ns])
    attrs = (CryXMLBAttribute * hdr.attributes_count).from_buffer_copy(
        raw[hdr.attributes_table_offset: hdr.attributes_table_offset + hdr.attributes_count * as_])
    children = (CryXMLBNodeIndex * hdr.child_table_count).from_buffer_copy(
        raw[hdr.child_table_offset: hdr.child_table_offset + hdr.child_table_count * is_])
    str_data = raw[hdr.string_data_offset: hdr.string_data_offset + hdr.string_data_size]

    def gs(offset: int) -> str:
        if not offset:
            return ""
        end = str_data.index(b'\x00', offset)
        return str_data[offset:end].decode('utf-8', 'replace')

    def build(ni: int) -> ET.Element:
        node = nodes[ni]
        el = ET.Element(gs(node.tag_string_offset))
        txt = gs(node.content_string_offset)
        if txt:
            el.text = txt
        for ai in range(node.first_attribute_index,
                        node.first_attribute_index + node.attribute_count):
            a = attrs[ai]
            el.set(gs(a.key_string_offset), gs(a.value_string_offset))
        for ci in range(node.first_child_index,
                        node.first_child_index + node.child_count):
            el.append(build(children[ci].index))
        return el

    return build(0)


def _extract_hardpoints(root: ET.Element) -> list[dict]:
    """Extrait récursivement tous les hardpoints éditables."""
    hardpoints = []
    _collect_ports(root, hardpoints)
    # Dédupliquer et filtrer les slots sans type connu
    seen = set()
    result = []
    for hp in hardpoints:
        key = hp["name"]
        if key not in seen and hp["type"]:
            seen.add(key)
            result.append(hp)
    # Trier : composants intéressants d'abord
    def sort_key(h):
        t = h["type"]
        try:
            return (COMPONENT_DISPLAY_ORDER.index(t), h["name"])
        except ValueError:
            return (len(COMPONENT_DISPLAY_ORDER), h["name"])
    return sorted(result, key=sort_key)


def _collect_ports(el: ET.Element, out: list):
    """Parcours récursif pour trouver les <Part class='ItemPort'>."""
    if el.tag == "Part" and el.get("class") == "ItemPort":
        port_el = el.find("ItemPort")
        if port_el is not None:
            flags = {f.strip() for f in port_el.get("flags", "").split() if f.strip()}
            # Garder uniquement les ports éditables et visibles
            if not flags.intersection(_SKIP_FLAGS):
                types_el = port_el.find("Types")
                port_type = ""
                if types_el is not None:
                    type_el = types_el.find("Type")
                    if type_el is not None:
                        port_type = type_el.get("type", "")
                try:
                    min_sz = int(port_el.get("minSize", 0))
                    max_sz = int(port_el.get("maxSize", 0))
                except (ValueError, TypeError):
                    min_sz = max_sz = 0
                # Default equipped item: first non-ItemPort child Part
                default_item = None
                parts_el = el.find("Parts")
                if parts_el is not None:
                    for child in parts_el:
                        if child.tag == "Part" and child.get("class") != "ItemPort":
                            cname = child.get("name", "")
                            if len(cname) > 3:
                                default_item = cname.lower()
                                break

                out.append({
                    "name":         el.get("name", ""),
                    "type":         port_type,
                    "min_size":     min_sz,
                    "max_size":     max_sz,
                    "flags":        sorted(flags),
                    "default_item": default_item,
                })
    for child in el:
        _collect_ports(child, out)


def _parse_vehicle_xml(raw: bytes) -> Optional[dict]:
    """Parse un fichier véhicule XML et retourne les données structurées."""
    try:
        root = _parse_cryxmlb(raw)
    except Exception:
        return None

    name     = root.get("name", "")
    dispname = root.get("displayname", "") or name
    sub_type = root.get("subType", "")
    size     = root.get("size", "")
    try:
        size = int(size)
    except (ValueError, TypeError):
        size = 0

    # Masse depuis la première Part principale
    mass = 0.0
    main_part = root.find(".//Parts/Part")
    if main_part is not None:
        try:
            mass = float(main_part.get("mass", 0))
        except (ValueError, TypeError):
            pass

    hardpoints = _extract_hardpoints(root)

    return {
        "name":        name,
        "display_name": dispname,
        "class_name":  name.lower(),
        "sub_type":    sub_type,
        "size":        size,
        "mass":        mass,
        "hardpoints":  hardpoints,
        "source":      "p4k",
    }


def read_vehicles_from_p4k(p4k_path=None) -> dict[str, list[dict]]:
    """
    Lit tous les véhicules depuis le p4k.
    Retourne {"ships": [...], "vehicles": [...]} avec hardpoints.
    """
    from scdatatools.p4k import P4KFile

    path = Path(p4k_path) if p4k_path else _find_p4k()
    empty = {"ships": [], "vehicles": []}
    if not path or not path.exists():
        return empty

    try:
        p4k = P4KFile(str(path))
    except Exception:
        return empty

    names = p4k.namelist()
    xml_files = [n for n in names
                 if n.startswith(VEH_XML_PREFIX) and n.endswith(".xml")]

    ships, vehicles = [], []
    for fname in xml_files:
        try:
            raw  = p4k.read(fname)
            data = _parse_vehicle_xml(raw)
            if not data:
                continue

            # Filtre NPC / assets non-joueur
            cn = data["class_name"]  # déjà en minuscules
            if cn in _NPC_EXCLUDE_EXACT:
                continue
            if any(pat in cn for pat in _NPC_EXCLUDE_PATTERNS):
                continue

            sub = data["sub_type"]
            if sub in SHIP_SUBTYPES:
                ships.append(data)
            elif sub in VEH_SUBTYPES:
                vehicles.append(data)
            # Ignore autres sous-types (tourelles standalone, etc.)
        except Exception:
            continue

    p4k.close()

    ships.sort(key=lambda x: x["name"])
    vehicles.sort(key=lambda x: x["name"])
    return {"ships": ships, "vehicles": vehicles}


def get_p4k_version(p4k_path=None) -> str:
    """Retourne la version SC depuis build_manifest.id à côté du p4k."""
    path = Path(p4k_path) if p4k_path else _find_p4k()
    if not path:
        return "unknown"
    manifest = path.parent / "build_manifest.id"
    if not manifest.exists():
        return "unknown"
    try:
        import json
        data = json.loads(manifest.read_text(encoding="utf-8"))
        branch = data.get("Data", {}).get("Branch", "")
        date   = data.get("Data", {}).get("BuildDateStamp", "")
        return f"{branch} ({date})" if branch else "unknown"
    except Exception:
        return "unknown"

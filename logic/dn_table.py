# logic/dn_table.py

from typing import List, Dict, Optional

# Tabelle aus deiner Vorgabe (DN; d1 (mm); verfügbare s (mm))
DN_TABLE: List[Dict] = [
    {"dn": 10, "d1_mm": 17.2, "s_list": [1.6, 2.0, 2.3]},
    {"dn": 15, "d1_mm": 21.3, "s_list": [1.6, 2.0, 2.6, 3.0]},
    {"dn": 20, "d1_mm": 26.9, "s_list": [1.6, 2.0, 2.6, 3.0]},
    {"dn": 25, "d1_mm": 33.7, "s_list": [1.6, 2.0, 2.6, 3.0, 3.2]},
    {"dn": 32, "d1_mm": 42.4, "s_list": [1.6, 2.0, 2.6, 3.0, 3.2]},
    {"dn": 40, "d1_mm": 48.3, "s_list": [1.6, 2.0, 2.6, 3.0, 3.2, 3.6, 4.0]},
    {"dn": 50, "d1_mm": 60.3, "s_list": [1.6, 2.0, 2.6, 2.9, 3.0, 3.2, 3.6, 4.0]},
    {"dn": 65, "d1_mm": 76.1, "s_list": [2.0, 2.3, 2.6, 2.9, 3.2, 3.6, 4.0]},
    {"dn": 80, "d1_mm": 88.9, "s_list": [2.0, 2.3, 2.6, 2.9, 3.0, 3.2, 3.6, 4.0]},
    {"dn": 100, "d1_mm": 114.3, "s_list": [2.0, 2.6, 2.9, 3.0, 3.2, 3.6, 4.0, 5.0]},
    {"dn": 125, "d1_mm": 139.7, "s_list": [2.0, 2.6, 3.0, 4.0]},
    {"dn": 150, "d1_mm": 168.3, "s_list": [2.0, 2.6, 3.0, 4.0, 5.0]},
    {"dn": 175, "d1_mm": 193.7, "s_list": []},  # keine Angabe
    {"dn": 200, "d1_mm": 219.1, "s_list": [2.0, 2.6, 3.0, 4.0, 5.0]},
    {"dn": 250, "d1_mm": 273.0, "s_list": [2.0, 2.6, 3.0, 4.0, 5.0]},
    {"dn": 300, "d1_mm": 323.9, "s_list": [2.6, 3.0, 4.0, 5.0]},
    {"dn": 350, "d1_mm": 355.6, "s_list": [3.0, 4.0]},
    {"dn": 400, "d1_mm": 406.4, "s_list": [3.0, 4.0, 5.0]},
    {"dn": 450, "d1_mm": 457.2, "s_list": [3.0, 4.0]},
    {"dn": 500, "d1_mm": 508.0, "s_list": [3.0, 4.0, 5.0]},
    {"dn": 600, "d1_mm": 609.6, "s_list": [3.0, 4.0, 5.0]},
    {"dn": 700, "d1_mm": 711.2, "s_list": [4.0]},
    {"dn": 800, "d1_mm": 812.8, "s_list": [4.0]},
    {"dn": 900, "d1_mm": 914.0, "s_list": []},  # keine Angabe
    {"dn": 1000, "d1_mm": 1016.0, "s_list": []},  # keine Angabe
]

def dn_list() -> List[int]:
    return sorted({row["dn"] for row in DN_TABLE})

def d1_list_for_dn(dn: int) -> List[float]:
    return [row["d1_mm"] for row in DN_TABLE if row["dn"] == dn]

def s_list_for_dn_d1(dn: int, d1_mm: float) -> List[float]:
    for row in DN_TABLE:
        if row["dn"] == dn and abs(row["d1_mm"] - d1_mm) < 1e-6:
            return row["s_list"]
    return []

def inner_diameter_m(dn: int, d1_mm: float, s_mm: float) -> Optional[float]:
    if d1_mm is None or s_mm is None:
        return None
    Di_mm = d1_mm - 2.0 * s_mm
    if Di_mm <= 0:
        return None
    return Di_mm / 1000.0
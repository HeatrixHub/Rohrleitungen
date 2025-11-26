# logic/compat.py

def _as_float(x, default=None):
    try:
        if x is None:
            return default
        if isinstance(x, (int, float)):
            return float(x)
        s = str(x).strip().replace(",", ".")
        return float(s)
    except Exception:
        return default

def _as_int(x, default=None):
    try:
        if x is None:
            return default
        return int(x)
    except Exception:
        return default

def _as_bool(x, default=False):
    try:
        if isinstance(x, bool):
            return x
        if isinstance(x, (int, float)):
            return bool(x)
        s = str(x).strip().lower()
        if s in ("true", "1", "yes", "ja"):
            return True
        if s in ("false", "0", "no", "nein"):
            return False
        return default
    except Exception:
        return default

def _ensure_keys(d, defaults: dict):
    for k, v in defaults.items():
        d.setdefault(k, v)

def migrate_project_data(data: dict) -> dict:
    """
    Wandelt ältere Projektdateien ins aktuelle Schema:
    - Typkonvertierungen (float/int/bool)
    - Defaults für fehlende Keys
    - None-sichere Werte
    """
    if not isinstance(data, dict):
        return {}

    # Name/Metadaten
    name = data.get("name")
    if name is not None:
        data["name"] = str(name)

    # Items normalisieren
    items = data.get("items", [])
    new_items = []
    for ent in items:
        t = ent.get("type")
        if t not in {"start","pipe","elbow","tee","valve","reducer","heater","storage"}:
            continue

        try:
            pos = ent.get("pos", [0, 0])
            x = _as_float(pos[0], 0.0); y = _as_float(pos[1], 0.0)
        except Exception:
            x, y = 0.0, 0.0
        ent["pos"] = [x, y]
        ent["rot"] = _as_float(ent.get("rot", 0.0), 0.0)

        if t == "start":
            props = ent.get("properties", {}) or {}
            p = _as_float(props.get("pressure"), 101325.0)
            T = _as_float(props.get("temperature"), 293.15)
            rho = _as_float(props.get("rho"), 1.2)
            mdot = _as_float(props.get("mass_flow"), 0.1)
            ent["properties"] = {"pressure": p, "temperature": T, "rho": rho, "mass_flow": mdot}

        elif t == "pipe":
            p = ent.get("params", {}) or {}
            length = _as_float(p.get("length"), 1.0)
            diameter = _as_float(p.get("diameter"), 0.1)
            rough = _as_float(p.get("roughness"), 1e-4)
            dn = _as_int(p.get("dn"))
            d1 = _as_float(p.get("d1_mm"))
            s = _as_float(p.get("s_mm"))
            ins = _as_float(p.get("insul_mm"), 0.0)
            ent["params"] = {"length": length, "diameter": diameter, "roughness": rough,
                             "dn": dn, "d1_mm": d1, "s_mm": s, "insul_mm": ins}

        elif t == "elbow":
            p = ent.get("params", {}) or {}
            ent["params"] = {
                "diameter": _as_float(p.get("diameter"), 0.1),
                "loss_method": str(p.get("loss_method") or "K"),
                "K": _as_float(p.get("K"), 0.9),
                "roughness": _as_float(p.get("roughness"), 1e-4),
                "radius": _as_float(p.get("radius"), 0.15),
                "theta_deg": _as_float(p.get("theta_deg"), 90.0),
                "dn": _as_int(p.get("dn")),
                "d1_mm": _as_float(p.get("d1_mm")),
                "s_mm": _as_float(p.get("s_mm")),
                "insul_mm": _as_float(p.get("insul_mm"), 0.0),
                "port_top_x_frac": _as_float(p.get("port_top_x_frac"), 0.25),
                "port_left_y_frac": _as_float(p.get("port_left_y_frac"), 0.25),
            }

        elif t == "tee":
            p = ent.get("params", {}) or {}
            ent["params"] = {
                "d_main": _as_float(p.get("d_main"), 0.1),
                "d_branch": _as_float(p.get("d_branch"), 0.1),
                "mode": str(p.get("mode") or "through"),
                "K_through": _as_float(p.get("K_through"), 0.6),
                "K_branch": _as_float(p.get("K_branch"), 1.8),
                "dn": _as_int(p.get("dn")),
                "d1_mm": _as_float(p.get("d1_mm")),
                "s_mm": _as_float(p.get("s_mm")),
                "insul_mm": _as_float(p.get("insul_mm"), 0.0),
                "main_y_frac": _as_float(p.get("main_y_frac"), 0.185),
                "branch_x_frac": _as_float(p.get("branch_x_frac"), 0.0),
            }

        elif t == "valve":
            p = ent.get("params", {}) or {}
            ent["params"] = {
                "diameter": _as_float(p.get("diameter"), 0.1),
                "K": _as_float(p.get("K"), 2.0),
                "dn": _as_int(p.get("dn")),
                "d1_mm": _as_float(p.get("d1_mm")),
                "s_mm": _as_float(p.get("s_mm")),
                "insul_mm": _as_float(p.get("insul_mm"), 0.0),
                "left_y_frac": _as_float(p.get("left_y_frac"), 0.75),
                "right_y_frac": _as_float(p.get("right_y_frac"), 0.75),
            }

        elif t == "reducer":
            p = ent.get("params", {}) or {}
            half_ang = _as_float(p.get("half_angle_deg"), 15.0)
            if half_ang is None or not (1.0 <= half_ang <= 45.0):
                half_ang = 15.0
            ent["params"] = {
                "d_in": _as_float(p.get("d_in"), 0.12),
                "d_out": _as_float(p.get("d_out"), 0.08),
                "K": _as_float(p.get("K"), 0.5),
                "mode": str(p.get("mode") or "conical"),
                "half_angle_deg": half_ang,
            }

        elif t == "heater" or t == "storage":
            p = ent.get("params", {}) or {}
            ent["params"] = {
                "diameter": _as_float(p.get("diameter"), 0.1),
                "dp_mode": str(p.get("dp_mode") or "fixed"),
                "dp_fixed_Pa": _as_float(p.get("dp_fixed_Pa"), 0.0),
                "K": _as_float(p.get("K"), 2.0),
                "T_out_K": _as_float(p.get("T_out_K"), 293.15),
                "left_y_frac": _as_float(p.get("left_y_frac"), 0.75),
                "right_y_frac": _as_float(p.get("right_y_frac"), 0.75),
            }

        new_items.append(ent)

    data["items"] = new_items

    conns = data.get("connections", [])
    new_conns = []
    for c in conns:
        if not isinstance(c, (list, tuple)) or len(c) != 4:
            continue
        a_id, ap, b_id, bp = c
        new_conns.append([str(a_id), _as_int(ap, 0), str(b_id), _as_int(bp, 0)])
    data["connections"] = new_conns

    sid = data.get("start_id")
    if sid is not None:
        data["start_id"] = str(sid)

    return data
# logic/pressure_loss.py

import math

# Standard-Luftwerte (Fallbacks, falls keine Werte aus dem Startblock vorliegen)
AIR_RHO_20C = 1.2041      # kg/m^3
AIR_MU_20C = 1.839e-5     # Pa·s (N·s/m^2)

def velocity_from_mass_flow(m_dot: float, rho: float, diameter: float) -> float:
    """v = ṁ / (ρ·A), A = π d² / 4"""
    area = math.pi * (diameter ** 2) / 4.0
    if rho <= 0 or area <= 0:
        return 0.0
    return m_dot / (rho * area)

def default_air_properties(T_K: float = 293.15, p_Pa: float = 101325.0) -> tuple[float, float]:
    """Einfache Luft-Eigenschaften: rho ≈ p/(R*T); mu via Sutherland-Formel."""
    R = 287.058
    rho = p_Pa / (R * T_K)
    # Sutherland-Formel für dynamische Viskosität
    C1 = 1.458e-6  # kg/(m·s·sqrt(K))
    S = 110.4      # K
    mu = C1 * (T_K ** 1.5) / (T_K + S)  # Pa·s
    return rho, mu

def dynamic_pressure(rho: float, v: float) -> float:
    """q = 0.5 ρ v²"""
    return 0.5 * rho * v * v

def reynolds(rho: float, v: float, d: float, mu: float) -> float:
    """Re = ρ v d / μ"""
    if mu <= 0 or d <= 0:
        return 0.0
    return rho * v * d / mu

def haaland_friction_factor(Re: float, rel_eps: float) -> float:
    """Haaland-Approximation für Darcy f (turbulent)."""
    if Re <= 0:
        return 0.0
    return 1.0 / ( -1.8 * math.log10( (rel_eps/3.7)**1.11 + 6.9/Re ) )**2

def swamee_jain_friction_factor(Re: float, rel_eps: float) -> float:
    """Swamee-Jain-Approximation für Darcy f (turbulent)."""
    if Re <= 0:
        return 0.0
    return 0.25 / ( math.log10(rel_eps/3.7 + 5.74/(Re**0.9)) )**2

def colebrook_white_iter(Re: float, rel_eps: float, f0: float = 0.02, itmax: int = 30) -> float:
    """Colebrook-White iterativ für Darcy f."""
    if Re <= 0:
        return 0.0
    if Re < 2300:
        return 64.0 / Re
    f = f0 if f0 > 0 else 0.02
    for _ in range(itmax):
        invsqrtf = -2.0 * math.log10(rel_eps/3.7 + 2.51/(Re*math.sqrt(f)))
        f_new = 1.0 / (invsqrtf**2)
        if abs(f_new - f) < 1e-8:
            break
        f = f_new
    return f

def blended_friction_factor(Re: float, rel_eps: float, method: str = "swamee-jain") -> float:
    """Glatte Blende laminar/Übergang/turbulent für Darcy f."""
    if Re <= 0:
        return 0.0
    if Re < 2000:
        return 64.0 / Re
    if method == "haaland":
        f_turb = haaland_friction_factor(Re, rel_eps)
    elif method == "colebrook":
        f_turb = colebrook_white_iter(Re, rel_eps)
    else:
        f_turb = swamee_jain_friction_factor(Re, rel_eps)
    if Re > 4000:
        return f_turb
    # Übergang 2000..4000 linear gemischt
    w = (Re - 2000.0) / 2000.0
    f_lam = 64.0 / Re
    return (1 - w) * f_lam + w * f_turb

def darcy_pipe_loss(length: float, diameter: float, rho: float, v: float, mu: float, roughness: float,
                    ff_method: str = "swamee-jain") -> tuple[float, float, float]:
    """
    Rohrverlust (Darcy-Weisbach): Δp = f * (L/D) * 0.5 ρ v²
    Rückgabe: (Δp, Re, f)
    """
    Re = reynolds(rho, v, diameter, mu)
    rel_eps = 0.0 if diameter <= 0 else max(0.0, roughness/diameter)
    f = blended_friction_factor(Re, rel_eps, method=ff_method)
    dp = f * (length/diameter) * dynamic_pressure(rho, v)
    return dp, Re, f

# ------------ Bögen / Fittings (Minor-Loss) ------------

def elbow_leq_over_d_from_rD_theta(r_over_D: float, theta_deg: float) -> float:
    """
    Näherung L_eq/D aus r/D und Winkel. 90°-Stützpunkte (typisch, anpassbar):
      r/D: 0.5→70, 1.0→50, 1.5→30, 2.0→20, 3.0→16
    Für andere Winkel: linear skaliert mit θ/90°.
    """
    table = [
        (0.5, 70.0),
        (1.0, 50.0),
        (1.5, 30.0),
        (2.0, 20.0),
        (3.0, 16.0),
    ]
    # clamp
    rD = max(min(r_over_D, table[-1][0]), table[0][0])
    # lineare Interpolation für 90°
    Leq90 = table[-1][1]
    for i in range(len(table)-1):
        x0, y0 = table[i]
        x1, y1 = table[i+1]
        if x0 <= rD <= x1:
            t = (rD - x0)/(x1 - x0) if x1 != x0 else 0.0
            Leq90 = y0 + t*(y1 - y0)
            break
    return Leq90 * (theta_deg / 90.0)

def elbow_pressure_loss(rho: float, v: float, mu: float, d: float, roughness: float,
                        mode: str = "Leq", K_const: float | None = None,
                        r_over_D: float = 1.5, theta_deg: float = 90.0,
                        ff_method: str = "swamee-jain") -> tuple[float, float, float, float]:
    """
    90°-Bogen:
      - mode="K":   Δp = ζ * 0.5 ρ v²  (ζ=K_const)
      - mode="Leq": Δp = f * (L_eq/D) * 0.5 ρ v², mit L_eq/D aus r/D, θ
    Rückgabe: (Δp, Re, f, ζ)
    """
    Re = reynolds(rho, v, d, mu)
    rel_eps = 0.0 if d <= 0 else max(0.0, roughness/d)
    f = blended_friction_factor(Re, rel_eps, method=ff_method)
    q = dynamic_pressure(rho, v)

    if mode == "K" and K_const is not None:
        zeta = K_const
    else:
        Leq_over_D = elbow_leq_over_d_from_rD_theta(r_over_D, theta_deg)
        zeta = f * Leq_over_D
    dp = zeta * q
    return dp, Re, f, zeta

def valve_k_from_opening_deg(opening_deg: float) -> float:
    """
    K-Wert der Klappe als Funktion des Öffnungswinkels (grobe Literaturwerte):
    30°:24, 40°:12, 50°:7, 60°:3.5, 70°:2, 80°:1, 90°:0.2
    """
    pts = [(30,24.0),(40,12.0),(50,7.0),(60,3.5),(70,2.0),(80,1.0),(90,0.2)]
    x = max(30.0, min(90.0, float(opening_deg)))
    for i in range(len(pts)-1):
        x0,y0 = pts[i]; x1,y1 = pts[i+1]
        if x0 <= x <= x1:
            t = (x - x0)/(x1 - x0)
            return y0 + t*(y1 - y0)
    return pts[-1][1]

def valve_pressure_loss(rho: float, v: float, K: float | None = None,
                        opening_deg: float | None = None) -> tuple[float, float]:
    """Klappe: Rückgabe (Δp, ζ)."""
    zeta = K if K is not None else valve_k_from_opening_deg(opening_deg if opening_deg is not None else 90.0)
    dp = zeta * dynamic_pressure(rho, v)
    return dp, zeta

def sudden_expansion_zeta(beta: float) -> float:
    """Plötzliche Erweiterung (scharfkantig): ζ = (1 - β²)², β = d1/d2."""
    return (1.0 - beta*beta)**2

def sudden_contraction_zeta(beta: float, Cc: float = 0.62) -> float:
    """Plötzliche Verengung (scharfkantig): ζ ≈ (1/Cc - 1)² (konservativ)."""
    return (1.0/Cc - 1.0)**2

def conical_reducer_zeta(beta: float, half_angle_deg: float | None) -> float:
    """
    Konische Verjüngung (kleiner Winkel) mit Richtwerten für K0 je Winkel:
      ≤7.5°:0.12, ≤15°:0.22, ≤25°:0.32, >25°:0.45
    ζ ≈ K0 * ((1/β²) - 1)

    Robust gegenüber None/NaN: Default 15°.
    """
    # robustes Winkel-Handling
    ang = 15.0
    try:
        if half_angle_deg is not None:
            ang = float(half_angle_deg)
            if not math.isfinite(ang):
                ang = 15.0
    except Exception:
        ang = 15.0
    ang = max(1.0, min(45.0, ang))

    if ang <= 7.5:
        K0 = 0.12
    elif ang <= 15:
        K0 = 0.22
    elif ang <= 25:
        K0 = 0.32
    else:
        K0 = 0.45
    return K0 * (1.0/(beta*beta) - 1.0)

def reducer_pressure_loss(rho: float, v: float, d_in: float, d_out: float,
                          mode: str = "conical", half_angle_deg: float | None = 15.0,
                          K_const: float | None = None) -> tuple[float, float]:
    """
    Reduzierung/Erweiterung: Rückgabe (Δp, ζ).
      - mode="K":       ζ vorgegeben (K_const)
      - mode="sudden":  plötzliche Verengung/Erweiterung via β
      - mode="conical": konische Verjüngung über half_angle_deg (robust, Default 15°)
    """
    q = dynamic_pressure(rho, v)
    if K_const is not None and mode == "K":
        return K_const * q, K_const

    d1, d2 = (min(d_in, d_out), max(d_in, d_out))
    beta = d1 / d2 if d2 > 0 else 1.0
    if mode == "sudden":
        zeta = sudden_expansion_zeta(beta) if d_out > d_in else sudden_contraction_zeta(beta)
    else:
        zeta = conical_reducer_zeta(beta, half_angle_deg)
    return zeta * q, zeta

def tee_pressure_loss(rho: float, v: float, mode: str = "through",
                      K_through: float = 0.6, K_branch: float = 1.8) -> tuple[float, float]:
    """T‑Stück: Rückgabe (Δp, ζ) für 'through' oder 'branch'."""
    zeta = K_branch if mode == "branch" else K_through
    dp = zeta * dynamic_pressure(rho, v)
    return dp, zeta
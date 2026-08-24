"""
zoned.py — Dual-zone cold plate search.

A package with a dense compute region and low-power memory at the edges
needs different channel geometry in each region. The two regions sit in
parallel hydraulically: they share an inlet and an outlet, so the flow
divides itself such that the pressure drop across each is equal.

That creates a design trap. Denser channels over the compute region
raise its hydraulic resistance, so coolant preferentially escapes to the
edges — away from where it is needed most. The search therefore enforces
a minimum share of flow through the centre.

Five design variables:
    w_c, t_c   centre channel width and fin thickness
    w_e, t_e   edge channel width and fin thickness
    H          channel depth, COMMON to both (single machining depth)
    delta      base plate thickness
"""

import math
from collections import Counter
from dataclasses import dataclass
from typing import List, Optional, Tuple

from . import core
from .diagnose import SearchReport


# ----------------------------------------------------------------------
# Limits and search grid
#
# Centre channels are deliberately fine (200-300 um) to maximise wetted
# area under the high-flux region. Edge channels are wider (500-700 um)
# so their hydraulic resistance stays high enough to force flow inward.
# ----------------------------------------------------------------------

LIMITS = {
    "w_min": 0.15,          # mm, clogging floor
    "t_min": 0.15,          # mm, structural floor
    "AR_max": 20.0,         # H/w, structural — fins bend when skived
    "AR_table_max": 8.0,    # Shah & London tabulated limit
    "eta_fin_min": 0.60,    # industrial fins run 60-70%
    "n_min": 4,
    "flow_share_min": 0.60,  # centre must receive at least this fraction
}

# Edge channel widths span narrow to wide deliberately. Wide edge
# channels are hydraulically permissive, so coolant escapes there and
# starves the centre — the opposite of what the thermal problem needs.
# Letting the search explore narrow edges allows it to DISCOVER that the
# edge must be made restrictive to force flow inward, which is what real
# cold plate designers do with either fine edge channels or manifold
# throttling.
GRID = {
    "w_c":   [0.20, 0.25, 0.30],
    "t_c":   [0.15, 0.20, 0.25, 0.30],
    "w_e":   [0.15, 0.20, 0.25, 0.30, 0.40, 0.50, 0.60, 0.70],
    "t_e":   [0.20, 0.30, 0.40, 0.50],
    "H":     [2.0, 3.0, 4.0, 5.0],
    "delta": [1.0, 1.5, 2.0, 2.5],
    # Deliberately coarse: every flow value triggers a bisection to find
    # the centre/edge split, so the cost multiplies quickly.
    "flow":  [1.0, 1.5, 2.0, 3.0],
}


@dataclass
class ZoneResult:
    """Hydraulic and thermal result for one channel region."""
    name: str
    w: float
    t: float
    H: float
    n: int
    width: float        # mm across
    length: float       # mm along flow
    flow: float         # L/min through this region
    D_H: float
    u: float
    Re: float
    x_star: float
    developing: bool
    regime: str
    Nu: float
    Nu_approx: bool
    h: float
    eta_fin: float
    A_eff: float
    R_conv: float
    R_cal: float
    R_sa: float
    f: float
    dP: float
    AR: float


@dataclass
class ZonedCandidate:
    """A complete dual-region cold plate design."""
    w_c: float
    t_c: float
    w_e: float
    t_e: float
    H: float
    delta: float
    total_flow: float
    center: ZoneResult
    edge: ZoneResult
    flow_fraction_center: float
    R_base: float
    Tj_center: float
    Tj_hbm: float
    margin_center: float
    margin_hbm: float
    dP: float
    P_hyd: float
    P_pump: float

    @property
    def d(self) -> float:
        return self.delta

    @property
    def Tj_hbm_with_crosstalk(self) -> float:
        """
        Memory temperature including an estimated allowance for lateral
        conduction from the adjacent high-power region.

        ESTIMATE — analytical methods cannot resolve 3D lateral
        conduction. See DATA_GAPS.md.
        """
        from .package import CROSSTALK_ESTIMATE
        return self.Tj_hbm + CROSSTALK_ESTIMATE

    @property
    def margin_hbm_with_crosstalk(self) -> float:
        return self.margin_hbm - self._crosstalk()

    def _crosstalk(self) -> float:
        from .package import CROSSTALK_ESTIMATE
        return CROSSTALK_ESTIMATE

    def summary(self) -> str:
        return (f"centre {self.w_c}/{self.t_c} mm x{self.center.n}, "
                f"edge {self.w_e}/{self.t_e} mm x{self.edge.n}, "
                f"H={self.H} delta={self.delta}")


# ----------------------------------------------------------------------
# Single-region hydraulics and heat transfer
# ----------------------------------------------------------------------

def solve_zone(name, w, t, H, width_mm, length_mm, flow_lpm,
               fluid, k_solid) -> Optional[ZoneResult]:
    """Full chain for one channel region at a given flow."""
    pitch = w + t
    n = int(width_mm / pitch)
    if n < LIMITS["n_min"]:
        return None

    AR = H / w
    if AR > LIMITS["AR_max"]:
        return None

    D_H = core.hydraulic_diameter(w, H).value
    u = core.channel_velocity(flow_lpm, n, w, H).value
    Re = core.reynolds(fluid, u, D_H).value

    x_star = (length_mm / 1000.0 / D_H) / (Re * fluid.Pr) if Re > 0 else 1.0

    if Re < 2300:
        Nu_fd = core.nusselt_laminar_rect(AR, "q", one_side_heated=True).value
        approx = AR > LIMITS["AR_table_max"]
        if 0 < x_star < 0.05:
            gz = 1.0 / x_star
            Nu = Nu_fd + (0.0668 * gz) / (1.0 + 0.04 * gz ** (2.0 / 3.0))
            developing = True
        else:
            Nu, developing = Nu_fd, False
        regime = "laminar"
    elif Re < 4000:
        return None                       # transition, unreliable
    else:
        Nu = core.nusselt_turbulent(Re, fluid.Pr, heating=True).value
        developing, approx, regime = False, False, "turbulent"

    h = core.conv_coefficient(Nu, fluid.k, D_H).value
    eta = core.fin_efficiency(h, k_solid, t, H).value
    if eta < LIMITS["eta_fin_min"]:
        return None

    A_eff = core.effective_area(n, H, length_mm, eta).value
    R_conv = core.convective_resistance(h, A_eff).value

    m_dot = flow_lpm / 60000.0 * fluid.rho
    R_cal = core.caloric_resistance(m_dot, fluid.cp).value
    R_sa = R_conv + R_cal

    f = core.friction_factor(Re).value
    dP = core.pressure_drop(f, length_mm, D_H, fluid.rho, u).value

    return ZoneResult(
        name=name, w=w, t=t, H=H, n=n, width=width_mm, length=length_mm,
        flow=flow_lpm, D_H=D_H, u=u, Re=Re, x_star=x_star,
        developing=developing, regime=regime, Nu=Nu, Nu_approx=approx,
        h=h, eta_fin=eta, A_eff=A_eff, R_conv=R_conv, R_cal=R_cal,
        R_sa=R_sa, f=f, dP=dP, AR=AR)


# ----------------------------------------------------------------------
# Flow split
# ----------------------------------------------------------------------

def split_flow(w_c, t_c, w_e, t_e, H, centre_w, centre_l,
               edge_w, edge_l, flow_total, fluid, k_solid,
               tol=1e-4, iters=60) -> Optional[Tuple[float, float]]:
    """
    Find the flow division that equalises pressure drop across the two
    parallel regions. Bisection on the centre fraction.

    Returns (flow_centre, flow_edge_total) in L/min, or None if no valid
    split exists. Edge flow is the sum of BOTH edge columns.
    """
    def dP_diff(frac):
        f_c = flow_total * frac
        f_e = flow_total * (1.0 - frac)
        # edge flow splits between two identical columns
        c = solve_zone("c", w_c, t_c, H, centre_w, centre_l, f_c,
                       fluid, k_solid)
        e = solve_zone("e", w_e, t_e, H, edge_w, edge_l, f_e / 2.0,
                       fluid, k_solid)
        if c is None or e is None:
            return None
        return c.dP - e.dP

    lo, hi = 0.05, 0.95
    d_lo, d_hi = dP_diff(lo), dP_diff(hi)
    if d_lo is None or d_hi is None:
        return None
    if d_lo * d_hi > 0:
        return None                       # no sign change, no solution

    for _ in range(iters):
        mid = 0.5 * (lo + hi)
        d_mid = dP_diff(mid)
        if d_mid is None:
            return None
        if abs(d_mid) < tol:
            break
        if d_lo * d_mid <= 0:
            hi, d_hi = mid, d_mid
        else:
            lo, d_lo = mid, d_mid

    frac = 0.5 * (lo + hi)
    return flow_total * frac, flow_total * (1.0 - frac)


# ----------------------------------------------------------------------
# Full evaluation
# ----------------------------------------------------------------------

def evaluate(w_c, t_c, w_e, t_e, H, delta, flow_total,
             pkg, fluid, k_solid, T_in, Rcs,
             rejections: Counter) -> Optional[ZonedCandidate]:
    """Evaluate one complete dual-zone design."""
    comp = pkg.compute_zone
    mem = pkg.memory_zone

    if H / w_c > LIMITS["AR_max"]:
        rejections["aspect_ratio"] += 1
        return None

    split = split_flow(w_c, t_c, w_e, t_e, H,
                       pkg.center_w, pkg.center_l,
                       pkg.edge_w, pkg.edge_l,
                       flow_total, fluid, k_solid)
    if split is None:
        rejections["no_flow_solution"] += 1
        return None

    f_c, f_e = split
    share = f_c / flow_total
    if share < LIMITS["flow_share_min"]:
        rejections["centre_starved"] += 1
        return None

    centre = solve_zone("Centre", w_c, t_c, H, pkg.center_w,
                        pkg.center_l, f_c, fluid, k_solid)
    edge = solve_zone("Edge", w_e, t_e, H, pkg.edge_w,
                      pkg.edge_l, f_e / 2.0, fluid, k_solid)
    if centre is None or edge is None:
        rejections["geometry"] += 1
        return None

    # Base spreading resistance over the whole plate
    A_base = (pkg.pkg_width / 1000.0) * (pkg.pkg_length / 1000.0)
    R_base = (delta / 1000.0) / (k_solid * A_base)

    Tj_c = T_in + comp.power * (comp.Rjc + Rcs + R_base + centre.R_sa)

    Tj_m = float("nan")
    margin_m = float("nan")
    if mem is not None:
        Tj_m = T_in + mem.power_each * (mem.Rjc + Rcs + R_base + edge.R_sa)
        margin_m = mem.Tj_max - Tj_m

    margin_c = comp.Tj_max - Tj_c

    dP = max(centre.dP, edge.dP)
    V_dot = flow_total / 60000.0
    P_hyd = dP * V_dot
    P_pump = P_hyd / 0.6

    return ZonedCandidate(
        w_c=w_c, t_c=t_c, w_e=w_e, t_e=t_e, H=H, delta=delta,
        total_flow=flow_total, center=centre, edge=edge,
        flow_fraction_center=share, R_base=R_base,
        Tj_center=Tj_c, Tj_hbm=Tj_m,
        margin_center=margin_c, margin_hbm=margin_m,
        dP=dP, P_hyd=P_hyd, P_pump=P_pump)


# ----------------------------------------------------------------------
# Search
# ----------------------------------------------------------------------

def search(pkg, fluid, k_solid, T_in, Rcs, flow_total=None,
           dP_max_kPa=30.0, min_margin=8.0
           ) -> Tuple[List[ZonedCandidate], SearchReport]:
    """
    Sweep the dual-region design space.

    flow_total: a fixed flow in L/min when the pump or facility loop is
    already specified, or None to let the search treat it as a design
    variable alongside the geometry.
    """
    survivors: List[ZonedCandidate] = []
    rejections: Counter = Counter()
    total = 0
    dP_max = dP_max_kPa * 1000.0

    flow_values = [flow_total] if flow_total else GRID["flow"]

    best_fail, best_gap = None, float("inf")

    for H in GRID["H"]:
        for delta in GRID["delta"]:
            for w_c in GRID["w_c"]:
                if H / w_c > LIMITS["AR_max"]:
                    continue
                for t_c in GRID["t_c"]:
                    for w_e in GRID["w_e"]:
                        for t_e in GRID["t_e"]:
                            for flow in flow_values:
                                total += 1
                                c = evaluate(w_c, t_c, w_e, t_e, H, delta,
                                             flow, pkg, fluid, k_solid,
                                             T_in, Rcs, rejections)
                                if c is None:
                                    continue
                                if c.dP > dP_max:
                                    rejections["pressure"] += 1
                                    continue
                                if c.margin_center < min_margin:
                                    rejections["margin_center"] += 1
                                    gap = min_margin - c.margin_center
                                    if gap < best_gap:
                                        best_gap, best_fail = gap, c
                                    continue
                                survivors.append(c)

    dominant = rejections.most_common(1)[0][0] if rejections else "none"
    report = SearchReport(
        total_tried=total, passed=len(survivors), rejections=rejections,
        dominant=dominant, near_miss=best_fail,
        near_miss_gap=best_gap if best_gap < float("inf") else 0.0,
        advice=[])
    return survivors, report


def rank(cands: List[ZonedCandidate]) -> dict:
    """Three representative designs from the trade-off frontier."""
    if not cands:
        return {}
    out = {}

    low = min(cands, key=lambda c: c.P_pump)
    out["low_pressure"] = (low,
        "Lowest pumping power. Smallest pump and least energy. Choose "
        "when the facility pressure budget binds.")

    high = max(cands, key=lambda c: c.margin_center)
    out["high_margin"] = (high,
        "Largest margin on the compute region, which is the binding "
        "constraint. Most tolerant of the uncertainty in Rjc, contact "
        "resistance, and the unmodelled minor losses.")

    pumps = [c.P_pump for c in cands]
    margins = [c.margin_center for c in cands]
    p_lo, p_hi = min(pumps), max(pumps)
    m_lo, m_hi = min(margins), max(margins)

    def score(c):
        p = (c.P_pump - p_lo) / (p_hi - p_lo) if p_hi > p_lo else 0.0
        m = (m_hi - c.margin_center) / (m_hi - m_lo) if m_hi > m_lo else 0.0
        return math.hypot(p, m)

    out["balanced"] = (min(cands, key=score),
        "Balanced between pumping cost and thermal margin. A sensible "
        "default when neither clearly dominates.")
    return out

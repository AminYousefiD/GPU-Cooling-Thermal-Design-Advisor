"""
optimize.py — Parametric geometry search.

The forward problem is easy: given a geometry, compute R_sa. The design
problem is the inverse: given a required resistance, find geometry that
achieves it. The relations are coupled — h depends on velocity, velocity
on channel count, channel count on width, and base thickness changes
both its own resistance and the available fin footprint — so there is no
closed-form inversion.

This sweeps the manufacturable space, records WHY each candidate was
rejected, and ranks survivors on the real trade-off between pumping cost
and thermal margin.

Five design variables: channel width, channel height, fin thickness,
base thickness, flow rate.
"""

import math
from collections import Counter
from dataclasses import dataclass
from typing import List, Optional, Tuple

from . import core
from .diagnose import SearchReport


# ----------------------------------------------------------------------
# Manufacturing and validity limits
# ----------------------------------------------------------------------

# ESTIMATE — several of these are unverified. See DATA_GAPS.md sections
# 1.2 (channel width floor) and 1.3 (aspect ratio ceiling). The fin
# efficiency floor came from industry practice (60-70% typical) and is
# the best-sourced value here.
LIMITS = {
    "w_min": 0.15,        # mm — clogging floor, ESTIMATE (gaps 1.2)
    "w_max": 2.00,
    "h_min": 1.50,
    "h_max": 8.00,
    "t_min": 0.15,        # mm — structural floor
    "t_max": 0.60,
    "delta_min": 1.00,
    "delta_max": 3.00,
    "AR_max": 20.0,       # structural limit, ESTIMATE (gaps 1.3)
    "AR_table_max": 8.0,  # Shah & London limit — above is INTERPOLATED
    "eta_fin_min": 0.60,  # industrial fins run 60-70% (best-sourced)
    "n_min": 4,
}

GRID = {
    "w":     [0.15, 0.20, 0.25, 0.30, 0.40, 0.50, 0.70, 1.00, 1.50],
    "h":     [1.5, 2.0, 3.0, 4.0, 5.0, 6.0, 8.0],
    "t":     [0.15, 0.20, 0.30, 0.40, 0.50],
    "delta": [1.0, 1.5, 2.0, 2.5, 3.0],
    "flow":  [0.5, 0.75, 1.0, 1.5, 2.0, 3.0, 4.0, 5.0],
}


@dataclass
class Candidate:
    """A geometry and everything computed from it."""
    w: float
    h: float
    t: float
    delta: float
    flow: float
    n: int
    L_fin: float      # along the flow direction (45 deg spreading)
    W_fin: float      # across the plate — where the channels sit
    A_spread: float
    AR: float
    D_H: float
    u: float
    Re: float
    x_star: float
    developing: bool
    regime: str
    Nu: float
    Nu_approx: bool
    h_conv: float
    eta_fin: float
    A_eff: float
    R_base: float
    R_conv: float
    R_cal: float
    R_sa: float
    f: float
    dP: float
    P_hyd: float
    P_pump: float
    Tj: float
    margin: float

    def summary(self) -> str:
        return (f"{self.w}x{self.h} mm, {self.n} ch on a "
                f"{self.W_fin:.1f}x{self.L_fin:.1f} mm array, "
                f"d={self.delta} mm, {self.flow} L/min")

    @property
    def width_used(self) -> float:
        """Width actually occupied by the channel array, mm."""
        return self.n * (self.w + self.t)


# ----------------------------------------------------------------------
# Nusselt with thermal entry length
# ----------------------------------------------------------------------

def nusselt_laminar(AR: float, x_star: float) -> Tuple[float, bool, bool]:
    """
    Laminar Nusselt number accounting for thermal entry length.
    Returns (Nu, is_developing, is_approximate).
    """
    step = core.nusselt_laminar_rect(AR, "q", one_side_heated=True)
    Nu_fd = step.value
    approx = AR > LIMITS["AR_table_max"]

    if x_star >= 0.05 or x_star <= 0:
        return Nu_fd, False, approx

    gz = 1.0 / x_star
    Nu_entry = Nu_fd + (0.0668 * gz) / (1.0 + 0.04 * gz ** (2.0 / 3.0))
    return Nu_entry, True, approx


# ----------------------------------------------------------------------
# Evaluate one geometry
# ----------------------------------------------------------------------

def evaluate(w, h, t, delta, flow_lpm, A_die_mm2, footprint_mm2,
             fluid, k_solid, Q, T_in, Tj_max, Rjc, Rcs,
             rejections: Counter) -> Optional[Candidate]:
    """
    Full calculation chain for one geometry.
    Returns None if a constraint is violated, recording the reason.
    """
    # Fin array dimensions.
    #
    # L_fin  runs ALONG the flow, set by 45 degree spreading from the die.
    # W_fin  runs ACROSS the plate, and is what limits how many channels
    #        physically fit. Both are clipped by the available footprint.
    #
    # The channel count MUST follow from W_fin, otherwise the reported
    # geometry is self-inconsistent (n channels at pitch p require
    # n*p of width).
    plate_side = math.sqrt(footprint_mm2)

    L_fin = math.sqrt(A_die_mm2) + 2 * delta
    if L_fin > plate_side:
        L_fin = plate_side

    W_fin = plate_side

    pitch = w + t
    n = int(W_fin / pitch)
    if n < LIMITS["n_min"]:
        rejections["geometry"] += 1
        return None

    # Consistency guard: the channels must fit in the width they were
    # derived from. This makes the geometry self-checking.
    assert n * pitch <= W_fin + 1e-9, (
        f"inconsistent geometry: {n} channels at {pitch} mm pitch "
        f"need {n*pitch:.1f} mm but W_fin is {W_fin:.1f} mm")

    A_spread = (L_fin / 1000.0) * (W_fin / 1000.0)

    AR = h / w
    if AR > LIMITS["AR_max"]:
        rejections["aspect_ratio"] += 1
        return None

    D_H = core.hydraulic_diameter(w, h).value
    u = core.channel_velocity(flow_lpm, n, w, h).value
    Re = core.reynolds(fluid, u, D_H).value

    x_star = (L_fin / 1000.0 / D_H) / (Re * fluid.Pr) if Re > 0 else 1.0

    if Re < 2300:
        Nu, developing, Nu_approx = nusselt_laminar(AR, x_star)
        regime = "laminar"
    elif Re < 4000:
        rejections["transition"] += 1
        return None
    else:
        Nu = core.nusselt_turbulent(Re, fluid.Pr, heating=True).value
        developing, Nu_approx, regime = False, False, "turbulent"

    h_conv = core.conv_coefficient(Nu, fluid.k, D_H).value

    eta = core.fin_efficiency(h_conv, k_solid, t, h).value
    if eta < LIMITS["eta_fin_min"]:
        rejections["fin_efficiency"] += 1
        return None

    A_eff = core.effective_area(n, h, L_fin, eta).value
    R_conv = core.convective_resistance(h_conv, A_eff).value

    m_dot = flow_lpm / 60000.0 * fluid.rho
    R_cal = core.caloric_resistance(m_dot, fluid.cp).value
    R_sa = R_conv + R_cal

    R_base = (delta / 1000.0) / (k_solid * A_spread)

    f = core.friction_factor(Re).value
    dP = core.pressure_drop(f, L_fin, D_H, fluid.rho, u).value
    V_dot = flow_lpm / 60000.0
    P_hyd = dP * V_dot
    P_pump = P_hyd / 0.6

    Tj = T_in + Q * (Rjc + Rcs + R_base + R_sa)
    margin = Tj_max - Tj

    return Candidate(
        w=w, h=h, t=t, delta=delta, flow=flow_lpm,
        n=n, L_fin=L_fin, W_fin=W_fin, A_spread=A_spread,
        AR=AR, D_H=D_H,
        u=u, Re=Re, x_star=x_star, developing=developing, regime=regime,
        Nu=Nu, Nu_approx=Nu_approx, h_conv=h_conv, eta_fin=eta,
        A_eff=A_eff, R_base=R_base, R_conv=R_conv, R_cal=R_cal, R_sa=R_sa,
        f=f, dP=dP, P_hyd=P_hyd, P_pump=P_pump, Tj=Tj, margin=margin,
    )


# ----------------------------------------------------------------------
# Search
# ----------------------------------------------------------------------

def search(A_die_mm2, footprint_mm2, fluid, k_solid, Q, T_in, Tj_max,
           Rjc, Rcs, R_available, dP_max_kPa=50.0, min_margin=5.0,
           fixed_flow=None) -> Tuple[List[Candidate], SearchReport]:
    """
    Sweep the five-variable design space.

    R_sa,target is not fixed — it depends on base thickness, which is
    itself a design variable:
        R_sa,target(delta) = R_available - R_base(delta)
    """
    survivors: List[Candidate] = []
    rejections: Counter = Counter()
    total = 0
    dP_max = dP_max_kPa * 1000.0

    # If the pump is already specified, flow is a constraint rather than
    # a design variable — four variables remain instead of five.
    flow_values = [fixed_flow] if fixed_flow else GRID["flow"]

    best_fail = None
    best_gap = float("inf")

    for w in GRID["w"]:
        for h in GRID["h"]:
            for t in GRID["t"]:
                for delta in GRID["delta"]:
                    for flow in flow_values:
                        total += 1
                        c = evaluate(w, h, t, delta, flow, A_die_mm2,
                                     footprint_mm2, fluid, k_solid, Q,
                                     T_in, Tj_max, Rjc, Rcs, rejections)
                        if c is None:
                            continue

                        R_sa_target = R_available - c.R_base

                        if c.R_sa > R_sa_target:
                            rejections["thermal"] += 1
                            if R_sa_target > 0:
                                gap = (c.R_sa - R_sa_target) / R_sa_target
                                if gap < best_gap:
                                    best_gap, best_fail = gap, c
                            continue
                        if c.dP > dP_max:
                            rejections["pressure"] += 1
                            continue
                        if c.margin < min_margin:
                            rejections["margin"] += 1
                            continue

                        survivors.append(c)

    dominant = rejections.most_common(1)[0][0] if rejections else "none"

    report = SearchReport(
        total_tried=total,
        passed=len(survivors),
        rejections=rejections,
        dominant=dominant,
        near_miss=best_fail,
        near_miss_gap=best_gap if best_gap < float("inf") else 0.0,
        advice=[],
    )
    return survivors, report


# ----------------------------------------------------------------------
# Ranking
# ----------------------------------------------------------------------

def rank(candidates: List[Candidate]) -> dict:
    """Three representative designs from the trade-off frontier."""
    if not candidates:
        return {}

    out = {}

    low = min(candidates, key=lambda c: c.P_pump)
    out["low_pressure"] = (low,
        "Lowest pumping power. Smallest pump, least energy, quietest "
        "operation. Choose when pump cost or facility pressure budget "
        "is the binding constraint.")

    high = max(candidates, key=lambda c: c.margin)
    out["high_margin"] = (high,
        "Largest thermal margin. Most tolerant of worst-case ambient, TIM "
        "degradation over life, and manufacturing variation. Choose when "
        "reliability matters more than pump size.")

    pumps = [c.P_pump for c in candidates]
    margins = [c.margin for c in candidates]
    p_lo, p_hi = min(pumps), max(pumps)
    m_lo, m_hi = min(margins), max(margins)

    def score(c):
        p = (c.P_pump - p_lo) / (p_hi - p_lo) if p_hi > p_lo else 0.0
        m = (m_hi - c.margin) / (m_hi - m_lo) if m_hi > m_lo else 0.0
        return math.hypot(p, m)

    bal = min(candidates, key=score)
    out["balanced"] = (bal,
        "Balanced trade-off between pumping cost and thermal margin. A "
        "sensible default when neither constraint clearly dominates.")

    return out


# ----------------------------------------------------------------------
# Sensitivity
# ----------------------------------------------------------------------

def sensitivity(base: Candidate, A_die_mm2, footprint_mm2, fluid,
                k_solid, Q, T_in, Tj_max, Rjc, Rcs) -> List[tuple]:
    """One variable at a time, around the selected design."""
    rows = []
    dummy = Counter()

    def run(w, h, t, delta, flow, label):
        c = evaluate(w, h, t, delta, flow, A_die_mm2, footprint_mm2,
                     fluid, k_solid, Q, T_in, Tj_max, Rjc, Rcs, dummy)
        if c:
            rows.append((label, f"{c.Tj:.1f}", f"{c.dP/1000:.1f}",
                         f"{c.eta_fin:.2f}", f"{c.Re:.0f}",
                         f"{c.P_pump:.3f}"))
        else:
            rows.append((label, "-", "-", "-", "-", "invalid"))

    b = base
    run(b.w, b.h, b.t, b.delta, b.flow, "baseline")
    run(round(b.w * 0.7, 2), b.h, b.t, b.delta, b.flow, "channel 30% narrower")
    run(round(b.w * 1.4, 2), b.h, b.t, b.delta, b.flow, "channel 40% wider")
    run(b.w, round(b.h * 1.4, 1), b.t, b.delta, b.flow, "fin 40% taller")
    run(b.w, b.h, b.t, max(1.0, b.delta - 0.5), b.flow, "base 0.5 mm thinner")
    run(b.w, b.h, b.t, b.delta + 0.5, b.flow, "base 0.5 mm thicker")
    run(b.w, b.h, b.t, b.delta, round(b.flow * 1.5, 2), "flow +50%")
    run(b.w, b.h, b.t, b.delta, round(b.flow * 0.7, 2), "flow -30%")
    return rows

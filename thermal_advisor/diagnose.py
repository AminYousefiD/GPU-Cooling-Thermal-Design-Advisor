"""
diagnose.py — Why a design failed, and what to do about it.

A tool that only reports "infeasible" is a calculator. A tool that
identifies which constraint is binding, quantifies each available lever,
and says which conversation to have is an advisor.

Two functions:

  lever_analysis()  — always shown. Quantifies how much thermal budget
                      each possible intervention would buy.

  diagnose_search() — shown when the geometry search finds nothing.
                      Reports why candidates were rejected, identifies
                      the dominant constraint, and shows the near-miss.
"""

from collections import Counter
from dataclasses import dataclass
from typing import List, Optional

from . import guidance


# ======================================================================
# Lever analysis — always shown
# ======================================================================

@dataclass
class Lever:
    name: str
    change: str
    R_new: float          # new R_available
    delta: float          # improvement over baseline
    cost: str             # honest assessment of what it costs
    owner: str            # who you have to talk to


def lever_analysis(Q, Tj_max, T_in, Rjc) -> List[Lever]:
    """
    Quantify every route to more thermal budget.

    R_available = (Tj_max - T_in)/Q - Rjc

    Only four variables exist in that equation. This evaluates each.
    """
    def R_avail(tj, tin, rjc):
        return (tj - tin) / Q - rjc

    base = R_avail(Tj_max, T_in, Rjc)
    levers = []

    # --- Lower the coolant inlet temperature
    for drop, label in ((15, "−15 °C"), (25, "−25 °C")):
        new_T = T_in - drop
        r = R_avail(Tj_max, new_T, Rjc)
        levers.append(Lever(
            name="Lower coolant inlet",
            change=f"{T_in:.0f} → {new_T:.0f} °C  ({label})",
            R_new=r,
            delta=r - base,
            cost="Mechanical chiller required, which destroys PUE. Below "
                 "room dew point you also get condensation on cold plate "
                 "and tubing exteriors — the opposite direction to where "
                 "data centres are going.",
            owner="Facility",
        ))

    # --- Raise the junction limit
    for rise in (10,):
        new_Tj = Tj_max + rise
        r = R_avail(new_Tj, T_in, Rjc)
        levers.append(Lever(
            name="Raise junction limit",
            change=f"{Tj_max:.0f} → {new_Tj:.0f} °C",
            R_new=r,
            delta=r - base,
            cost="Weakest lever, and not yours to pull. The chip vendor "
                 "sets it from reliability and lifetime data.",
            owner="Silicon vendor",
        ))

    # --- Reduce Rjc
    for frac, label in ((0.5, "halved"), (0.7, "−30%")):
        new_R = Rjc * frac
        r = R_avail(Tj_max, T_in, new_R)
        levers.append(Lever(
            name="Reduce Rjc",
            change=f"{Rjc:.4f} → {new_R:.4f} °C/W  ({label})",
            R_new=r,
            delta=r - base,
            cost="Requires package co-design: direct-die cooling removing "
                 "the IHS and TIM1, a solder or liquid-metal TIM1, a "
                 "thinner die, or reduced in-package spreading resistance.",
            owner="Silicon / package team",
        ))

    # --- Spread the power
    levers.append(Lever(
        name="Reduce power density",
        change="Same power, larger area (chiplet, larger die, multi-package)",
        R_new=base,          # budget unchanged; the problem moves
        delta=0.0,
        cost="Does not change the thermal budget — it changes the heat flux "
             "and the spreading problem, which is what actually makes high "
             "flux hard. Moves the question from thermal to architecture.",
        owner="Architecture",
    ))

    return levers


def rank_levers(levers: List[Lever]) -> Optional[Lever]:
    """The lever giving the most budget, excluding the no-op."""
    real = [l for l in levers if l.delta > 0]
    return max(real, key=lambda l: l.delta) if real else None


# ======================================================================
# Search failure diagnosis
# ======================================================================

@dataclass
class SearchReport:
    total_tried: int
    passed: int
    rejections: Counter
    dominant: str
    near_miss: Optional[object]     # best failing candidate
    near_miss_gap: float            # how far off, as a fraction
    advice: List[str]


REJECTION_LABELS = {
    "geometry": "Outside manufacturable range",
    "aspect_ratio": "Aspect ratio too high (structural / efficiency)",
    "transition": "Reynolds in the transition region — unreliable",
    "fin_efficiency": "Fin efficiency below limit",
    "thermal": "R_sa above target (thermal target not met)",
    "pressure": "Pressure drop above budget",
    "margin": "Thermal margin below requirement",
}


def diagnose_search(report: SearchReport, R_sa_target: float,
                    footprint_mm2: float, tim_key: str,
                    dP_max_kPa: float) -> List[str]:
    """
    Turn rejection statistics into concrete, ranked advice.
    """
    advice = []
    dom = report.dominant

    if dom == "thermal":
        advice.append(guidance.FAILURE_CAUSES["rsa_unreachable"])
        if report.near_miss is not None:
            gap = report.near_miss_gap * 100
            advice.append(
                f"Closest attempt fell {gap:.0f}% short of the resistance "
                f"target. A footprint increase of roughly the same order "
                f"would likely close it, since heat transfer area scales "
                f"with plate width.")
        if tim_key in ("paste", "pad", "paste_premium"):
            advice.append(
                "You are using a polymer TIM. Moving to solder would free "
                "roughly 0.005–0.015 °C/W of budget, which is often enough "
                "on its own.")
        advice.append(
            "Lowering the coolant inlet temperature buys budget directly, "
            "but check the dew point before going below about 30 °C.")

    elif dom == "pressure":
        advice.append(guidance.FAILURE_CAUSES["pressure_limited"])
        advice.append(
            f"Raising the pressure allowance above {dP_max_kPa:.0f} kPa "
            f"would admit designs already meeting the thermal target. "
            f"Check this against your pump curve rather than assuming it.")
        advice.append(
            "Alternatively, a larger footprint achieves the same heat "
            "transfer at lower velocity, which reduces pressure drop as "
            "roughly velocity squared.")

    elif dom == "fin_efficiency":
        advice.append(guidance.FAILURE_CAUSES["fin_efficiency_limited"])
        advice.append(
            "Copper conducts about 1.9× better than aluminium, which "
            "directly raises fin efficiency for the same geometry.")

    elif dom == "margin":
        advice.append(guidance.FAILURE_CAUSES["margin_limited"])

    elif dom == "transition":
        advice.append(
            "Most candidates landed in the Reynolds transition region "
            "(2300–4000), where neither laminar nor turbulent correlations "
            "are reliable. Adjust the flow rate or channel size to move "
            "clearly into one regime.")

    else:
        advice.append(
            "The manufacturable geometry range does not contain a solution "
            "for this problem as specified.")

    return advice


def summarise_rejections(rejections: Counter, total: int) -> List[tuple]:
    """Format rejection statistics for display, most common first."""
    rows = []
    for key, count in rejections.most_common():
        label = REJECTION_LABELS.get(key, key)
        pct = 100.0 * count / total if total else 0
        rows.append((label, f"{count}", f"{pct:.0f}%"))
    return rows

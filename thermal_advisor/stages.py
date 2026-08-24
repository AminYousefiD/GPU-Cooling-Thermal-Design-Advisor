"""
stages.py — The design workflow.

Seven stages. Every input is explained before it is requested, every
calculation shows its derivation, and every failure is diagnosed rather
than merely reported.

The tool advises. The user decides and executes.
"""

import math
from dataclasses import dataclass, field
from typing import Optional, List

from . import core, data, guidance as g, optimize, diagnose
from . import package as pk, zoned
from . import package as pk
from . import display as d
from . import report


@dataclass
class Problem:
    """Everything known about the thermal problem."""
    # Stage 0
    Q: float = 0.0
    Tj_max: float = 0.0
    T_in: float = 0.0
    A_die_mm2: float = 0.0
    footprint_mm2: float = 0.0
    Rjc: float = 0.0
    tim_key: str = "solder"
    fluid_key: str = "water_40C"
    solid_key: str = "copper"

    # Derived
    budget: Optional[core.Step] = None
    R_max: Optional[core.Step] = None
    q_flux: Optional[core.Step] = None
    R_available: float = 0.0
    Rcs: Optional[core.Step] = None
    method: str = ""

    # Search constraints
    dP_max_kPa: float = 50.0
    min_margin: float = 5.0
    fixed_flow: Optional[float] = None

    # Package model (multi-zone)
    architecture: str = "monolithic"
    pkg: Optional[object] = None
    dual_candidates: list = field(default_factory=list)
    dual_rejections: Optional[object] = None
    selected_dual: Optional[object] = None

    # Package model
    pkg: Optional[object] = None
    zoned_mode: bool = False

    # Selected design
    selected: Optional[object] = None
    levers: List = field(default_factory=list)
    search_report: Optional[object] = None
    candidates_found: int = 0

    log: List[core.Step] = field(default_factory=list)

    def record(self, step: core.Step):
        self.log.append(step)
        d.show(step)
        return step.value


# ======================================================================
# STAGE 0 — Problem definition
# ======================================================================

def stage0(p: Problem) -> bool:
    d.stage(0, "Problem Definition")
    d.info("Every thermal design begins with constraints, not geometry. "
           "Each input is explained before it is requested.")

    p.Q = d.ask_float("Total power to dissipate", 750, "W", g.POWER)

    # ---- architecture
    arch = d.ask_choice(
        "Package architecture",
        {"monolithic": "Monolithic — single die",
         "chiplet": "Chiplet — multiple dies, possibly with on-package memory"},
        default="chiplet", guide=g.ARCHITECTURE)

    if arch == "chiplet":
        p.pkg = _ask_chiplet(p)
    else:
        p.pkg = _ask_monolithic(p)

    if p.pkg is None:
        return False

    # ---- zone summary
    print()
    print(f"  {d.C.BOLD}Thermal zones{d.C.END}")
    d.table(p.pkg.summary_rows(),
            ["Zone", "Size (mm)", "Area mm2", "Power", "W/cm2",
             "Tj max", "Rjc"])

    fits, across, rows = pk.layout_check(p.pkg)
    print()
    print(f"  {d.C.BOLD}Layout check{d.C.END}")
    d.table([r for r in rows if r[0]], ["Element", "Dimension"])
    print()
    if fits:
        d.good("Layout fits within the package envelope.")
    else:
        d.warn(f"Layout needs {across:.1f} mm across but the package is "
               f"{p.pkg.pkg_width:.1f} mm. Check the die areas, stack "
               f"assumption, and memory arrangement.")

    print()
    d.info(f"Critical heat flux is {p.pkg.critical_flux:.1f} W/cm2, from "
           f"the highest-flux zone. Cooling method screening uses this, "
           f"not the package average — the average exists nowhere on the "
           f"die and would hide the hot spot.")

    # ---- coolant
    p.fluid_key = d.ask_choice(
        "Select coolant",
        {k: v.name for k, v in data.FLUIDS.items()},
        default="eg25_40C",
        why="Properties are evaluated at the working temperature, not "
            "room temperature.")

    p.T_in = d.ask_float("Coolant inlet temperature", 40, "\u00b0C", g.T_IN)

    # carry the compute zone into the legacy fields the rest of the
    # workflow still uses
    comp = p.pkg.compute_zone
    p.Tj_max = comp.Tj_max
    p.Rjc = comp.Rjc
    p.A_die_mm2 = comp.plan_area
    p.footprint_mm2 = p.pkg.pkg_width * p.pkg.pkg_length

    return d.confirm("Inputs complete. Proceed to thermal budget?")


def _ask_chiplet(p: Problem):
    print()
    d.info("Describe the chiplet arrangement. Areas come from the vendor "
           "or from a package teardown analysis.")

    n_compute = d.ask_int("Number of compute dies", 8)
    a_compute = d.ask_float("Area per compute die", 115, "mm\u00b2")
    n_io = d.ask_int("Number of I/O dies", 4)
    a_io = d.ask_float("Area per I/O die", 370, "mm\u00b2")

    stacked_key = d.ask_choice(
        "Are the compute dies stacked on the I/O dies?",
        {"yes": "Stacked (3D hybrid bonding) — compute adds no footprint",
         "no": "Side by side on the interposer"},
        default="yes", guide=g.STACKED)
    stacked = (stacked_key == "yes")

    print()
    n_hbm = d.ask_int("Number of HBM stacks", 8)
    hbm_w = d.ask_float("HBM stack width (across the plate)", 10.0, "mm")
    hbm_l = d.ask_float("HBM stack length (along the flow)", 11.0, "mm")

    print()
    pkg_w = d.ask_float("Package width (across)", 72.0, "mm")
    pkg_l = d.ask_float("Package length (along flow)", 76.8, "mm")
    gap = d.ask_float("Gap from centre to memory", 2.25, "mm",
                      )

    print()
    mem_share = d.ask_float("Memory share of total power", 10.0, "%",
                            g.MEMORY_SHARE) / 100.0

    print()
    Tj_c = d.ask_float("Compute junction limit", 90, "\u00b0C", g.TJ_MAX)
    Rjc_c = d.ask_float("Compute Rjc", 0.012, "\u00b0C/W", g.RJC)

    print()
    d.info("Memory has its own limit and its own path to the surface, so "
           "it needs separate values. HBM throttles well below the "
           "absolute maximum, and the throttle point is the real design "
           "constraint.")
    Tj_m = d.ask_float("Memory junction limit", 85, "\u00b0C")
    Rjc_m = d.ask_float("Memory Rjc", 0.05, "\u00b0C/W")

    return pk.build_chiplet(
        total_power=p.Q, n_compute=n_compute, area_compute=a_compute,
        n_io=n_io, area_io=a_io, stacked=stacked,
        n_hbm=n_hbm, hbm_w=hbm_w, hbm_l=hbm_l,
        pkg_w=pkg_w, pkg_l=pkg_l, memory_share=mem_share,
        Tj_compute=Tj_c, Rjc_compute=Rjc_c,
        Tj_hbm=Tj_m, Rjc_hbm=Rjc_m, gap=gap)


def _ask_monolithic(p: Problem):
    print()
    die_w = d.ask_float("Die width", 25.0, "mm")
    die_l = d.ask_float("Die length", 25.0, "mm")

    print()
    pkg_w = d.ask_float("Package width (across)", 50.0, "mm")
    pkg_l = d.ask_float("Package length (along flow)", 50.0, "mm")

    Tj = d.ask_float("Junction limit", 90, "\u00b0C", g.TJ_MAX)
    Rjc = d.ask_float("Junction-to-case resistance", 0.015, "\u00b0C/W",
                      g.RJC)

    mem = d.ask_choice(
        "On-package memory?",
        {"none": "None — memory is on the PCB (GDDR)",
         "hbm": "HBM stacks on the package"},
        default="none")

    if mem == "none":
        return pk.build_monolithic(
            total_power=p.Q, die_w=die_w, die_l=die_l,
            pkg_w=pkg_w, pkg_l=pkg_l, Tj_max=Tj, Rjc=Rjc)

    print()
    n_hbm = d.ask_int("Number of HBM stacks", 4)
    hbm_w = d.ask_float("HBM stack width", 10.0, "mm")
    hbm_l = d.ask_float("HBM stack length", 11.0, "mm")
    share = d.ask_float("Memory share of total power", 10.0, "%",
                        g.MEMORY_SHARE) / 100.0
    Tj_m = d.ask_float("Memory junction limit", 85, "\u00b0C")
    Rjc_m = d.ask_float("Memory Rjc", 0.05, "\u00b0C/W")

    return pk.build_monolithic(
        total_power=p.Q, die_w=die_w, die_l=die_l,
        pkg_w=pkg_w, pkg_l=pkg_l, Tj_max=Tj, Rjc=Rjc,
        hbm_count=n_hbm, hbm_w=hbm_w, hbm_l=hbm_l,
        memory_share=share, hbm_Tj_max=Tj_m, hbm_Rjc=Rjc_m)


# ======================================================================
# STAGE 1 — Budget, feasibility, and lever analysis
# ======================================================================

def stage1(p: Problem) -> bool:
    d.stage(1, "Thermal Budget and Feasibility")
    d.teach(g.CONCEPTS["thermal_budget"], compact=True)

    crit = p.pkg.critical_zone(p.T_in)
    d.info(f"Budget is computed for the critical zone — "
           f"{crit.name} — because that is what limits the design. "
           f"Other zones are checked separately.")

    p.budget = core.thermal_budget(crit.Tj_max, p.T_in)
    p.log.append(p.budget)
    d.show(p.budget)

    if p.budget.value <= 0:
        print()
        d.fail(g.FAILURE_CAUSES["budget_negative"])
        return False

    p.R_max = core.max_resistance(p.budget.value, crit.power_each)
    p.log.append(p.R_max)
    d.show(p.R_max)
    d.info(f"Note the power used here is {crit.power_each:.1f} W — the "
           f"power of the critical zone, not the {p.Q:.0f} W package "
           f"total. Each zone has its own budget.")

    d.teach(g.CONCEPTS["heat_flux"], compact=True)
    p.q_flux = core.heat_flux(crit.power_each, crit.plan_area)
    p.log.append(p.q_flux)
    d.show(p.q_flux)

    # R_available = what remains after the package takes its share
    p.R_available = p.R_max.value - crit.Rjc

    print()
    print(f"  {d.C.BOLD}Budget after the package{d.C.END}")
    print(f"  {d.C.DIM}{'-' * 72}{d.C.END}")
    print(f"    {d.C.HEAD}{d.C.BOLD}R_available = R_max − Rjc{d.C.END}")
    print()
    print(f"    {d.C.DIM}Substituting:{d.C.END}  "
          f"= {p.R_max.value:.5f} − {crit.Rjc}")
    print(f"    {d.C.OK}{d.C.BOLD}> R_available = "
          f"{p.R_available:.5f} °C/W{d.C.END}")
    print()
    d.info("This is the budget that R_cs (the TIM), R_base (the plate), "
           "and R_sa (the fins) must all fit inside. Rjc is fixed by the "
           "package and has already been deducted.")

    if p.R_available <= 0:
        print()
        d.fail(g.FAILURE_CAUSES["rjc_consumes_budget"])
        _show_levers(p)
        return False

    # --- Lever analysis, always shown
    _show_levers(p)

    return d.confirm("Proceed to interface (TIM) selection?")


def _show_levers(p: Problem):
    """Quantify every route to more thermal budget."""
    print()
    d.stage("1b", "Lever Analysis — Routes to More Budget")
    d.info("Only four variables exist in R_available = (Tj_max − T_in)/Q − "
           "Rjc. This quantifies what each is worth, and who owns it. "
           "Shown always, because knowing which lever is strongest is "
           "useful even when the design closes comfortably.")

    crit = p.pkg.critical_zone(p.T_in) if p.pkg else None
    Qc = crit.power_each if crit else p.Q
    Tjc = crit.Tj_max if crit else p.Tj_max
    Rjcc = crit.Rjc if crit else p.Rjc
    p.levers = diagnose.lever_analysis(Qc, Tjc, p.T_in, Rjcc)

    rows = []
    for lv in p.levers:
        gain = f"+{lv.delta:.5f}" if lv.delta > 0 else "—"
        rows.append([lv.name, lv.change, f"{lv.R_new:.5f}", gain, lv.owner])
    print()
    d.table(rows, ["Lever", "Change", "R_avail", "Gain", "Owner"])

    best = diagnose.rank_levers(p.levers)
    if best:
        print()
        d.good(f"Strongest lever: {best.name} ({best.change}) — worth "
               f"{best.delta:.5f} °C/W")
        d.info(best.cost)


# ======================================================================
# STAGE 2 — TIM and case-to-sink resistance
# ======================================================================

def stage2(p: Problem) -> bool:
    d.stage(2, "Interface Resistance (R_cs)")

    p.tim_key = d.ask_choice(
        "Select TIM",
        {k: f"{v['name']}  (k = {v['k']} W/m·K)"
         for k, v in data.TIM_LIBRARY.items()},
        default="solder", guide=g.TIM_SELECT)

    tim = data.TIM_LIBRARY[p.tim_key]
    print()
    d.info(f"Selected: {tim['name']}")
    d.info(tim["note"])

    blt = d.ask_float("Bond line thickness", tim["typical_BLT_mm"],
                      "mm", g.BLT)

    r_die = core.contact_resistance(tim["R_contact"], p.A_die_mm2, "die")
    p.log.append(r_die); d.show(r_die)

    r_bulk = core.tim_bulk_resistance(blt, tim["k"], p.A_die_mm2)
    p.log.append(r_bulk); d.show(r_bulk)

    r_sink = core.contact_resistance(tim["R_contact"], p.A_die_mm2, "sink")
    p.log.append(r_sink); d.show(r_sink)

    p.Rcs = core.case_to_sink(r_die.value, r_bulk.value, r_sink.value)
    p.log.append(p.Rcs); d.show(p.Rcs)

    contact_share = (r_die.value + r_sink.value) / p.Rcs.value * 100
    if contact_share > 50:
        print()
        d.warn(f"Contact resistance is {contact_share:.0f}% of R_cs. With a "
               "high-conductivity TIM the interfaces dominate, not the bulk "
               "— surface flatness and mounting pressure matter more than "
               "the conductivity number on the datasheet.")

    remaining = p.R_available - p.Rcs.value
    print()
    print(f"  {d.C.BOLD}Budget remaining for the cold plate{d.C.END}")
    print(f"    {d.C.HEAD}R_available − R_cs = "
          f"{p.R_available:.5f} − {p.Rcs.value:.5f}{d.C.END}")
    print(f"    {d.C.OK}{d.C.BOLD}> {remaining:.5f} °C/W{d.C.END}")
    print()
    d.info("R_base (the plate) and R_sa (the fins) must both fit inside "
           "this. The base thickness is itself a design variable, so the "
           "split between them is part of the search.")

    if remaining <= 0:
        print()
        d.fail(g.FAILURE_CAUSES["tim_consumes_budget"])
        return False

    return d.confirm("Proceed to cooling method selection?")


# ======================================================================
# STAGE 3 — Cooling method selection
# ======================================================================

def stage3(p: Problem) -> bool:
    d.stage(3, "Cooling Method Selection")
    d.info("Three independent tests. Heat flux is the fast screen; the "
           "resistance target is the rigorous gate; volume and acoustics "
           "decide whether an air solution is practical.")

    remaining = p.R_available - p.Rcs.value

    # Test 1
    print()
    print(f"  {d.C.BOLD}Test 1 — Heat flux screen{d.C.END}")
    code, desc = data.screen_by_heat_flux(p.q_flux.value)
    print(f"    q″ = {p.q_flux.value:.1f} W/cm²")
    d.info(desc)

    # Test 2
    print()
    print(f"  {d.C.BOLD}Test 2 — Resistance target{d.C.END}")
    print(f"    Available for the cooling solution: "
          f"{remaining:.5f} °C/W")

    # Test 3
    print()
    print(f"  {d.C.BOLD}Test 3 — Air heat sink volume required{d.C.END}")
    d.info("Estimated from the volumetric resistance figure of merit, "
           "Volume ≈ R_v / R_sa. This closes the chicken-and-egg loop: it "
           "sizes an air solution before any geometry exists.")
    print()
    rows, air_feasible = [], False
    avail_vol = p.footprint_mm2 / 100.0 * 6.0     # 60 mm tall sink
    for key, spec in data.VOLUMETRIC_RESISTANCE.items():
        vol = data.required_heatsink_volume(remaining, key)
        ok = vol <= avail_vol
        if ok and key != "natural":
            air_feasible = True
        rows.append([spec["label"], f"{vol:.0f} cm³",
                     "fits" if ok else "too large"])
    d.table(rows, ["Air regime", "Volume needed", "vs footprint"])
    print()
    d.info(f"Available volume with a 60 mm tall sink on this footprint "
           f"≈ {avail_vol:.0f} cm³.")

    # Recommendation
    print()
    d.rule("=")
    if code == "LIQUID_REQUIRED" or remaining < 0.03:
        p.method = "cold_plate"
        d.fail("RECOMMENDATION: liquid cold plate")
        d.info("Air cannot deliver the required resistance in the available "
               "volume. The convection coefficient for air is roughly "
               "50–100× lower than for water, and no fin design closes that "
               "gap at this heat flux.")
    elif code == "LIQUID_INDICATED" or not air_feasible:
        p.method = "cold_plate"
        d.warn("RECOMMENDATION: liquid cold plate")
        d.info("Air is theoretically possible but requires size or "
               "acoustics outside normal product limits.")
    else:
        p.method = "air"
        d.good("RECOMMENDATION: air cooling")
        d.info("A conventional heat sink with adequate airflow should meet "
               "the target. Verify acoustics early — it is the constraint "
               "most often discovered too late.")
    d.rule("=")

    if p.method == "air":
        print()
        d.warn("This version sizes liquid cold plates only. Air heat sink "
               "sizing is not yet implemented — the analysis above is still "
               "valid, but the geometry search will assume a cold plate.")

    return d.confirm("Proceed to geometry design?")


# ======================================================================
# STAGE 4 — Geometry design (the inverse problem)
# ======================================================================

def stage4(p: Problem) -> bool:
    """Route to the dual-region search when the package has edge zones."""
    if p.pkg and p.pkg.zone_by_region("edge"):
        return stage4_dual(p)
    return stage4_single(p)


def stage4_dual(p: Problem) -> bool:
    """Dual-region cold plate: dense centre, restrictive edges."""
    d.stage(4, "Cold Plate Design — Dual Region")
    fluid = data.FLUIDS[p.fluid_key]

    d.info("The package has a high-power core and lower-power memory "
           "around it. A single uniform channel geometry would either "
           "under-cool the core or waste pressure on the memory, so the "
           "plate is sized as two regions with the flow split solved "
           "from the physics.")

    p.solid_key = d.ask_choice(
        "Cold plate material",
        {k: f"{v['name']}  (k = {v['k']} W/m·K)"
         for k, v in data.SOLIDS.items()},
        default="copper", guide=g.MATERIAL)
    k_solid = data.SOLIDS[p.solid_key]["k"]

    p.dP_max_kPa = d.ask_float("Maximum allowable pressure drop", 30.0,
                               "kPa", g.DP_MAX)
    p.min_margin = d.ask_float("Minimum thermal margin required", 8.0,
                               "°C", g.MIN_MARGIN)
    flow_mode = d.ask_choice(
        "Flow rate handling",
        {"fixed": "I have a fixed flow rate  (pump or CDU specified)",
         "search": "Let the search optimise it  (conceptual design)"},
        default="fixed", guide=g.FLOW_MODE)

    if flow_mode == "fixed":
        p.fixed_flow = d.ask_float("Coolant flow rate", 2.0, "L/min",
                                   g.FLOW_RATE)
    else:
        p.fixed_flow = None
        print()
        d.info(f"Flow will be searched across "
               f"{zoned.GRID['flow'][0]}-{zoned.GRID['flow'][-1]} L/min "
               f"alongside the geometry. The grid is deliberately coarse "
               f"because every flow value triggers a separate solve for "
               f"the centre/edge split.")

    # Mass flow and bulk temperature rise follow directly, and both are
    # needed later — mass flow for the caloric resistance and for the CFD
    # inlet, temperature rise as a check against deployment guidance.
    if p.fixed_flow:
        print()
        m_dot_step = core.mass_flow(p.fixed_flow, fluid.rho)
        p.log.append(m_dot_step)
        d.show(m_dot_step)

        dT_step = core.coolant_temp_rise(p.Q, m_dot_step.value, fluid.cp)
        p.log.append(dT_step)
        d.show(dT_step)
    else:
        dT_step = None

    if dT_step and dT_step.value > 10.0:
        d.warn(f"Coolant rises {dT_step.value:.1f} \u00b0C across the "
               f"plate. Guidance for high-power accelerators typically "
               f"targets under 10 \u00b0C, since a large rise means the "
               f"outlet end of the die runs materially hotter than the "
               f"inlet end. Consider raising the flow rate.")
    elif dT_step:
        d.good(f"Coolant rise of {dT_step.value:.1f} \u00b0C is within "
               f"the usual sub-10 \u00b0C target.")

    d.teach(g.FLOW_SPLIT)

    print()
    print(f"  {d.C.BOLD}Region widths{d.C.END}")
    d.table([
        ["Centre (over the core)", f"{p.pkg.center_width:.1f} mm"],
        ["Edge (each side)", f"{p.pkg.edge_width_each:.1f} mm"],
        ["Flow length", f"{p.pkg.footprint_l:.1f} mm"],
    ])

    print()
    d.info("Searching the dual-region design space...")
    cands, rej = pk.search_dual(
        p.pkg, fluid, k_solid, p.T_in, p.Rcs.value,
        p.fixed_flow, p.dP_max_kPa, p.min_margin)

    p.dual_candidates, p.dual_rejections = cands, rej

    print()
    d.info(f"{len(cands)} designs met every constraint.")
    if rej:
        print()
        print(f"  {d.C.BOLD}Rejections{d.C.END}")
        rows = [[diagnose.REJECTION_LABELS.get(k, k), str(v)]
                for k, v in rej.most_common()]
        d.table(rows, ["Reason", "Count"])

    if not cands:
        print()
        d.fail("No dual-region geometry meets the requirements.")
        if rej.most_common(1)[0][0] == "centre_starved":
            d.info(g.FAILURE_CAUSES["centre_starved"])
        _show_levers(p)
        return False

    props = pk.rank_dual(cands)
    labels = {"low_pressure": "LOWEST PUMPING POWER",
              "balanced": "BALANCED",
              "high_margin": "HIGHEST MARGIN ON THE CORE"}

    for i, key in enumerate(["low_pressure", "balanced", "high_margin"], 1):
        if key not in props:
            continue
        c, why = props[key]
        print()
        print(f"  {d.C.HEAD}{d.C.BOLD}Option {i} — {labels[key]}{d.C.END}")
        d.table([
            ["CENTRE  channel", f"{c.center.w} × {c.center.H} mm"],
            ["        fin", f"{c.center.t} mm"],
            ["        count", f"{c.center.n}"],
            ["        Re", f"{c.center.Re:.0f}"],
            ["        h", f"{c.center.h:.0f} W/m²·K"],
            ["        fin efficiency", f"{c.center.eta_fin:.2f}"],
            ["        flow", f"{c.center.flow:.2f} L/min "
                             f"({c.flow_fraction_center*100:.0f}%)"],
            ["", ""],
            ["EDGE    channel", f"{c.edge.w} × {c.edge.H} mm"],
            ["        fin", f"{c.edge.t} mm"],
            ["        count", f"{c.edge.n} per side"],
            ["        flow", f"{c.edge.flow:.2f} L/min per side"],
            ["", ""],
            ["Base thickness", f"{c.delta} mm"],
            ["Pressure drop", f"{c.dP/1000:.2f} kPa"],
            ["Pump power", f"{c.P_pump:.3f} W"],
            ["", ""],
            ["Tj core", f"{c.Tj_center:.1f} °C  "
                        f"(margin {c.margin_center:.1f})"],
            ["Tj memory, self only", f"{c.Tj_hbm:.1f} °C"],
            ["Tj memory, +crosstalk", f"{c.Tj_hbm_with_crosstalk:.1f} °C  "
                                      f"(margin {c.margin_hbm:.1f})"],
        ])
        d.info(why)

    print()
    d.rule()
    choice = d.ask_choice(
        "Select a design",
        {"low_pressure": "Option 1 — lowest pumping power",
         "balanced": "Option 2 — balanced",
         "high_margin": "Option 3 — highest margin on the core"},
        default="balanced")

    p.selected_dual = props[choice][0]
    c = p.selected_dual
    print()
    d.good(f"Selected: {c.summary()}")

    print()
    d.warn(f"Memory temperature includes a {pk.CROSSTALK_ESTIMATE:.0f} °C "
           f"allowance for lateral conduction from the core. Analytical "
           f"methods cannot resolve 3D cross-talk — CFD is required to "
           f"confirm it. The self-heating figure alone "
           f"({c.Tj_hbm:.1f} °C) would be optimistic.")

    return d.confirm("Proceed to pump selection?")


def stage4_single(p: Problem) -> bool:
    d.stage(4, "Geometry Design")
    fluid = data.FLUIDS[p.fluid_key]

    d.info("This is the inverse problem. Rather than asking you to guess a "
           "geometry and checking it, the tool searches the manufacturable "
           "design space for geometries that meet your resistance target, "
           "and shows the trade-off between them.")

    # --- material
    p.solid_key = d.ask_choice(
        "Cold plate material",
        {k: f"{v['name']}  (k = {v['k']} W/m·K)"
         for k, v in data.SOLIDS.items()},
        default="copper", guide=g.MATERIAL)
    k_solid = data.SOLIDS[p.solid_key]["k"]

    # --- constraints
    p.dP_max_kPa = d.ask_float("Maximum allowable pressure drop", 50.0,
                               "kPa", g.DP_MAX)
    p.min_margin = d.ask_float("Minimum thermal margin required", 5.0,
                               "°C", g.MIN_MARGIN)

    # --- flow rate: constraint or design variable?
    flow_mode = d.ask_choice(
        "Flow rate handling",
        {"search": "Let the search optimise it  (conceptual design)",
         "fixed": "I have a fixed flow rate  (pump already specified)"},
        default="search", guide=g.FLOW_MODE)

    if flow_mode == "fixed":
        p.fixed_flow = d.ask_float(
            "Available flow rate", 2.0, "L/min", g.FLOW_RATE)
        print()
        d.info(f"Flow fixed at {p.fixed_flow} L/min. The search now has "
               f"four variables (w, H, t, δ) instead of five.")
    else:
        p.fixed_flow = None

    # --- explain what is being searched
    print()
    d.teach(g.BASE_THICKNESS, compact=True)
    d.teach(g.CHANNEL_WIDTH, compact=True)
    d.teach(g.ASPECT_RATIO, compact=True)

    print()
    print(f"  {d.C.BOLD}Search space{d.C.END}")
    d.table([
        ["Channel width (w)", f"{optimize.GRID['w'][0]} – "
                              f"{optimize.GRID['w'][-1]} mm"],
        ["Channel height (H)", f"{optimize.GRID['h'][0]} – "
                               f"{optimize.GRID['h'][-1]} mm"],
        ["Fin thickness (t)", f"{optimize.GRID['t'][0]} – "
                              f"{optimize.GRID['t'][-1]} mm"],
        ["Base thickness (δ)", f"{optimize.GRID['delta'][0]} – "
                               f"{optimize.GRID['delta'][-1]} mm"],
        ["Flow rate (V̇)",
         f"{p.fixed_flow} L/min (fixed)" if p.fixed_flow
         else f"{optimize.GRID['flow'][0]} – "
              f"{optimize.GRID['flow'][-1]} L/min"],
    ])
    print()
    d.info(f"Constraints applied: fin efficiency ≥ "
           f"{optimize.LIMITS['eta_fin_min']}, aspect ratio ≤ "
           f"{optimize.LIMITS['AR_max']}, channel width ≥ "
           f"{optimize.LIMITS['w_min']} mm (clogging floor), Reynolds "
           f"outside the 2300–4000 transition band.")

    print()
    d.info("Searching...")
    cands, rep = optimize.search(
        A_die_mm2=p.A_die_mm2, footprint_mm2=p.footprint_mm2,
        fluid=fluid, k_solid=k_solid, Q=p.Q, T_in=p.T_in,
        Tj_max=p.Tj_max, Rjc=p.Rjc, Rcs=p.Rcs.value,
        R_available=p.R_available - p.Rcs.value,
        dP_max_kPa=p.dP_max_kPa, min_margin=p.min_margin,
        fixed_flow=p.fixed_flow)

    p.search_report = rep
    p.candidates_found = len(cands)

    print()
    d.info(f"Evaluated {rep.total_tried} combinations. "
           f"{rep.passed} met every constraint.")

    # --- diagnosis
    print()
    print(f"  {d.C.BOLD}Why candidates were rejected{d.C.END}")
    d.table(diagnose.summarise_rejections(rep.rejections, rep.total_tried),
            ["Reason", "Count", "Share"])

    if not cands:
        print()
        d.fail("No manufacturable geometry meets the requirements.")
        print()
        print(f"  {d.C.BOLD}Diagnosis{d.C.END}")
        advice = diagnose.diagnose_search(
            rep, p.R_available - p.Rcs.value, p.footprint_mm2,
            p.tim_key, p.dP_max_kPa)
        for a in advice:
            print()
            d.info(a)

        if rep.near_miss is not None:
            nm = rep.near_miss
            print()
            d.info(f"Closest attempt: {nm.summary()} → R_sa = "
                   f"{nm.R_sa:.5f} °C/W, Tj = {nm.Tj:.1f} °C "
                   f"({rep.near_miss_gap*100:.0f}% short).")

        print()
        _show_levers(p)
        return False

    # --- present options
    proposals = optimize.rank(cands)
    labels = {"low_pressure": "LOWEST PUMPING POWER",
              "balanced": "BALANCED",
              "high_margin": "HIGHEST THERMAL MARGIN"}
    order = ["low_pressure", "balanced", "high_margin"]

    d.good(f"{len(cands)} geometries meet the target. Three "
           f"representative options:")

    for i, key in enumerate(order, 1):
        if key not in proposals:
            continue
        c, why = proposals[key]
        print()
        print(f"  {d.C.HEAD}{d.C.BOLD}Option {i} — {labels[key]}{d.C.END}")
        d.table([
            ["Channel width (w)", f"{c.w} mm"],
            ["Channel height (H)", f"{c.h} mm"],
            ["Fin thickness (t)", f"{c.t} mm"],
            ["Base thickness (δ)", f"{c.delta} mm"],
            ["Channel count (N)", f"{c.n}"],
            ["Fin array width", f"{c.W_fin:.1f} mm  "
                                f"({c.width_used:.1f} mm used)"],
            ["Fin array length (flow)", f"{c.L_fin:.1f} mm"],
            ["Aspect ratio", f"{c.AR:.1f} : 1"
                             + ("  (Nu interpolated)" if c.Nu_approx else "")],
            ["Flow rate", f"{c.flow} L/min"],
            ["", ""],
            ["Reynolds", f"{c.Re:.0f}  ({c.regime}"
                         + (", developing)" if c.developing else ")")],
            ["Nusselt", f"{c.Nu:.2f}"],
            ["Convection coeff.", f"{c.h_conv:.0f} W/m²·K"],
            ["Fin efficiency", f"{c.eta_fin:.2f}"],
            ["", ""],
            ["R_base", f"{c.R_base:.5f} °C/W"],
            ["R_sa", f"{c.R_sa:.5f} °C/W"],
            ["Junction temp.", f"{c.Tj:.1f} °C  (margin "
                               f"{c.margin:.1f} °C)"],
            ["", ""],
            ["Pressure drop", f"{c.dP/1000:.2f} kPa"],
            ["Hydraulic power", f"{c.P_hyd:.3f} W"],
            ["Pump power @60%", f"{c.P_pump:.3f} W"],
        ])
        d.info(why)

    # --- selection
    print()
    d.rule()
    choice = d.ask_choice(
        "Select a geometry",
        {"low_pressure": "Option 1 — lowest pumping power",
         "balanced": "Option 2 — balanced",
         "high_margin": "Option 3 — highest thermal margin"},
        default="balanced",
        why="All three meet your target. They differ only in what they "
            "prioritise.")

    p.selected = proposals[choice][0]
    c = p.selected
    print()
    d.good(f"Selected: {c.summary()}")

    if c.Nu_approx:
        print()
        d.warn(f"Aspect ratio {c.AR:.1f} exceeds the Shah & London tabulated "
               f"range (max 8). The Nusselt number was interpolated toward "
               f"the parallel-plate limit and should be treated as "
               f"approximate. This is a genuine correlation limitation, not "
               f"a code error — confirm in CFD.")

    if c.developing:
        print()
        d.info(f"x* = {c.x_star:.4f} < 0.05, so the flow is still thermally "
               f"developing. The entry-length correction has been applied, "
               f"raising Nu above the fully developed value.")

    # --- Show the full derivation for the selected design, in order.
    # Reynolds cannot be an input: it is derived from geometry and flow,
    # and it is what then selects the Nusselt correlation.
    print()
    d.stage("4b", "Derivation Chain for the Selected Design")
    d.info("Reynolds number is not an input — it is computed from the "
           "geometry and flow rate, and it is what then decides which "
           "Nusselt correlation applies. This is that chain, in order.")

    fl = fluid
    plate_side = math.sqrt(p.footprint_mm2)

    print()
    print(f"  {d.C.BOLD}Step 1 — Fin array dimensions and channel count"
          f"{d.C.END}")
    print(f"    {d.C.HEAD}W_fin = sqrt(footprint)          "
          f"(across the plate){d.C.END}")
    print(f"    {d.C.HEAD}L_fin = sqrt(A_die) + 2d         "
          f"(along the flow, 45 deg spreading){d.C.END}")
    print(f"    {d.C.HEAD}N     = W_fin / (w + t){d.C.END}")
    print()
    print(f"    {d.C.DIM}Working{d.C.END}")
    print(f"      Array width    sqrt({p.footprint_mm2:.0f})"
          f"            =  {c.W_fin:.1f} mm")
    print(f"      Array length   sqrt({p.A_die_mm2:.0f}) + 2({c.delta})"
          f"   =  {c.L_fin:.1f} mm")
    print(f"      Pitch          {c.w} + {c.t}"
          f"              =  {c.w + c.t:.2f} mm")
    print(f"      Channel count  {c.W_fin:.1f} / {c.w + c.t:.2f}"
          f"        =  {c.n}")
    print(f"      Width used     {c.n} x {c.w + c.t:.2f}"
          f"          =  {c.width_used:.1f} mm")
    print(f"    {d.C.OK}> {c.n} channels on a {c.W_fin:.1f} x "
          f"{c.L_fin:.1f} mm array{d.C.END}")
    if c.W_fin > c.L_fin * 1.2:
        print()
        d.warn(f"The array is wider ({c.W_fin:.1f} mm) than the 45 degree "
               f"spreading length ({c.L_fin:.1f} mm). Fins toward the edges "
               f"receive less heat than those over the die, so effective "
               f"area is optimistic here. CFD will show the real "
               f"distribution across the array.")

    p.record(core.hydraulic_diameter(c.w, c.h))
    p.record(core.channel_velocity(c.flow, c.n, c.w, c.h))
    p.record(core.reynolds(fl, c.u, c.D_H))

    print()
    print(f"  {d.C.BOLD}Step 5 — Flow regime decides the correlation"
          f"{d.C.END}")
    if c.Re < 2300:
        d.good(f"Re = {c.Re:.0f} < 2300 → LAMINAR")
        d.info("Nusselt comes from the Shah & London table for this aspect "
               "ratio. No turbulence model is needed in CFD.")
    else:
        d.good(f"Re = {c.Re:.0f} > 4000 → TURBULENT")
        d.info("Nusselt comes from the Dittus-Boelter correlation. Use SST "
               "k-ω in CFD with y+ near 1.")

    print()
    print(f"  {d.C.BOLD}Step 6 — Thermal entry length{d.C.END}")
    print(f"    {d.C.HEAD}x* = (L/D_H) / (Re · Pr){d.C.END}")
    print(f"    {d.C.DIM}Substituting:{d.C.END}  = "
          f"({c.L_fin/1000:.4f}/{c.D_H:.6f}) / ({c.Re:.0f} × {fl.Pr:.2f})")
    print(f"    {d.C.OK}> x* = {c.x_star:.5f}{d.C.END}")
    if c.developing:
        d.info(f"x* < 0.05, so the thermal boundary layer is still "
               f"DEVELOPING. The Shah entry-length correction applies and "
               f"raises Nusselt above the fully developed value.")
    else:
        d.info("x* >= 0.05, so the flow is fully developed and the "
               "tabulated Nusselt value applies directly.")

    print()
    print(f"  {d.C.BOLD}Step 7 — Nusselt, then convection coefficient"
          f"{d.C.END}")
    if c.developing:
        Nu_fd = core.nusselt_laminar_rect(c.AR, "q",
                                          one_side_heated=True).value
        print(f"    {d.C.HEAD}Nu = Nu_fd + 0.0668·Gz / "
              f"(1 + 0.04·Gz^(2/3)),   Gz = 1/x*{d.C.END}")
        print()
        print(f"    {d.C.DIM}Working{d.C.END}")
        print(f"      Fully developed (table)   AR = {c.AR:.1f}"
              f"          =  {Nu_fd:.2f}")
        print(f"      Graetz parameter          1 / {c.x_star:.5f}"
              f"    =  {1/c.x_star:.1f}")
        print(f"      Entry-length correction   "
              f"                    =  +{c.Nu - Nu_fd:.2f}")
        print(f"    {d.C.OK}> Nu = {c.Nu:.2f}{d.C.END}")
        d.info("The entry correction is significant here. Ignoring it "
               "would underpredict heat transfer, which is conservative "
               "but not accurate.")
    else:
        print(f"    {d.C.HEAD}Nu from Shah & London table, "
              f"AR = {c.AR:.1f}{d.C.END}")
        print(f"    {d.C.OK}> Nu = {c.Nu:.2f}{d.C.END}")
    if c.Nu_approx:
        d.warn(f"AR {c.AR:.1f} exceeds the tabulated range (max 8). The "
               f"fully developed value was interpolated toward the "
               f"parallel-plate limit and is approximate. Confirm in CFD.")
    p.record(core.conv_coefficient(c.Nu, fl.k, c.D_H))

    print()
    print(f"  {d.C.BOLD}Step 8 — Fin efficiency and effective area{d.C.END}")
    p.record(core.fin_efficiency(c.h_conv, k_solid, c.t, c.h))
    p.record(core.effective_area(c.n, c.h, c.L_fin, c.eta_fin))

    print()
    print(f"  {d.C.BOLD}Step 9 — Resistances{d.C.END}")
    p.record(core.convective_resistance(c.h_conv, c.A_eff))
    m_dot_sel = c.flow / 60000.0 * fl.rho
    p.record(core.caloric_resistance(m_dot_sel, fl.cp))
    print()
    print(f"    {d.C.HEAD}R_sa = R_conv + R_cal{d.C.END}")
    print(f"    {d.C.DIM}Substituting:{d.C.END}  = {c.R_conv:.5f} + "
          f"{c.R_cal:.5f}")
    print(f"    {d.C.OK}> R_sa = {c.R_sa:.5f} °C/W{d.C.END}")

    print()
    print(f"  {d.C.BOLD}Step 10 — Pressure drop{d.C.END}")
    p.record(core.friction_factor(c.Re))
    p.record(core.pressure_drop(c.f, c.L_fin, c.D_H, fl.rho, c.u))

    # --- sensitivity
    print()
    print(f"  {d.C.BOLD}Sensitivity — one variable at a time{d.C.END}")
    d.info("Which lever actually moves the result. Run around the selected "
           "design.")
    print()
    rows = optimize.sensitivity(c, p.A_die_mm2, p.footprint_mm2, fluid,
                                k_solid, p.Q, p.T_in, p.Tj_max,
                                p.Rjc, p.Rcs.value)
    d.table(rows, ["Change", "Tj (°C)", "ΔP (kPa)", "η_fin", "Re",
                   "P_pump (W)"])

    return d.confirm("Proceed to pump selection?")


# ======================================================================
# STAGE 5 — Pump
# ======================================================================

def stage5(p: Problem) -> bool:
    d.stage(5, "Pump Selection")
    if p.selected_dual:
        return _stage5_dual(p)
    c = p.selected
    fluid = data.FLUIDS[p.fluid_key]

    d.info("A pump is specified by its operating point — the pressure it "
           "must deliver at the required flow. Efficiency then determines "
           "the electrical power it consumes.")

    print()
    print(f"  {d.C.BOLD}Operating point{d.C.END}")
    d.table([
        ["Flow rate", f"{c.flow} L/min  "
                      f"({c.flow/60000:.6f} m³/s)"],
        ["Pressure rise required", f"{c.dP/1000:.2f} kPa  "
                                   f"({c.dP:.0f} Pa)"],
    ])

    print()
    print(f"  {d.C.BOLD}Power{d.C.END}")
    print(f"  {d.C.DIM}{'-' * 72}{d.C.END}")
    print(f"    {d.C.HEAD}{d.C.BOLD}P_hydraulic = ΔP × V̇{d.C.END}")
    print(f"    {d.C.DIM}Substituting:{d.C.END}  "
          f"= {c.dP:.0f} × {c.flow/60000:.7f}")
    print(f"    {d.C.OK}> P_hydraulic = {c.P_hyd:.4f} W{d.C.END}")
    print()
    print(f"    {d.C.HEAD}{d.C.BOLD}P_pump = P_hydraulic / η_pump{d.C.END}")
    print(f"    {d.C.DIM}Substituting:{d.C.END}  "
          f"= {c.P_hyd:.4f} / 0.60")
    print(f"    {d.C.OK}> P_pump = {c.P_pump:.4f} W{d.C.END}")
    print()
    d.info("Efficiency DIVIDES, not multiplies. A pump has bearing "
           "friction, internal leakage, and hydraulic losses, so the "
           "electrical power drawn is always greater than the useful power "
           "delivered to the fluid.")

    print()
    d.warn("Pressure drop here covers straight-channel friction only. "
           "Entrance and exit losses, bends, and manifold distribution can "
           "add 20–50% in a real plate. Size the pump with margin against "
           "this figure, and confirm against the manufacturer's pump curve.")

    return d.confirm("Proceed to CFD setup guidance?")


# ======================================================================
# STAGE 6 — CFD handoff
# ======================================================================

def _stage5_dual(p: Problem) -> bool:
    c = p.selected_dual
    d.info("A pump is specified by its operating point — the pressure it "
           "must deliver at the required flow. Both channel regions share "
           "the same pressure drop because they are parallel.")
    print()
    d.table([
        ["Total flow", f"{c.total_flow} L/min"],
        ["  to centre", f"{c.center.flow:.2f} L/min "
                        f"({c.flow_fraction_center*100:.0f}%)"],
        ["  to each edge", f"{c.edge.flow:.2f} L/min"],
        ["Pressure rise", f"{c.dP:.0f} Pa  ({c.dP/1000:.2f} kPa)"],
        ["Hydraulic power", f"{c.P_hyd:.4f} W"],
        ["Pump power at 60%", f"{c.P_pump:.4f} W"],
    ])
    print()
    print(f"    {d.C.HEAD}P_hyd = ΔP × V̇     "
          f"P_pump = P_hyd / η_pump{d.C.END}")
    print()
    d.info("Efficiency divides rather than multiplies — a pump always "
           "draws more than it delivers to the fluid.")
    print()
    d.warn("Straight-channel friction only. Entrance, exit, and manifold "
           "losses add 20-50% in a real plate, and the flow-guiding "
           "features needed to force coolant into the centre will add "
           "more. Size the pump with margin.")
    return d.confirm("Proceed to CFD setup guidance?")


def stage6(p: Problem) -> bool:
    d.stage(6, "CFD Setup Guidance")
    if p.selected_dual:
        return _stage6_dual(p)
    c = p.selected
    fluid = data.FLUIDS[p.fluid_key]

    d.info("The tool stops here. What follows is what YOU set up in Fluent "
           "or Icepak, derived from the calculations above rather than from "
           "generic advice.")

    print()
    print(f"  {d.C.BOLD}Geometry to build{d.C.END}")
    d.table([
        ["Base plate", f"{c.W_fin:.1f} (W) × {c.L_fin:.1f} (L) × "
                       f"{c.delta} mm thick"],
        ["Material", data.SOLIDS[p.solid_key]["name"]],
        ["Channel width", f"{c.w} mm"],
        ["Channel height (depth)", f"{c.h} mm"],
        ["Fin thickness", f"{c.t} mm"],
        ["Fin pitch", f"{c.w + c.t:.2f} mm"],
        ["Channel count", f"{c.n}"],
        ["Array width used", f"{c.width_used:.1f} mm of "
                             f"{c.W_fin:.1f} mm"],
        ["Channel length (flow)", f"{c.L_fin:.1f} mm"],
        ["Hydraulic diameter", f"{c.D_H*1000:.3f} mm"],
        ["Aspect ratio", f"{c.AR:.1f} : 1"],
    ])
    print()
    d.info(f"Channel length ({c.L_fin:.1f} mm) follows the 45° spreading "
           f"rule: sqrt(die area) plus twice the base thickness. Array "
           f"width ({c.W_fin:.1f} mm) is set by the available footprint "
           f"and is what determines how many channels fit — "
           f"{c.n} channels at {c.w + c.t:.2f} mm pitch occupy "
           f"{c.width_used:.1f} mm.")

    print()
    print(f"  {d.C.BOLD}Physics setup{d.C.END}")
    if c.Re < 2300:
        d.good("Laminar — do NOT enable a turbulence model.")
        d.info(f"Re = {c.Re:.0f}, well below 2300. Applying a turbulence "
               f"model here adds spurious eddy viscosity and will "
               f"overpredict heat transfer.")
        mesh_note = ("No y+ constraint applies. Still resolve the near-wall "
                     "region — aim for at least 8–10 cells across the "
                     "channel half-width to capture the thermal gradient.")
    else:
        d.good("Turbulent — use SST k-ω.")
        d.info("Blends k-ω near the wall with k-ε in the free stream, and "
               "includes a shear stress limiter that predicts separation "
               "under adverse pressure gradients correctly.")
        mesh_note = "Target y+ ≈ 1 at all heated walls."

    print()
    print(f"  {d.C.BOLD}Mesh{d.C.END}")
    d.info(mesh_note)
    if c.Re >= 2300:
        cell = core.first_cell_height(fluid, c.u, c.Re, 1.0)
        p.log.append(cell)
        d.show(cell)
        d.info("Use ~15 inflation layers with a growth rate of 1.2. Never "
               "exceed 1.3 — cells jumping in size degrade gradient "
               "resolution.")

    m_dot = c.flow / 60000.0 * fluid.rho
    print()
    print(f"  {d.C.BOLD}Boundary conditions{d.C.END}")
    d.table([
        ["Inlet", f"velocity {c.u:.4f} m/s at {p.T_in} °C"],
        ["Inlet (alternative)", f"mass flow {m_dot:.5f} kg/s"],
        ["Outlet", "pressure outlet, 0 Pa gauge"],
        ["Die surface", f"heat flux {p.q_flux.value*1e4:.0f} W/m² "
                        f"({p.Q} W over {p.A_die_mm2} mm²)"],
        ["External walls", "adiabatic"],
        ["Solid–fluid interface", "coupled (conjugate heat transfer)"],
        ["Solver", "pressure-based, steady, energy equation ON"],
        ["Convergence", "1e-6 energy, 1e-4 continuity and momentum"],
    ])
    print()
    d.warn("Apply a realistic non-uniform power map if you have one. A "
           "uniform flux computes an average and will pass on paper while "
           "the real hot spot fails.")

    dT_cool = p.Q / (m_dot * fluid.cp)
    print()
    print(f"  {d.C.BOLD}Compare your CFD against these{d.C.END}")
    d.table([
        ["Junction temperature", f"{c.Tj:.1f} °C"],
        ["Pressure drop", f"{c.dP:.0f} Pa  ({c.dP/1000:.2f} kPa)"],
        ["Convection coefficient", f"{c.h_conv:.0f} W/m²·K"],
        ["Coolant temperature rise", f"{dT_cool:.1f} °C"],
        ["Fin efficiency", f"{c.eta_fin:.2f}"],
    ])
    print()
    d.warn("If CFD disagrees by more than about 20%, one of them is wrong. "
           "Check contact resistance and boundary conditions first — they "
           "are the most commonly idealised in a model and the most "
           "commonly wrong in reality.")

    print()
    print(f"  {d.C.BOLD}Post-processing checklist{d.C.END}")
    for item in [
        "Energy balance closes: heat in equals heat carried out by coolant",
        "Per-channel flow uniformity — maldistribution starves far channels "
        "and creates hot spots the average hides",
        "Actual y+ on heated walls, if turbulent",
        "Peak temperature location, not just the average",
        "Grid independence: refine and confirm results stop changing",
    ]:
        d.info(f"[ ] {item}")

    # --- formula appendix
    print()
    d.stage(7, "Formulas Used")
    d.info("Every relation applied in this analysis, in order.")
    seen = set()
    for st in p.log:
        if st.name in seen:
            continue
        seen.add(st.name)
        print()
        print(f"  {d.C.BOLD}{st.name}{d.C.END}")
        print(f"    {d.C.HEAD}{st.formula}{d.C.END}")
        if st.symbols:
            wsym = max(len(x[0]) for x in st.symbols)
            for sym, meaning, unit in st.symbols:
                u = f"  [{unit}]" if unit and unit != "-" else ""
                print(f"      {d.C.DIM}{sym.ljust(wsym)}  {meaning}{u}"
                      f"{d.C.END}")

    # --- export
    print()
    d.rule("=")
    if d.confirm("Export the full report (HTML + Markdown)?"):
        try:
            files = report.save(p)
            print()
            for fn in files:
                d.good(f"Written: {fn}")
            d.info("Open the HTML file in a browser — formulas render as "
                   "proper mathematics and the educational content is "
                   "included. The Markdown file displays on GitHub.")
        except Exception as e:
            d.fail(f"Could not write the report: {e}")
            import traceback
            traceback.print_exc()

    return True


def _stage6_dual(p: Problem) -> bool:
    c = p.selected_dual
    fluid = data.FLUIDS[p.fluid_key]

    d.info("The tool stops here. What follows is what you set up in "
           "Fluent, Icepak, or SimScale, derived from the calculations "
           "above.")

    print()
    print(f"  {d.C.BOLD}Package geometry to build{d.C.END}")
    rows = [["Interposer / package",
             f"{p.pkg.footprint_w} × {p.pkg.footprint_l} mm"]]
    for z in p.pkg.zones:
        rows.append([z.name,
                     f"{z.count} × ({z.width:.1f} × {z.length:.1f} mm)"])
    d.table(rows)

    print()
    print(f"  {d.C.BOLD}Cold plate geometry{d.C.END}")
    d.table([
        ["Plate envelope", f"{p.pkg.footprint_w} × {p.pkg.footprint_l} "
                           f"× {c.delta + c.center.H:.1f} mm"],
        ["Material", data.SOLIDS[p.solid_key]["name"]],
        ["Base thickness", f"{c.delta} mm"],
        ["Channel depth (both regions)", f"{c.center.H} mm"],
        ["", ""],
        ["CENTRE region width", f"{p.pkg.center_width:.1f} mm"],
        ["  channel width", f"{c.center.w} mm"],
        ["  fin thickness", f"{c.center.t} mm"],
        ["  pitch", f"{c.center.w + c.center.t:.2f} mm"],
        ["  channel count", f"{c.center.n}"],
        ["", ""],
        ["EDGE region width (each)", f"{p.pkg.edge_width_each:.1f} mm"],
        ["  channel width", f"{c.edge.w} mm"],
        ["  fin thickness", f"{c.edge.t} mm"],
        ["  pitch", f"{c.edge.w + c.edge.t:.2f} mm"],
        ["  channel count", f"{c.edge.n} per side"],
        ["", ""],
        ["Flow length", f"{p.pkg.footprint_l} mm"],
    ])

    print()
    print(f"  {d.C.BOLD}Heat flux boundary conditions{d.C.END}")
    rows = []
    for z in p.pkg.zones:
        rows.append([z.name, f"{z.count}×",
                     f"{z.heat_flux * 1e4:,.0f} W/m²"])
    rows.append(["Interposer / remainder", "", "adiabatic"])
    d.table(rows, ["Surface", "Count", "Heat flux"])

    print()
    print(f"  {d.C.BOLD}Flow boundary conditions{d.C.END}")
    m_dot = c.total_flow / 60000.0 * fluid.rho
    d.table([
        ["Inlet", f"{c.total_flow} L/min at {p.T_in} °C"],
        ["Inlet (mass flow)", f"{m_dot:.5f} kg/s"],
        ["Outlet", "pressure outlet, 0 Pa gauge"],
        ["Coolant", fluid.name],
        ["  density", f"{fluid.rho} kg/m³"],
        ["  viscosity", f"{fluid.mu} Pa·s"],
        ["  conductivity", f"{fluid.k} W/m·K"],
        ["  specific heat", f"{fluid.cp} J/kg·K"],
        ["Solid–fluid interface", "coupled (conjugate heat transfer)"],
    ])
    print()
    d.info("Do NOT impose the flow split as a boundary condition. Model "
           "the real channel geometry and let the solver divide the flow "
           "— comparing its split against the predicted "
           f"{c.flow_fraction_center*100:.0f}% is one of the most useful "
           "checks available.")

    print()
    print(f"  {d.C.BOLD}Physics{d.C.END}")
    if max(c.center.Re, c.edge.Re) < 2300:
        d.good(f"Laminar in both regions "
               f"(Re = {c.center.Re:.0f} centre, {c.edge.Re:.0f} edge)")
        d.info("Do not enable a turbulence model. Applying one adds "
               "spurious eddy viscosity and overpredicts heat transfer.")
    else:
        d.warn("At least one region is turbulent — use SST k-ω with "
               "y+ near 1 on heated walls.")

    print()
    print(f"  {d.C.BOLD}Compare your CFD against these{d.C.END}")
    dT = p.Q / (m_dot * fluid.cp)
    d.table([
        ["Tj core", f"{c.Tj_center:.1f} °C"],
        ["Tj memory (self-heating)", f"{c.Tj_hbm:.1f} °C"],
        ["Tj memory (with crosstalk est.)",
         f"{c.Tj_hbm_with_crosstalk:.1f} °C"],
        ["Pressure drop", f"{c.dP:.0f} Pa"],
        ["Flow to centre", f"{c.flow_fraction_center*100:.0f}%"],
        ["h, centre", f"{c.center.h:.0f} W/m²·K"],
        ["h, edge", f"{c.edge.h:.0f} W/m²·K"],
        ["Coolant ΔT", f"{dT:.1f} °C"],
    ])

    print()
    print(f"  {d.C.BOLD}What to look for{d.C.END}")
    for item in [
        "Memory temperature versus the self-heating prediction — the "
        "difference IS the cross-talk, and it is the headline result",
        "Actual flow split between centre and edge regions",
        "Per-channel flow uniformity within each region",
        "Peak temperature location on the core, not the average",
        "Energy balance closure",
        "Grid independence",
    ]:
        d.info(f"[ ] {item}")

    print()
    d.rule("=")
    if d.confirm("Export the full report?"):
        try:
            files = report.save(p)
            print()
            for fn in files:
                d.good(f"Written: {fn}")
        except Exception as e:
            d.fail(f"Could not write the report: {e}")
            import traceback
            traceback.print_exc()
    return True


# ======================================================================
# Runner
# ======================================================================

def run():
    d.banner("THERMAL DESIGN ADVISOR")
    d.info("A physics-based design tool for electronics cooling. It "
           "explains every parameter, shows every calculation, proposes "
           "geometry from your resistance target, and diagnoses failure "
           "when a design will not close.")
    print()
    d.warn("This is FIRST-PASS SIZING using correlations, not optimisation "
           "and not a substitute for CFD. It narrows the design space so "
           "your simulation time is spent on a sensible starting point. "
           "Validate everything in simulation.")

    p = Problem()
    for fn in (stage0, stage1, stage2, stage3, stage4, stage5, stage6):
        if not fn(p):
            print()
            d.info("Stopped.")
            return p

    print()
    d.banner("DESIGN PASS COMPLETE")
    d.info("Build the geometry, run the simulation with the settings above, "
           "and compare against the predicted values. The tool has narrowed "
           "the design space — CFD confirms it.")
    return p

"""
core.py — Calculation primitives.

Design principle: every calculation returns a Step object carrying the
formula, the substituted values, and the result. Transparency is
structural, not an afterthought — the display layer cannot show a
number without also having the reasoning that produced it.
"""

from dataclasses import dataclass, field
from typing import Optional
import math


@dataclass
class Step:
    """
    A single calculation with its full derivation.

    formula      plain-text form shown in the terminal
    latex        LaTeX form used in the HTML report
    symbols      [(symbol, meaning, unit), ...] defining every term
    intermediate [(label, expression, value_str), ...] sub-steps
    """
    name: str
    symbol: str
    formula: str
    substitution: str
    value: float
    unit: str
    note: str = ""
    latex: str = ""
    symbols: list = field(default_factory=list)
    intermediate: list = field(default_factory=list)

    def __repr__(self) -> str:
        return f"{self.symbol} = {self.value:.4g} {self.unit}"


@dataclass
class Fluid:
    """Coolant thermophysical properties at the working temperature."""
    name: str
    rho: float      # density, kg/m3
    mu: float       # dynamic viscosity, Pa.s
    k: float        # thermal conductivity, W/m.K
    cp: float       # specific heat, J/kg.K

    @property
    def Pr(self) -> float:
        """Prandtl number = mu*cp/k."""
        return self.mu * self.cp / self.k

    @property
    def nu(self) -> float:
        """Kinematic viscosity, m2/s."""
        return self.mu / self.rho


# ----------------------------------------------------------------------
# STAGE 1 — Thermal budget
# ----------------------------------------------------------------------

def thermal_budget(Tj_max: float, T_in: float) -> Step:
    """Total temperature rise available from coolant/ambient to junction."""
    val = Tj_max - T_in
    return Step(
        name="Thermal budget",
        symbol="ΔT_budget",
        formula="ΔT_budget = Tj_max − T_in",
        substitution=f"= {Tj_max} − {T_in}",
        value=val,
        unit="°C",
        note="Total temperature rise you may spend across the entire "
             "resistance chain. Everything downstream must fit inside this.",
        latex=r"\Delta T_{budget} = T_{j,max} - T_{in}",
        symbols=[
            ("ΔT_budget", "Available temperature rise", "°C"),
            ("Tj_max", "Maximum allowable junction temperature", "°C"),
            ("T_in", "Coolant or ambient inlet temperature", "°C"),
        ],
    )


def max_resistance(budget: float, Q: float) -> Step:
    """Convert a temperature budget into an allowable total resistance."""
    val = budget / Q
    return Step(
        name="Maximum allowable total resistance",
        symbol="R_max",
        formula="R_max = ΔT_budget / Q",
        substitution=f"= {budget:.1f} / {Q}",
        value=val,
        unit="°C/W",
        note="The hard ceiling on Rjc + Rcs + Rsa combined.",
        latex=r"R_{max} = \frac{\Delta T_{budget}}{Q}",
        symbols=[
            ("R_max", "Maximum allowable total thermal resistance", "°C/W"),
            ("ΔT_budget", "Available temperature rise", "°C"),
            ("Q", "Power to dissipate", "W"),
        ],
    )


def heat_flux(Q: float, A_die_mm2: float) -> Step:
    """Power per unit die area — the measure of how concentrated the heat is."""
    A_cm2 = A_die_mm2 / 100.0
    val = Q / A_cm2
    return Step(
        name="Heat flux at die",
        symbol="q″",
        formula="q″ = Q / A_die",
        substitution=f"= {Q} W / {A_cm2:.2f} cm²",
        value=val,
        unit="W/cm²",
        note="Concentration, not magnitude, sets the difficulty. "
             "This drives the cooling-method screen.",
        latex=r"q'' = \frac{Q}{A_{die}}",
        symbols=[
            ("q″", "Heat flux at the die", "W/cm²"),
            ("Q", "Power to dissipate", "W"),
            ("A_die", "Die area", "cm²"),
        ],
        intermediate=[
            ("Convert die area", f"{A_die_mm2} mm² ÷ 100", f"{A_cm2:.2f} cm²"),
        ],
    )


# ----------------------------------------------------------------------
# STAGE 2 / 3 — Resistance allocation
# ----------------------------------------------------------------------

def contact_resistance(R_contact_area: float, A_mm2: float, label: str) -> Step:
    """
    Convert an area-specific contact resistance (cm2.K/W) into a
    lumped thermal resistance (K/W) for the given contact area.
    """
    A_cm2 = A_mm2 / 100.0
    val = R_contact_area / A_cm2
    return Step(
        name=f"Contact resistance ({label})",
        symbol=f"R_c,{label}",
        formula="R_contact = R″_contact / A_contact",
        substitution=f"= {R_contact_area} cm²·K/W / {A_cm2:.2f} cm²",
        value=val,
        unit="°C/W",
        note="Estimated from TIM type. Depends on surface finish, "
             "flatness, and mounting pressure — override if measured.",
        latex=r"R_{contact} = \frac{R''_{contact}}{A_{contact}}",
        symbols=[
            ("R_contact", "Lumped contact resistance", "°C/W"),
            ("R″_contact", "Area-specific contact resistance", "cm²·K/W"),
            ("A_contact", "Contact area", "cm²"),
        ],
        intermediate=[
            ("Convert area", f"{A_mm2} mm² ÷ 100", f"{A_cm2:.2f} cm²"),
        ],
    )


def tim_bulk_resistance(BLT_mm: float, k_tim: float, A_mm2: float) -> Step:
    """Conduction through the TIM bulk layer."""
    BLT_m = BLT_mm / 1000.0
    A_m2 = A_mm2 / 1e6
    val = BLT_m / (k_tim * A_m2)
    return Step(
        name="TIM bulk conduction resistance",
        symbol="R_bulk",
        formula="R_bulk = BLT / (k_TIM × A)",
        substitution=f"= {BLT_m:.5f} m / ({k_tim} × {A_m2:.6f} m²)",
        value=val,
        unit="°C/W",
        note="BLT is the compressed bond line thickness after assembly, "
             "not the amount applied.",
        latex=r"R_{bulk} = \frac{BLT}{k_{TIM} \cdot A}",
        symbols=[
            ("R_bulk", "TIM bulk conduction resistance", "°C/W"),
            ("BLT", "Bond line thickness (compressed)", "m"),
            ("k_TIM", "TIM thermal conductivity", "W/m·K"),
            ("A", "Contact area", "m²"),
        ],
        intermediate=[
            ("Convert BLT", f"{BLT_mm} mm ÷ 1000", f"{BLT_m:.6f} m"),
            ("Convert area", f"{A_mm2} mm² ÷ 10⁶", f"{A_m2:.6f} m²"),
        ],
    )


def case_to_sink(R_c_die: float, R_bulk: float, R_c_sink: float) -> Step:
    """Full Rcs including both interface contact resistances."""
    val = R_c_die + R_bulk + R_c_sink
    return Step(
        name="Case-to-sink resistance (total)",
        symbol="R_cs",
        formula="R_cs = R_contact,die + R_bulk + R_contact,sink",
        substitution=f"= {R_c_die:.5f} + {R_bulk:.5f} + {R_c_sink:.5f}",
        value=val,
        unit="°C/W",
        note="Contact terms often exceed the bulk term for thin, "
             "high-conductivity TIMs.",
        latex=r"R_{cs} = R_{c,die} + R_{bulk} + R_{c,sink}",
        symbols=[
            ("R_cs", "Total case-to-sink resistance", "°C/W"),
            ("R_c,die", "Contact resistance at the die interface", "°C/W"),
            ("R_bulk", "Conduction through the TIM layer", "°C/W"),
            ("R_c,sink", "Contact resistance at the sink interface", "°C/W"),
        ],
    )


def allowable_Rsa(budget: float, Q: float, Rjc: float, Rcs: float) -> Step:
    """
    Backward-calculated sink-to-ambient budget. This is the rigorous
    gate for cooling method selection.
    """
    val = budget / Q - Rjc - Rcs
    return Step(
        name="Allowable sink-to-ambient resistance",
        symbol="R_sa,allow",
        formula="R_sa,allow = (Tj_max − T_in)/Q − R_jc − R_cs",
        substitution=f"= {budget:.1f}/{Q} − {Rjc} − {Rcs:.5f}",
        value=val,
        unit="°C/W",
        note="Everything the cooling solution must achieve. "
             "If negative, the problem is infeasible as specified.",
        latex=r"R_{sa,allow} = \frac{T_{j,max} - T_{in}}{Q} - R_{jc} - R_{cs}",
        symbols=[
            ("R_sa,allow", "Resistance budget left for the cooling solution", "°C/W"),
            ("R_jc", "Junction-to-case resistance (fixed by the package)", "°C/W"),
            ("R_cs", "Case-to-sink resistance (the TIM)", "°C/W"),
        ],
        intermediate=[
            ("Total budget", f"{budget:.1f} / {Q}", f"{budget/Q:.5f} °C/W"),
            ("Less Rjc", f"{budget/Q:.5f} − {Rjc}", f"{budget/Q - Rjc:.5f} °C/W"),
            ("Less Rcs", f"{budget/Q - Rjc:.5f} − {Rcs:.5f}", f"{val:.5f} °C/W"),
        ],
    )


# ----------------------------------------------------------------------
# STAGE 4 — Flow and geometry
# ----------------------------------------------------------------------

def hydraulic_diameter(w_mm: float, h_mm: float) -> Step:
    """D_H = 4A/P for a rectangular channel."""
    w, h = w_mm / 1000.0, h_mm / 1000.0
    val = 2 * w * h / (w + h)
    return Step(
        name="Hydraulic diameter",
        symbol="D_H",
        formula="D_H = 4A/P = 2wh/(w+h)",
        substitution=f"= 2({w:.5f})({h:.5f})/({w:.5f}+{h:.5f})",
        value=val,
        unit="m",
        note="Lets circular-pipe correlations apply to non-circular channels.",
        latex=r"D_H = \frac{4A_c}{P} = \frac{2wh}{w+h}",
        symbols=[
            ("D_H", "Hydraulic diameter", "m"),
            ("A_c", "Channel cross-sectional area", "m²"),
            ("P", "Wetted perimeter", "m"),
            ("w", "Channel width", "m"),
            ("h", "Channel height", "m"),
        ],
        intermediate=[
            ("Cross-section", f"{w:.5f} × {h:.5f}", f"{w*h:.9f} m²"),
            ("Perimeter", f"2({w:.5f} + {h:.5f})", f"{2*(w+h):.5f} m"),
        ],
    )


def channel_velocity(Q_flow_lpm: float, n_channels: int,
                     w_mm: float, h_mm: float) -> Step:
    """Mean velocity in a single channel from total volumetric flow."""
    Q_m3s = Q_flow_lpm / 60000.0
    A_one = (w_mm / 1000.0) * (h_mm / 1000.0)
    A_tot = A_one * n_channels
    val = Q_m3s / A_tot
    return Step(
        name="Channel velocity",
        symbol="u",
        formula="u = Q̇ / (N × w × h)",
        substitution=f"= {Q_m3s:.6f} m³/s / ({n_channels} × {A_one:.8f} m²)",
        value=val,
        unit="m/s",
        note="Assumes uniform distribution across channels — verify in CFD, "
             "since maldistribution is the most common cold-plate failure.",
        latex=r"u = \frac{\dot{V}}{N \cdot w \cdot h}",
        symbols=[
            ("u", "Mean velocity in one channel", "m/s"),
            ("V̇", "Total volumetric flow rate", "m³/s"),
            ("N", "Number of parallel channels", "—"),
            ("w, h", "Channel width and height", "m"),
        ],
        intermediate=[
            ("Convert flow", f"{Q_flow_lpm} L/min ÷ 60000", f"{Q_m3s:.7f} m³/s"),
            ("Area, one channel", f"{w_mm/1000:.5f} × {h_mm/1000:.5f}", f"{A_one:.9f} m²"),
            ("Total flow area", f"{A_one:.9f} × {n_channels}", f"{A_tot:.8f} m²"),
        ],
    )


def mass_flow(Q_flow_lpm: float, rho: float) -> Step:
    """Convert volumetric flow to mass flow."""
    Q_m3s = Q_flow_lpm / 60000.0
    val = Q_m3s * rho
    return Step(
        name="Mass flow rate",
        symbol="\u1e41",
        formula="\u1e41 = V\u0307 \u00d7 \u03c1",
        substitution=f"= {Q_m3s:.7f} m\u00b3/s \u00d7 {rho} kg/m\u00b3",
        value=val,
        unit="kg/s",
        note="Used for the caloric resistance and for the coolant "
             "temperature rise. This is the number to enter as a mass "
             "flow inlet in CFD.",
        latex=r"\dot{m} = \dot{V} \cdot \rho",
        symbols=[
            ("\u1e41", "Mass flow rate", "kg/s"),
            ("V\u0307", "Volumetric flow rate", "m\u00b3/s"),
            ("\u03c1", "Fluid density", "kg/m\u00b3"),
        ],
        intermediate=[
            ("Convert flow", f"{Q_flow_lpm} L/min \u00f7 60000",
             f"{Q_m3s:.7f} m\u00b3/s"),
        ],
    )


def coolant_temp_rise(Q: float, m_dot: float, cp: float) -> Step:
    """Bulk coolant temperature rise across the plate."""
    val = Q / (m_dot * cp) if m_dot > 0 else float("inf")
    return Step(
        name="Coolant temperature rise",
        symbol="\u0394T_coolant",
        formula="\u0394T = Q / (\u1e41 \u00b7 c_p)",
        substitution=f"= {Q} / ({m_dot:.5f} \u00d7 {cp})",
        value=val,
        unit="\u00b0C",
        note="How much the coolant warms between inlet and outlet. "
             "Deployment guidance for high-power accelerators typically "
             "targets under 10 \u00b0C.",
        latex=r"\Delta T = \frac{Q}{\dot{m} \, c_p}",
        symbols=[
            ("\u0394T", "Coolant temperature rise", "\u00b0C"),
            ("Q", "Heat absorbed", "W"),
            ("\u1e41", "Mass flow rate", "kg/s"),
            ("c_p", "Specific heat capacity", "J/kg\u00b7K"),
        ],
    )


def reynolds(fluid: Fluid, u: float, D_H: float) -> Step:
    """Re = rho*u*D_H/mu."""
    val = fluid.rho * u * D_H / fluid.mu
    if val < 2300:
        regime = "LAMINAR — no turbulence model needed in CFD"
    elif val < 4000:
        regime = "TRANSITION — avoid this regime; results are unreliable"
    else:
        regime = "TURBULENT — use SST k-ω with y+ ≈ 1"
    return Step(
        name="Reynolds number",
        symbol="Re",
        formula="Re = ρ·u·D_H / μ",
        substitution=f"= {fluid.rho} × {u:.3f} × {D_H:.6f} / {fluid.mu}",
        value=val,
        unit="—",
        note=regime,
        latex=r"Re = \frac{\rho \, u \, D_H}{\mu}",
        symbols=[
            ("Re", "Reynolds number — ratio of inertial to viscous forces", "—"),
            ("ρ", "Fluid density", "kg/m³"),
            ("u", "Mean velocity", "m/s"),
            ("D_H", "Hydraulic diameter", "m"),
            ("μ", "Dynamic viscosity", "Pa·s"),
        ],
        intermediate=[
            ("Numerator", f"{fluid.rho} × {u:.4f} × {D_H:.6f}",
             f"{fluid.rho*u*D_H:.6f}"),
            ("Divide by μ", f"÷ {fluid.mu}", f"{val:.1f}"),
        ],
    )


# Shah & London, fully developed laminar flow in rectangular ducts.
# Source: Shah, R.K. & London, A.L., Laminar Flow Forced Convection
# in Ducts (1978). Verify against the original before publication.
NU_RECT_TABLE = {
    # aspect ratio : (uniform Ts, uniform q")
    1.00: (2.98, 3.61),
    1.43: (3.08, 3.73),
    2.00: (3.39, 4.12),
    3.00: (3.96, 4.79),
    4.00: (4.44, 5.33),
    8.00: (5.60, 6.49),
}
NU_PARALLEL_PLATE = (7.54, 8.23)          # both walls heated
NU_PARALLEL_ONE_SIDE = (4.86, 5.39)       # one wall heated, one insulated


def nusselt_laminar_rect(aspect_ratio: float, bc: str = "q",
                         one_side_heated: bool = False) -> Step:
    """
    Interpolate Nu from the Shah & London table.

    bc: 'q' for uniform heat flux, 'T' for uniform wall temperature.
    one_side_heated: use the insulated-cover case, which is closer to a
    cold plate heated only from its base.
    """
    idx = 1 if bc == "q" else 0
    label = "uniform q″" if bc == "q" else "uniform Ts"

    if one_side_heated:
        val = NU_PARALLEL_ONE_SIDE[idx]
        return Step(
            name="Nusselt number (laminar)",
            symbol="Nu",
            formula="Shah & London — parallel plate, one side heated",
            substitution=f"AR → ∞, one wall insulated, {label}",
            value=val,
            unit="—",
            note="Base-heated cold plate with insulated cover. Often the "
                 "most representative case for a real cold plate.",
            latex=r"Nu = \text{const (Shah \& London, one side heated)}",
            symbols=[
                ("Nu", "Nusselt number, fully developed laminar", "—"),
                ("AR", "Channel aspect ratio, height ÷ width", "—"),
            ],
        )

    ars = sorted(NU_RECT_TABLE.keys())
    if aspect_ratio <= ars[0]:
        val = NU_RECT_TABLE[ars[0]][idx]
        note = f"AR clamped to {ars[0]} (table lower bound)."
    elif aspect_ratio >= ars[-1]:
        lo_v = NU_RECT_TABLE[ars[-1]][idx]
        hi_v = NU_PARALLEL_PLATE[idx]
        # interpolate between AR=8 and the parallel-plate limit
        frac = min((aspect_ratio - 8.0) / 12.0, 1.0)
        val = lo_v + frac * (hi_v - lo_v)
        note = (f"AR {aspect_ratio:.1f} is above the tabulated range; "
                f"interpolated toward the parallel-plate limit "
                f"({hi_v}). Treat as approximate.")
    else:
        lo = max(a for a in ars if a <= aspect_ratio)
        hi = min(a for a in ars if a >= aspect_ratio)
        if lo == hi:
            val = NU_RECT_TABLE[lo][idx]
            note = "Exact table value."
        else:
            f = (aspect_ratio - lo) / (hi - lo)
            val = NU_RECT_TABLE[lo][idx] + f * (
                NU_RECT_TABLE[hi][idx] - NU_RECT_TABLE[lo][idx])
            note = f"Linear interpolation between AR {lo} and {hi}."

    return Step(
        name="Nusselt number (laminar)",
        symbol="Nu",
        formula="Shah & London table, rectangular duct",
        substitution=f"AR = {aspect_ratio:.2f}, {label}",
        value=val,
        unit="—",
        note=note,
        latex=(r"f = \frac{64}{Re}" if Re < 2300
               else r"f = \left(0.79 \ln Re - 1.64\right)^{-2}"),
        symbols=[
            ("f", "Darcy friction factor", "—"),
            ("Re", "Reynolds number", "—"),
        ],
    )


def nusselt_turbulent(Re: float, Pr: float, heating: bool = True) -> Step:
    """Dittus-Boelter correlation."""
    n = 0.4 if heating else 0.3
    val = 0.023 * Re ** 0.8 * Pr ** n
    return Step(
        name="Nusselt number (turbulent)",
        symbol="Nu",
        formula=f"Nu = 0.023 · Re^0.8 · Pr^{n}",
        substitution=f"= 0.023 × {Re:.0f}^0.8 × {Pr:.2f}^{n}",
        value=val,
        unit="—",
        note="Dittus-Boelter. Valid for Re > 10⁴, 0.6 < Pr < 160, L/D > 10.",
        latex=r"Nu = 0.023 \, Re^{0.8} \, Pr^{n}",
        symbols=[
            ("Nu", "Nusselt number", "—"),
            ("Re", "Reynolds number", "—"),
            ("Pr", "Prandtl number", "—"),
            ("n", "0.4 for heating, 0.3 for cooling", "—"),
        ],
        intermediate=[
            ("Re^0.8", f"{Re:.0f}^0.8", f"{Re**0.8:.2f}"),
            (f"Pr^{n}", f"{Pr:.2f}^{n}", f"{Pr**n:.4f}"),
        ],
    )


def conv_coefficient(Nu: float, k_fluid: float, D_H: float) -> Step:
    """h = Nu*k/D_H."""
    val = Nu * k_fluid / D_H
    return Step(
        name="Convection coefficient",
        symbol="h",
        formula="h = Nu · k_fluid / D_H",
        substitution=f"= {Nu:.2f} × {k_fluid} / {D_H:.6f}",
        value=val,
        unit="W/m²·K",
        note="The single number that determines how well the coolant "
             "removes heat from the wall.",
        latex=r"h = \frac{Nu \cdot k_{fluid}}{D_H}",
        symbols=[
            ("h", "Convection heat transfer coefficient", "W/m²·K"),
            ("Nu", "Nusselt number", "—"),
            ("k_fluid", "Fluid thermal conductivity", "W/m·K"),
            ("D_H", "Hydraulic diameter", "m"),
        ],
    )


def fin_efficiency(h: float, k_fin: float, t_mm: float, H_mm: float) -> Step:
    """eta = tanh(mH)/mH for a straight fin with adiabatic tip."""
    t, H = t_mm / 1000.0, H_mm / 1000.0
    m = math.sqrt(2 * h / (k_fin * t))
    mH = m * H
    val = math.tanh(mH) / mH
    return Step(
        name="Fin efficiency",
        symbol="η_fin",
        formula="m = √(2h/(k·t));  η = tanh(mH)/(mH)",
        substitution=f"m = {m:.1f} 1/m, mH = {mH:.3f}",
        value=val,
        unit="—",
        note="Below ~0.6, the fins are too tall or too thin — the tip is "
             "near fluid temperature and contributing little.",
        latex=r"m = \sqrt{\frac{2h}{k_{fin} t}}, \qquad "
              r"\eta_{fin} = \frac{\tanh(mH)}{mH}",
        symbols=[
            ("η_fin", "Fin efficiency", "—"),
            ("m", "Fin parameter", "1/m"),
            ("h", "Convection coefficient", "W/m²·K"),
            ("k_fin", "Fin material thermal conductivity", "W/m·K"),
            ("t", "Fin thickness", "m"),
            ("H", "Fin height", "m"),
        ],
        intermediate=[
            ("Fin parameter m", f"√(2×{h:.1f} / ({k_fin}×{t:.5f}))", f"{m:.2f} 1/m"),
            ("Dimensionless mH", f"{m:.2f} × {H:.4f}", f"{mH:.4f}"),
            ("tanh(mH)", f"tanh({mH:.4f})", f"{math.tanh(mH):.4f}"),
        ],
    )


def effective_area(n_channels: int, H_mm: float, L_mm: float,
                   eta: float) -> Step:
    """Fin surface area weighted by efficiency."""
    H, L = H_mm / 1000.0, L_mm / 1000.0
    A_geo = n_channels * 2 * H * L
    val = eta * A_geo
    return Step(
        name="Effective heat transfer area",
        symbol="A_eff",
        formula="A_eff = η_fin × (N × 2 × H × L)",
        substitution=f"= {eta:.3f} × ({n_channels} × 2 × {H:.4f} × {L:.4f})",
        value=val,
        unit="m²",
        note=f"Geometric area {A_geo:.4f} m², derated by fin efficiency.",
        latex=r"A_{eff} = \eta_{fin} \cdot (N \cdot 2 \cdot H \cdot L)",
        symbols=[
            ("A_eff", "Effective heat transfer area", "m²"),
            ("η_fin", "Fin efficiency", "—"),
            ("N", "Number of channels", "—"),
            ("H", "Fin height", "m"),
            ("L", "Flow length", "m"),
        ],
        intermediate=[
            ("Area per fin (2 sides)", f"2 × {H:.4f} × {L:.4f}", f"{2*H*L:.6f} m²"),
            ("Geometric total", f"× {n_channels}", f"{A_geo:.5f} m²"),
            ("Derate by efficiency", f"× {eta:.4f}", f"{val:.5f} m²"),
        ],
    )


def convective_resistance(h: float, A_eff: float) -> Step:
    """R_conv = 1/(h*A_eff)."""
    val = 1.0 / (h * A_eff)
    return Step(
        name="Convective resistance",
        symbol="R_conv",
        formula="R_conv = 1 / (h × A_eff)",
        substitution=f"= 1 / ({h:.1f} × {A_eff:.4f})",
        value=val,
        unit="°C/W",
        note="Surface-to-fluid resistance.",
        latex=r"R_{conv} = \frac{1}{h \cdot A_{eff}}",
        symbols=[
            ("R_conv", "Convective resistance", "°C/W"),
            ("h", "Convection coefficient", "W/m²·K"),
            ("A_eff", "Effective heat transfer area", "m²"),
        ],
    )


def caloric_resistance(m_dot: float, cp: float) -> Step:
    """
    Coolant temperature rise contribution. The outlet end of the plate
    cools against warmer fluid than the inlet end.
    """
    val = 1.0 / (2 * m_dot * cp)
    return Step(
        name="Caloric resistance",
        symbol="R_cal",
        formula="R_cal = 1 / (2 · ṁ · cp)",
        substitution=f"= 1 / (2 × {m_dot:.4f} × {cp})",
        value=val,
        unit="°C/W",
        note="Factor of 2 approximates using mean coolant temperature. "
             "This is why raising flow rate helps even when h is adequate.",
        latex=r"R_{cal} = \frac{1}{2 \, \dot{m} \, c_p}",
        symbols=[
            ("R_cal", "Caloric resistance (coolant heating)", "°C/W"),
            ("ṁ", "Mass flow rate", "kg/s"),
            ("c_p", "Specific heat capacity", "J/kg·K"),
        ],
    )


# ----------------------------------------------------------------------
# Pressure drop
# ----------------------------------------------------------------------

def friction_factor(Re: float) -> Step:
    """Darcy friction factor."""
    if Re < 2300:
        val = 64.0 / Re
        formula = "f = 64 / Re"
        sub = f"= 64 / {Re:.0f}"
        note = "Laminar."
    else:
        val = (0.79 * math.log(Re) - 1.64) ** -2
        formula = "f = (0.79·ln(Re) − 1.64)⁻²"
        sub = f"= (0.79·ln({Re:.0f}) − 1.64)⁻²"
        note = "Turbulent (Petukhov), smooth wall."
    return Step(
        name="Friction factor",
        symbol="f",
        formula=formula,
        substitution=sub,
        value=val,
        unit="—",
        note=note,
    )


def pressure_drop(f: float, L_mm: float, D_H: float,
                  rho: float, u: float) -> Step:
    """Darcy-Weisbach straight-channel pressure drop."""
    L = L_mm / 1000.0
    val = f * (L / D_H) * (rho * u ** 2 / 2)
    return Step(
        name="Pressure drop",
        symbol="ΔP",
        formula="ΔP = f · (L/D_H) · (ρu²/2)",
        substitution=f"= {f:.4f} × ({L:.4f}/{D_H:.6f}) × ({rho}×{u:.3f}²/2)",
        value=val,
        unit="Pa",
        note="Straight-channel friction only. Minor losses from bends, "
             "inlet, and outlet are not included in this version.",
        latex=r"\Delta P = f \cdot \frac{L}{D_H} \cdot \frac{\rho u^2}{2}",
        symbols=[
            ("ΔP", "Pressure drop across the channel", "Pa"),
            ("f", "Darcy friction factor", "—"),
            ("L", "Channel length", "m"),
            ("D_H", "Hydraulic diameter", "m"),
            ("ρ", "Fluid density", "kg/m³"),
            ("u", "Mean velocity", "m/s"),
        ],
        intermediate=[
            ("Length ratio", f"{L:.4f} / {D_H:.6f}", f"{L/D_H:.1f}"),
            ("Dynamic pressure", f"{rho} × {u:.4f}² / 2", f"{rho*u**2/2:.2f} Pa"),
        ],
    )


def pumping_power(dP: float, Q_flow_lpm: float, eta_pump: float = 0.6) -> Step:
    """P_pump = dP*Q/eta."""
    Q_m3s = Q_flow_lpm / 60000.0
    val = dP * Q_m3s / eta_pump
    return Step(
        name="Pumping power",
        symbol="P_pump",
        formula="P_pump = ΔP · Q̇ / η_pump",
        substitution=f"= {dP:.1f} × {Q_m3s:.6f} / {eta_pump}",
        value=val,
        unit="W",
        note="The cost side of the heat-transfer trade-off.",
        latex=r"P_{pump} = \frac{\Delta P \cdot \dot{V}}{\eta_{pump}}",
        symbols=[
            ("P_pump", "Pumping power required", "W"),
            ("ΔP", "Pressure drop", "Pa"),
            ("V̇", "Volumetric flow rate", "m³/s"),
            ("η_pump", "Pump efficiency", "—"),
        ],
    )


def hydrothermal_factor(Nu: float, Nu0: float, f: float, f0: float) -> Step:
    """eta = (Nu/Nu0)/(f/f0)^(1/3)."""
    val = (Nu / Nu0) / ((f / f0) ** (1.0 / 3.0))
    verdict = ("Enhancement earns its pumping penalty."
               if val > 1 else
               "Enhancement costs more than it delivers.")
    return Step(
        name="Hydrothermal performance factor",
        symbol="η",
        formula="η = (Nu/Nu₀) / (f/f₀)^(1/3)",
        substitution=f"= ({Nu:.2f}/{Nu0:.2f}) / ({f:.4f}/{f0:.4f})^(1/3)",
        value=val,
        unit="—",
        note=verdict,
        latex=r"\eta = \frac{Nu/Nu_0}{(f/f_0)^{1/3}}",
        symbols=[
            ("η", "Hydrothermal performance factor", "—"),
            ("Nu, Nu₀", "Nusselt number, enhanced and baseline", "—"),
            ("f, f₀", "Friction factor, enhanced and baseline", "—"),
        ],
    )


# ----------------------------------------------------------------------
# STAGE 5 — CFD handoff
# ----------------------------------------------------------------------

def skin_friction(Re: float) -> float:
    """Turbulent flat-plate skin friction coefficient."""
    return 0.058 * Re ** -0.2


def first_cell_height(fluid: Fluid, u: float, Re: float,
                      y_plus_target: float = 1.0) -> Step:
    """
    First cell height for a target y+. Returns the full CELL HEIGHT,
    which is twice the centroid distance.
    """
    Cf = skin_friction(Re)
    tau_w = Cf * 0.5 * fluid.rho * u ** 2
    u_tau = math.sqrt(tau_w / fluid.rho)
    y_centroid = y_plus_target * fluid.mu / (fluid.rho * u_tau)
    val = 2 * y_centroid
    return Step(
        name=f"First cell height (y+ = {y_plus_target})",
        symbol="Δy₁",
        formula="Cf = 0.058·Re⁻⁰·²;  τ_w = Cf·½ρu²;  u_τ = √(τ_w/ρ);  "
                "y = y⁺μ/(ρu_τ);  Δy₁ = 2y",
        substitution=f"Cf = {Cf:.5f}, τ_w = {tau_w:.2f} Pa, "
                     f"u_τ = {u_tau:.4f} m/s, y = {y_centroid*1e6:.2f} μm",
        value=val * 1e6,
        unit="μm",
        note="Doubled because y+ is evaluated at the cell centroid. "
             "Verify actual y+ on heated walls after solving — the "
             "pre-mesh estimate uses a correlation for wall shear.",
        latex=(r"C_f = 0.058 Re^{-0.2} \quad "
               r"\tau_w = C_f \tfrac{1}{2}\rho u^2 \quad "
               r"u_\tau = \sqrt{\tfrac{\tau_w}{\rho}} \quad "
               r"y = \frac{y^+ \mu}{\rho u_\tau} \quad "
               r"\Delta y_1 = 2y"),
        symbols=[
            ("Δy₁", "First cell height", "m"),
            ("C_f", "Skin friction coefficient", "—"),
            ("τ_w", "Wall shear stress", "Pa"),
            ("u_τ", "Friction velocity", "m/s"),
            ("y⁺", "Target dimensionless wall distance", "—"),
            ("y", "Distance to first cell centroid", "m"),
        ],
        intermediate=[
            ("Skin friction", f"0.058 × {Re:.0f}^-0.2", f"{Cf:.6f}"),
            ("Wall shear", f"{Cf:.6f} × 0.5 × {fluid.rho} × {u:.4f}²",
             f"{tau_w:.3f} Pa"),
            ("Friction velocity", f"√({tau_w:.3f} / {fluid.rho})",
             f"{u_tau:.5f} m/s"),
            ("Centroid distance", f"{y_plus_target} × {fluid.mu} / "
             f"({fluid.rho} × {u_tau:.5f})", f"{y_centroid*1e6:.3f} μm"),
            ("Cell height", f"2 × {y_centroid*1e6:.3f}",
             f"{val*1e6:.3f} μm"),
        ],
    )

"""
data.py — Reference property data and screening criteria.

All values are engineering estimates suitable for first-pass design.
Verify against manufacturer datasheets before committing to hardware.
"""

from .core import Fluid


# ----------------------------------------------------------------------
# Coolants (properties at a representative working temperature)
# ----------------------------------------------------------------------

FLUIDS = {
    "water_40C": Fluid("Water @ 40 °C", rho=992.2, mu=6.53e-4, k=0.631, cp=4179),
    "water_25C": Fluid("Water @ 25 °C", rho=997.0, mu=8.90e-4, k=0.607, cp=4180),
    "water_50C": Fluid("Water @ 50 °C", rho=988.0, mu=5.47e-4, k=0.644, cp=4181),
    "eg25_40C":  Fluid("25% ethylene glycol @ 40 °C",
                       rho=1030.0, mu=1.10e-3, k=0.500, cp=3800),
    "air_50C":   Fluid("Air @ 50 °C", rho=1.093, mu=1.96e-5, k=0.0283, cp=1007),
    "air_35C":   Fluid("Air @ 35 °C", rho=1.146, mu=1.89e-5, k=0.0268, cp=1006),
}


# ----------------------------------------------------------------------
# Thermal interface materials
#
# R_contact is an AREA-SPECIFIC contact resistance in cm2.K/W, applied
# at EACH interface.
#
# The value depends on the ATTACH METHOD, not just the material:
#
#   Pressed interface (paste, pad, graphite)
#       Two nominally flat surfaces held together by clamping force.
#       Air remains trapped in the surface roughness, and that trapped
#       air is what creates the contact resistance. Values here are
#       meaningful and can rival or exceed the bulk term.
#
#   Wetted interface (liquid metal)
#       The material wets both surfaces, displacing most trapped air,
#       but no metallurgical bond forms. Contact resistance is much
#       lower than a pressed joint but not negligible.
#
#   Metallurgical bond (solder)
#       The material melts and bonds to both surfaces. There is no
#       trapped air to displace, so contact resistance is small and
#       should NOT dominate R_cs. Treating a reflowed solder joint like
#       a pressed interface overstates the interface term substantially.
#
# ESTIMATE — see DATA_GAPS.md section 1.1. These remain engineering
# estimates rather than vendor-measured values, and real figures depend
# on surface finish, flatness, mounting pressure, and void fraction.
# ----------------------------------------------------------------------

TIM_LIBRARY = {
    "paste": {
        "name": "Thermal paste",
        "k": 8.0,
        "typical_BLT_mm": 0.05,
        "R_contact": 0.10,
        "attach": "pressed",
        "note": "Standard consumer choice. Degrades via pump-out over "
                "thermal cycles — check end-of-life margin.",
    },
    "paste_premium": {
        "name": "High-performance paste",
        "k": 12.5,
        "typical_BLT_mm": 0.04,
        "R_contact": 0.08,
        "attach": "pressed",
        "note": "Better filler loading. Same pump-out concern.",
    },
    "pad": {
        "name": "Thermal pad",
        "k": 5.0,
        "typical_BLT_mm": 0.25,
        "R_contact": 0.15,
        "attach": "pressed",
        "note": "Thick bond line dominates. Chosen for compliance and "
                "ease of assembly, not performance.",
    },
    "liquid_metal": {
        "name": "Liquid metal",
        "k": 73.0,
        "typical_BLT_mm": 0.02,
        "R_contact": 0.005,
        "attach": "wetted",
        "note": "Wets both surfaces so little air remains trapped, but no "
                "metallurgical bond forms. Electrically conductive — "
                "shorting risk if it migrates. Not compatible with bare "
                "aluminium.",
    },
    "solder": {
        "name": "Solder TIM (sTIM)",
        "k": 55.0,
        "typical_BLT_mm": 0.08,
        "R_contact": 0.001,
        "attach": "metallurgical",
        "note": "Metallurgical bond, excellent and stable. Requires "
                "reflow — not field-replaceable. Because the joint is "
                "bonded rather than pressed, the contact term is small "
                "and the bulk conduction through the layer dominates.",
    },
    "graphite": {
        "name": "Graphite sheet",
        "k": 15.0,
        "typical_BLT_mm": 0.10,
        "R_contact": 0.12,
        "attach": "pressed",
        "note": "Highly anisotropic; in-plane conductivity is far higher "
                "than through-plane. Stable over life.",
    },
}


# ----------------------------------------------------------------------
# Fin / plate materials
# ----------------------------------------------------------------------

SOLIDS = {
    "copper":    {"name": "Copper",    "k": 385.0},
    "aluminium": {"name": "Aluminium", "k": 205.0},
    "al_6063":   {"name": "Al 6063",   "k": 201.0},
    "graphite":  {"name": "Pyrolytic graphite", "k": 700.0},
}


# ----------------------------------------------------------------------
# Cooling method screening
#
# Heat flux is the fast screen. The rigorous gate is the backward
# R_sa,allowable calculation — these bands only indicate a likely
# direction before geometry exists.
#
# REVIEWED — bands cross-checked against industry practice, but not
# citable to a published source. See DATA_GAPS.md section 2.4.
# ----------------------------------------------------------------------

HEAT_FLUX_BANDS = [
    (20,    "AIR_LIKELY",
     "Air very likely works. Standard extruded or skived aluminium/copper "
     "heat sinks handle this comfortably."),
    (50,    "AIR_POSSIBLE",
     "High-performance air zone. Achievable with vapour chamber, heat pipes, "
     "dense copper fins, and higher fan speed. Footprint and acoustics "
     "become the binding constraints."),
    (100,   "LIQUID_INDICATED",
     "Liquid strongly indicated. Large dual-tower vapour-chamber air coolers "
     "can technically reach the lower end of this band, but only with "
     "extreme size and acoustic trade-offs."),
    (float("inf"), "LIQUID_REQUIRED",
     "Liquid required. Air hits a physical wall here due to its low "
     "volumetric heat capacity. Single-phase cold plate or two-phase."),
]


def screen_by_heat_flux(q_flux: float):
    """Return (code, description) for a heat flux in W/cm2."""
    for limit, code, desc in HEAT_FLUX_BANDS:
        if q_flux < limit:
            return code, desc
    return HEAT_FLUX_BANDS[-1][1], HEAT_FLUX_BANDS[-1][2]


# ----------------------------------------------------------------------
# Volumetric resistance for air heat sinks
#
# Used to estimate the heat sink VOLUME required to achieve a target
# R_sa before any geometry exists — this closes the chicken-and-egg
# loop in method selection.
#
# ESTIMATE — see DATA_GAPS.md section 1.4. Range reflects natural
# convection (poor) through to well-designed forced convection (good).
# The concept is standard practice; these specific figures are
# unverified. They decide the air-versus-liquid recommendation.
# ----------------------------------------------------------------------

VOLUMETRIC_RESISTANCE = {
    "natural":        {"value": 80.0, "label": "Natural convection"},
    "forced_low":     {"value": 30.0, "label": "Forced air, low speed / quiet"},
    "forced_typical": {"value": 20.0, "label": "Forced air, typical"},
    "forced_high":    {"value": 12.0, "label": "Forced air, high speed / dense fin"},
}


def required_heatsink_volume(R_sa_target: float, regime: str = "forced_typical"):
    """
    Estimate required heat sink volume in cm3 from the volumetric
    resistance figure of merit:  Volume = R_v / R_sa
    """
    R_v = VOLUMETRIC_RESISTANCE[regime]["value"]
    return R_v / R_sa_target if R_sa_target > 0 else float("inf")


# ----------------------------------------------------------------------
# ASHRAE liquid cooling classes
# ----------------------------------------------------------------------

ASHRAE_CLASSES = {
    "W17": (17, "Requires chillers. Legacy; condensation risk if room "
                "dew point is not controlled."),
    "W27": (27, "Mild chilling needed in most climates."),
    "W32": (32, "Cooling tower feasible in most climates."),
    "W40": (40, "Dry cooler / free cooling. Above typical room dew point — "
                "no condensation risk by design."),
    "W45": (45, "Full free cooling, suitable for hot climates."),
}

"""
guidance.py — Educational content.

Every parameter the user enters, and every concept the tool applies, is
explained here: what it is, why it matters, how it enters the
calculation, and what a reasonable range looks like.

Kept separate from the workflow so the text can be edited without
touching the logic, and so the same content can be reused in the HTML
report.
"""

from dataclasses import dataclass, field


@dataclass
class Guide:
    """Explanation attached to one input or concept."""
    title: str
    what: str                       # what the quantity is
    why: str                        # why it matters to the design
    how: str = ""                   # how it enters the calculation
    ranges: list = field(default_factory=list)   # [(range, meaning)]
    warning: str = ""               # common mistake to avoid


# ======================================================================
# STAGE 0 — Problem definition
# ======================================================================

POWER = Guide(
    title="Total power to dissipate (Q)",
    what="The heat the cooling solution must remove, in watts. Usually "
         "the TDP from the datasheet, or the package power under the "
         "workload you are designing for.",
    why="Everything scales with this. It sets the temperature rise across "
        "every thermal resistance in the chain, and it decides whether air "
        "cooling is viable at all.",
    how="Appears directly in ΔT = Q × R, and in the heat flux q″ = Q / A_die "
        "that screens the cooling method.",
    ranges=[
        ("50 – 150 W", "Desktop CPU, mobile GPU"),
        ("200 – 450 W", "Gaming GPU — air cooling still viable"),
        ("500 – 800 W", "AI accelerator — liquid cooling territory"),
        ("1000 W +", "Next-generation accelerator — liquid mandatory"),
    ],
    warning="TDP is not the same as peak power. Some parts draw well above "
            "TDP in bursts. If your workload has sustained peaks, design to "
            "the peak, not the nameplate.",
)

TJ_MAX = Guide(
    title="Maximum junction temperature (Tj_max)",
    what="The silicon temperature limit from the datasheet. Above this the "
         "part throttles, and well above it the part degrades.",
    why="This is your ceiling. The entire thermal budget is the difference "
        "between this and the coolant inlet temperature. Ten degrees here "
        "is worth far less than ten degrees at the inlet, because the "
        "chip vendor sets it and you cannot negotiate it.",
    how="ΔT_budget = Tj_max − T_in. That budget divided by power gives the "
        "maximum allowable total thermal resistance.",
    ranges=[
        ("85 – 95 °C", "Conservative — typical AI accelerator spec"),
        ("95 – 105 °C", "Standard for most silicon"),
        ("105 – 110 °C", "Aggressive — consumer GPUs often allow this"),
    ],
    warning="Datasheet Tj_max is usually the HOT SPOT limit, not the average "
            "die temperature. If your simulation applies a uniform heat flux "
            "you will compute an average and pass on paper while the real "
            "peak fails. Apply a realistic power map.",
)

T_IN = Guide(
    title="Coolant or ambient inlet temperature (T_in)",
    what="The temperature of the fluid arriving at the cold plate, or the "
         "ambient air for an air-cooled design. Enter a NUMBER in °C — the "
         "fluid type is selected separately.",
    why="Your starting point, and the strongest lever you actually control. "
        "Every degree here is a degree of budget. But lowering it has a "
        "cost: below the room dew point you get condensation on cold plate "
        "and tubing exteriors, and mechanical chilling destroys your PUE.",
    how="ΔT_budget = Tj_max − T_in, and Tj = T_in + Q × R_total.",
    ranges=[
        ("15 – 25 °C", "Chilled water. Condensation risk, poor PUE."),
        ("32 °C (W32)", "Cooling tower. Feasible in most climates."),
        ("40 °C (W40)", "Dry cooler, free cooling. Above room dew point — "
                        "no condensation by design. Industry direction."),
        ("45 °C (W45)", "Full free cooling, hot climates."),
    ],
    warning="Warmer is usually better for the facility even though it costs "
            "you thermal budget. W40 eliminates condensation risk and "
            "removes the chiller, which can move a data centre from PUE 1.5 "
            "to near 1.1.",
)

A_DIE = Guide(
    title="Die area (A_die)",
    what="The silicon area generating the heat. From the package drawing or "
         "the chip vendor.",
    why="Concentration, not total power, sets the difficulty. A 750 W chip "
        "on a large die is manageable; the same power on a small die can "
        "exceed 100 W/cm² — higher than the surface of the sun — and no "
        "amount of fin area fixes that without spreading first.",
    how="q″ = Q / A_die gives heat flux, which screens the cooling method. "
        "It also sets the fin footprint through the 45° spreading rule.",
    ranges=[
        ("100 – 300 mm²", "Desktop CPU"),
        ("300 – 600 mm²", "Gaming GPU die"),
        ("600 – 900 mm²", "Large monolithic or chiplet accelerator"),
    ],
)

FOOTPRINT = Guide(
    title="Available cooling footprint",
    what="The plan area available for the cold plate or heat sink base, "
         "limited by the package, the socket keep-out, and neighbouring "
         "components.",
    why="Sets the maximum number of channels you can fit, and therefore the "
        "ceiling on heat transfer area. It is also the constraint that "
        "usually decides whether air cooling is physically possible.",
    how="Channel count N = plate_width / (w + t). Also used to estimate "
        "whether an air heat sink of the required volume would fit.",
    ranges=[
        ("2000 – 4000 mm²", "Tight — mobile or dense server"),
        ("4000 – 8000 mm²", "Typical accelerator module"),
        ("> 10000 mm²", "Generous — desktop or workstation"),
    ],
)

RJC = Guide(
    title="Junction-to-case resistance (Rjc)",
    what="The thermal resistance from the silicon junction to the top of "
         "the package, measured by the chip vendor.",
    why="This is a constraint, not a lever — you cannot change it as a "
        "cooling engineer. But it is often the largest single term, and "
        "reducing it (direct-die cooling, solder TIM1, thinner die) is the "
        "most powerful thing that can be done when a design will not close. "
        "That conversation is with the silicon team, not the mechanical "
        "team.",
    how="R_available = (Tj_max − T_in)/Q − Rjc. It is subtracted from your "
        "budget before you get to design anything.",
    ranges=[
        ("0.005 – 0.015 °C/W", "Large die, solder TIM1, direct-die"),
        ("0.015 – 0.030 °C/W", "Typical high-power package"),
        ("0.030 – 0.060 °C/W", "Small die or polymer TIM1 under an IHS"),
    ],
    warning="Check whether the datasheet quotes true Rjc or Ψ-JT. Ψ-JT is a "
            "characterisation parameter measured on a standard board where "
            "heat leaves by many paths — it is numerically much smaller and "
            "NOT interchangeable. Using Ψ-JT here makes your prediction "
            "optimistically wrong.",
)

ARCHITECTURE = Guide(
    title="Die architecture",
    what="Whether the package is a single monolithic die, or several "
         "chiplets integrated together.",
    why="It changes where the heat actually is. A monolithic die is one "
        "heat source. A chiplet package has a high-power compute region "
        "and lower-power memory around it, each with its own junction "
        "limit. Averaging them into one heat flux hides the hot spot and "
        "hides the memory constraint.",
    how="Determines how the package is decomposed into thermal zones, "
        "and whether the cold plate needs one channel geometry or two.",
    ranges=[
        ("Monolithic", "Single die — desktop CPU, gaming GPU"),
        ("Chiplet", "Multiple dies — MI300X, EPYC, modern accelerators"),
    ],
)

STACKING = Guide(
    title="Are compute dies stacked on the I/O dies?",
    what="Whether the compute chiplets sit ON TOP of the I/O dies using "
         "3D bonding, or beside them on the interposer.",
    why="This is the single easiest thing to get wrong. If they are "
        "stacked, their plan areas OVERLAP — the footprint is set by the "
        "lower layer alone, not by the sum. Adding them together doubles "
        "the apparent area and halves the apparent heat flux, which makes "
        "a hard problem look easy.",
    how="Stacked:      centre plan area = I/O die area\n"
        "Not stacked:  centre plan area = compute area + I/O area",
    ranges=[
        ("Stacked", "TSMC SoIC, hybrid bonding — MI300X"),
        ("Side by side", "2.5D interposer only"),
    ],
    warning="Total active silicon area is not the same as plan area. "
            "MI300X quotes 1017 mm2 of active silicon, but the compute "
            "core occupies about 1480 mm2 of package footprint because "
            "the compute dies are stacked on larger I/O dies with "
            "structural silicon filling the gaps.",
)

POWER_SPLIT = Guide(
    title="Power split between compute and memory",
    what="What fraction of total package power is dissipated in the "
         "compute dies versus the memory stacks.",
    why="Memory draws far less power than compute but has a lower "
        "temperature limit, so the two need to be tracked separately. "
        "Getting the split roughly right matters more than getting it "
        "exactly right — the compute region will dominate either way.",
    how="Sets the power of each thermal zone, and therefore each "
        "zone's heat flux and temperature.",
    ranges=[
        ("85-90% compute", "Typical for a high-power AI accelerator"),
        ("10-15% memory", "HBM is efficient — roughly 9-10 W per stack"),
    ],
    warning="Vendors rarely publish this split. Treat it as an "
            "engineering estimate and check the sensitivity.",
)

FLOW_SPLIT = Guide(
    title="Flow distribution between centre and edge",
    what="How the coolant divides between the dense channels over the "
         "compute core and the channels over the memory.",
    why="The two regions are hydraulically PARALLEL, so they must share "
        "the same pressure drop, and the flow divides itself accordingly. "
        "This creates a trap: fine centre channels have high resistance, "
        "so coolant escapes to the edges — away from the region that "
        "needs it most. The fix is counter-intuitive: make the EDGE "
        "channels restrictive so the coolant is forced into the centre.",
    how="Solved by bisection on the flow fraction until the pressure "
        "drops of the two parallel paths match.",
    ranges=[
        ("Edge 0.70 mm", "Centre receives about 10% of the flow"),
        ("Edge 0.30 mm", "Centre receives about 41%"),
        ("Edge 0.20 mm", "Centre receives about 65%"),
        ("Edge 0.15 mm", "Centre receives about 85%"),
    ],
    warning="A design where the centre receives less than about 60% of "
            "the flow is starving the highest-power region. The tool "
            "rejects those rather than reporting an optimistic average.",
)


ARCHITECTURE = Guide(
    title="Package architecture",
    what="Whether the processor is a single monolithic die or a chiplet "
         "assembly of several dies, possibly with memory on the package.",
    why="It changes where the heat actually is. A monolithic die is one "
        "source. A chiplet accelerator has a dense compute region and "
        "separate memory stacks with different power densities and "
        "different temperature limits. Treating that as one uniform "
        "source computes an average heat flux that exists nowhere on the "
        "package, and hides the hot spot.",
    how="Each region becomes a thermal zone with its own power, plan "
        "area, Tj limit, and Rjc. The cooling method is screened against "
        "the HIGHEST zone flux, not the average.",
    ranges=[
        ("Monolithic", "Single die — consumer GPU, CPU, most parts"),
        ("Chiplet", "Multi-die accelerator — MI300X, Blackwell class"),
    ],
)

STACKED = Guide(
    title="Compute dies stacked on I/O dies?",
    what="Whether the compute silicon sits ON TOP of the I/O dies using "
         "3D hybrid bonding, or beside them on the interposer.",
    why="This decides the PLAN area of the centre region, which decides "
        "the heat flux. If stacked, the compute silicon adds no "
        "footprint — the plan area is the I/O die area alone. Getting "
        "this wrong changes the flux by a factor of two or more.",
    how="Stacked:    plan area = I/O die area\n"
        "Not stacked: plan area = compute area + I/O area",
    ranges=[
        ("Stacked", "TSMC SoIC or equivalent — MI300X, modern 3D parts"),
        ("Side by side", "2.5D on interposer only"),
    ],
)

MEMORY_SHARE = Guide(
    title="Memory share of total power",
    what="The fraction of package power dissipated by on-package memory "
         "rather than by compute.",
    why="Memory has far lower power density than compute but a lower "
        "temperature limit, so it needs its own zone. The split "
        "determines both the compute flux and the memory flux.",
    how="P_memory = total x share, divided across the stacks.\n"
        "P_compute = total - P_memory",
    ranges=[
        ("8 - 12%", "HBM on an AI accelerator, typical"),
        ("3 - 6%", "GDDR on a gaming GPU"),
    ],
)

ZONED_CHANNELS = Guide(
    title="Zoned channel geometry",
    what="Using different channel dimensions over the compute region "
         "than over the memory, within one cold plate at a single "
         "machining depth.",
    why="The compute region needs fine, dense channels for maximum "
        "wetted area. But the two regions sit in PARALLEL hydraulically, "
        "so flow divides itself to equalise pressure drop. Fine centre "
        "channels are restrictive, which pushes coolant out to the edges "
        "— away from where it is needed. The edge must therefore be made "
        "restrictive enough to force flow inward.",
    how="Flow split solved from dP_centre = dP_edge.\n"
        "Constraint: centre must receive at least 60% of total flow.",
    warning="This is counter-intuitive and it is where naive zoned "
            "designs fail. Making the edge channels wider seems "
            "reasonable, but it starves the compute region. Real cold "
            "plates solve it with fine edge channels or with manifold "
            "throttling.",
)

# ======================================================================
# TIM
# ======================================================================

TIM_SELECT = Guide(
    title="Thermal interface material",
    what="The layer between the package and the cold plate. It exists to "
         "displace air trapped in the microscopic roughness of two "
         "nominally flat surfaces.",
    why="Air conducts at 0.026 W/m·K. Even a few microns of trapped air is "
        "a severe resistance. The choice between paste and solder can be "
        "worth more than ten degrees at high power.",
    how="R_cs = R_contact,die + BLT/(k_TIM × A) + R_contact,sink. Note "
        "there are TWO contact resistances — one at each interface — plus "
        "the bulk conduction through the material itself.\n\n"
        "Attach method sets the contact term:\n"
        "  pressed        paste, pad, graphite — air trapped in roughness\n"
        "  wetted         liquid metal — wets both faces, no bond\n"
        "  metallurgical  solder — bonded, minimal contact resistance",
    ranges=[
        ("Paste, k ≈ 8", "Standard, serviceable, degrades by pump-out"),
        ("Liquid metal, k ≈ 73", "Excellent but electrically conductive — "
                                 "shorting risk if it migrates"),
        ("Solder, k ≈ 55", "Metallurgical bond, stable over life, but "
                           "requires reflow and is not field-replaceable"),
    ],
    warning="The contact term depends on the ATTACH METHOD, not just the "
            "material. A pressed interface (paste, pad, graphite) traps air "
            "in the surface roughness, and that trapped air is what creates "
            "the resistance — there, surface flatness and mounting pressure "
            "matter more than the datasheet conductivity. A reflowed solder "
            "joint is a metallurgical bond with no trapped air to displace, "
            "so its contact term should be small and the bulk conduction "
            "through the layer dominates. Treating solder like a pressed "
            "interface substantially overstates the interface resistance.",
)

BLT = Guide(
    title="Bond line thickness (BLT)",
    what="The compressed thickness of the TIM after assembly — not the "
         "amount you applied.",
    why="It appears directly in the numerator of the bulk resistance, so "
        "halving it halves that term. It is also the largest single source "
        "of unit-to-unit temperature variation in production, because it "
        "depends on mounting pressure and surface flatness.",
    how="R_bulk = BLT / (k_TIM × A_contact)",
    ranges=[
        ("0.02 – 0.05 mm", "Liquid metal, thin paste, high pressure"),
        ("0.05 – 0.10 mm", "Typical paste or solder"),
        ("0.20 – 0.30 mm", "Thermal pad — thick, compliant, poor"),
    ],
)

# ======================================================================
# Base plate
# ======================================================================

BASE_THICKNESS = Guide(
    title="Base plate thickness (δ)",
    what="The solid copper or aluminium layer between the TIM and the fin "
         "array. All the heat passes through it before reaching the fluid.",
    why="Two competing effects, which is why a real optimum exists. A "
        "THINNER base means lower conduction resistance but a smaller fin "
        "footprint, because heat spreads outward at roughly 45° as it "
        "travels down. A THICKER base spreads heat over more area — giving "
        "you more usable fin surface — but adds its own resistance.",
    how="L_fin = √A_die + 2δ  (45° spreading)\n"
        "A_spread = L_fin²\n"
        "R_base = δ / (k_plate × A_spread)",
    ranges=[
        ("1.0 – 1.5 mm", "Thin, performance-focused. Structurally minimal."),
        ("1.5 – 2.5 mm", "Standard. Good balance for most designs."),
        ("> 3.0 mm", "Structural need only — it costs performance."),
    ],
    warning="The 45° spreading rule is a widely used engineering heuristic, "
            "not an exact result. Real spreading depends on the base "
            "conductivity, the fin heat transfer coefficient, and the "
            "source-to-sink area ratio. Treat the fin footprint as an "
            "estimate to be confirmed in simulation.",
)

# ======================================================================
# Geometry variables
# ======================================================================

CHANNEL_WIDTH = Guide(
    title="Channel width (w)",
    what="The gap between adjacent fins that the coolant flows through.",
    why="The strongest single lever on heat transfer, and the strongest on "
        "pressure drop — in opposite directions. Narrower channels give a "
        "smaller hydraulic diameter, which raises the convection "
        "coefficient since h = Nu·k/D_H. But pressure drop rises roughly "
        "with velocity squared, and velocity rises as you narrow the "
        "channel at fixed flow.",
    how="D_H = 2wh/(w+h);  u = V̇/(N·w·h);  N = plate_width/(w+t)",
    ranges=[
        ("0.15 – 0.25 mm", "Enterprise / AI accelerator micro-channel"),
        ("0.25 – 0.50 mm", "Consumer GPU cold plate"),
        ("0.50 – 1.00 mm", "Conservative, easier to manufacture"),
    ],
    warning="Never go below 0.15 mm. Coolant carries micro-debris and "
            "particulate even with biocides and corrosion inhibitors, and "
            "smaller channels will eventually choke. This is a hard "
            "manufacturing and reliability floor, not a performance one.",
)

CHANNEL_HEIGHT = Guide(
    title="Channel height (H)",
    what="The fin height — how deep the channels are cut into the base.",
    why="Taller fins add surface area, which lowers thermal resistance. But "
        "fin efficiency falls as the fin gets taller, because the tip "
        "approaches fluid temperature and stops removing heat. Beyond a "
        "point you are adding metal that does no work.",
    how="A_fins = N × 2 × H × L_fin\n"
        "m = √(2h/(k_fin·t));  η_fin = tanh(mH)/(mH)",
    ranges=[
        ("1.5 – 3.0 mm", "Consumer GPU"),
        ("3.0 – 5.0 mm", "Enterprise / AI accelerator"),
        ("> 6.0 mm", "Only viable with high-conductivity material"),
    ],
)

FIN_THICKNESS = Guide(
    title="Fin thickness (t)",
    what="The solid metal wall between adjacent channels.",
    why="Thinner fins let you fit more channels in the same footprint, which "
        "adds area. But thin fins conduct less heat to their tips, dropping "
        "fin efficiency, and they deform under loop pressure. There is a "
        "structural floor as well as a thermal one.",
    how="N = plate_width/(w + t);  m = √(2h/(k_fin·t))",
    ranges=[
        ("0.15 – 0.30 mm", "Enterprise, skived or diffusion-bonded"),
        ("0.20 – 0.40 mm", "Consumer GPU"),
        ("> 0.50 mm", "Conservative, easy to machine, wastes footprint"),
    ],
)

ASPECT_RATIO = Guide(
    title="Aspect ratio (H/w)",
    what="Channel height divided by channel width.",
    why="Higher aspect ratio packs more surface area into the same "
        "footprint. But tall thin fins deform under pressure, lose "
        "efficiency at the tip, and are harder to manufacture.",
    how="Determines the Nusselt number for laminar flow via the Shah & "
        "London table.",
    ranges=[
        ("1 – 8", "Tabulated range — Nusselt values are exact"),
        ("8 – 20", "Industry practice, but Nu is INTERPOLATED here"),
        ("> 20", "Structural deformation and efficiency collapse"),
    ],
    warning="The Shah & London table used for laminar Nusselt numbers only "
            "extends to aspect ratio 8. Above that the tool interpolates "
            "toward the parallel-plate limit and flags the result as "
            "approximate. This is a real limitation, not a code bug — it is "
            "precisely the range where industry operates, so treat Nu with "
            "caution and confirm in CFD.",
)

FLOW_RATE = Guide(
    title="Coolant flow rate (V̇)",
    what="Volumetric flow through the cold plate.",
    why="The main operating lever, and it helps twice. Higher flow raises "
        "velocity, which raises the Reynolds number and the convection "
        "coefficient. It also reduces the coolant temperature rise along "
        "the plate, which is a separate resistance term. The cost is "
        "pressure drop and pump power.",
    how="u = V̇/(N·w·h);  ṁ = V̇·ρ;  R_caloric = 1/(2·ṁ·cp)",
    ranges=[
        ("0.5 – 1.0 L/min", "Low flow, quiet, small pump"),
        ("1.0 – 3.0 L/min", "Typical single-accelerator cold plate"),
        ("3.0 – 6.0 L/min", "High flow — check pressure drop carefully"),
    ],
)

FLOW_MODE = Guide(
    title="Flow rate — constraint or design variable?",
    what="Whether the coolant flow rate is something you get to choose, or "
         "something already fixed by the system you must fit into.",
    why="In most real projects the flow is FIXED. The facility loop and the "
        "CDU were designed before the cold plate, so you are told what is "
        "available — for example two litres per minute at 40 °C with a "
        "30 kPa allowance — and you must design geometry that works within "
        "it. In early conceptual design, before a pump is selected, "
        "leaving it free tells you what range is even viable.",
    how="If fixed, flow becomes a constraint and the search has four "
        "variables (w, H, t, δ). If free, it is a fifth design variable "
        "and the search explores it alongside the geometry.",
    ranges=[
        ("Fixed", "Pump or facility loop already specified — the usual "
                  "case in production work"),
        ("Free", "Conceptual design, no pump selected yet"),
    ],
)

MATERIAL = Guide(
    title="Cold plate material",
    what="The metal the base and fins are made from.",
    why="Conductivity enters fin efficiency directly. Copper conducts "
        "roughly 1.9× better than aluminium, which lets you run taller or "
        "thinner fins before efficiency collapses. The trade is weight, "
        "cost, and corrosion compatibility with the coolant.",
    how="m = √(2h/(k_fin·t));  R_base = δ/(k_plate·A_spread)",
    ranges=[
        ("Copper, k = 385", "Standard for high-power cold plates"),
        ("Aluminium, k = 205", "Lighter and cheaper, but check galvanic "
                               "compatibility with the loop"),
    ],
)

# ======================================================================
# Search constraints
# ======================================================================

DP_MAX = Guide(
    title="Maximum allowable pressure drop",
    what="The pressure budget available from the pump or the facility loop, "
         "for this cold plate alone.",
    why="Bounds the search. A design that meets the thermal target but needs "
        "more pressure than the pump can deliver is not a design. Pressure "
        "drop also drives pump cost, energy consumption, and noise.",
    how="ΔP = f·(L/D_H)·(ρu²/2);  P_hydraulic = ΔP × V̇;  "
        "P_pump = P_hydraulic / η_pump",
    ranges=[
        ("< 20 kPa", "Conservative, small pump"),
        ("20 – 50 kPa", "Typical single cold plate"),
        ("50 – 100 kPa", "Aggressive — verify against the pump curve"),
    ],
    warning="The tool computes straight-channel friction only. Entrance and "
            "exit losses, bends, and manifold distribution can add 20–50% "
            "in a real plate. Leave margin against your pump curve.",
)

MIN_MARGIN = Guide(
    title="Minimum thermal margin",
    what="How far below Tj_max the predicted junction temperature must sit "
         "for a design to be accepted.",
    why="A design that lands exactly on the limit fails in the field. You "
        "need headroom for worst-case ambient, TIM degradation over five "
        "years, manufacturing tolerance on bond line thickness, and the "
        "pressure losses this tool does not model.",
    how="margin = Tj_max − Tj, where Tj = T_in + Q·(Rjc + R_cs + R_base + "
        "R_sa)",
    ranges=[
        ("3 – 5 °C", "Minimum defensible for a controlled environment"),
        ("5 – 10 °C", "Standard for production hardware"),
        ("> 10 °C", "Conservative — appropriate for harsh or uncertain "
                    "conditions"),
    ],
)

# ======================================================================
# Concepts explained during calculation
# ======================================================================

CONCEPTS = {
    "thermal_budget": Guide(
        title="Thermal budget",
        what="The total temperature rise available between the coolant inlet "
             "and the junction limit.",
        why="This is the single most useful number in electronics cooling. "
            "It tells you immediately whether a problem is solvable, and "
            "dividing by power converts it into a resistance target you can "
            "actually engineer against.",
        how="ΔT_budget = Tj_max − T_in;  R_max = ΔT_budget / Q",
    ),

    "heat_flux": Guide(
        title="Heat flux",
        what="Power per unit die area — how concentrated the heat is.",
        why="A 750 W chip spread over a large area is manageable. The same "
            "power on a small die exceeds 100 W/cm², which is higher than "
            "the surface of the sun. Total power tells you the size of the "
            "problem; heat flux tells you the difficulty.",
        how="q″ = Q / A_die",
    ),

    "reynolds": Guide(
        title="Reynolds number",
        what="The ratio of inertial to viscous forces, which determines "
             "whether the flow is laminar or turbulent.",
        why="It decides which Nusselt correlation applies, and therefore the "
            "convection coefficient. Most micro-channel cold plates run "
            "LAMINAR — often in the hundreds — which means no turbulence "
            "model is needed in CFD at all.",
        how="Re = ρuD_H/μ.  Below 2300 laminar; above 4000 turbulent; "
            "between them is a transition region where neither model is "
            "reliable and which the tool refuses.",
    ),

    "entry_length": Guide(
        title="Thermal entry length",
        what="Whether the thermal boundary layer has fully developed by the "
             "time the fluid exits the channel.",
        why="Short cold plates often operate in the thermally developing "
            "region, where the Nusselt number is HIGHER than the fully "
            "developed value. Using the fully developed value there is "
            "conservative — it underestimates heat transfer — but it is not "
            "accurate.",
        how="x* = (L/D_H)/(Re·Pr).  If x* < 0.05 the flow is still "
            "developing and the Shah entry-length correlation applies.",
    ),

    "fin_efficiency": Guide(
        title="Fin efficiency",
        what="The fraction of the fin's surface area that is doing useful "
             "work, compared with a hypothetical fin held entirely at base "
             "temperature.",
        why="A tall thin fin has a tip close to fluid temperature, which "
            "removes almost no heat. Ignoring efficiency overpredicts "
            "performance badly. Real cold plate fins typically run 60–70%.",
        how="m = √(2h/(k_fin·t));  η_fin = tanh(mH)/(mH);  "
            "A_eff = η_fin × A_fins",
    ),

    "caloric": Guide(
        title="Caloric resistance",
        what="The contribution from the coolant heating up as it travels "
             "along the plate.",
        why="The outlet end of the plate is cooling against warmer fluid "
            "than the inlet end. This is a genuine resistance term, "
            "separate from convection, and it is why raising flow rate "
            "helps even when the convection coefficient is already good.",
        how="R_caloric = 1/(2·ṁ·cp). The factor of 2 approximates using the "
            "mean coolant temperature rather than the inlet.",
    ),

    "hydrothermal": Guide(
        title="Hydrothermal performance factor",
        what="A single number judging whether a heat transfer enhancement "
             "justifies the pressure drop it costs.",
        why="Almost anything that raises heat transfer also raises friction. "
            "This factor compares the two on equal footing. Above 1, the "
            "enhancement earns its penalty; below 1, it costs more than it "
            "delivers.",
        how="η = (Nu/Nu₀) / (f/f₀)^(1/3)",
    ),
}


# ======================================================================
# Diagnostic explanations — why a design failed
# ======================================================================

FAILURE_CAUSES = {
    "budget_negative": (
        "The coolant inlet temperature is at or above the junction limit. "
        "No cooling solution of any kind can work. This is a specification "
        "error, not a design problem."
    ),
    "rjc_consumes_budget": (
        "The package resistance alone exceeds the entire thermal budget. "
        "Nothing you do outside the package can fix this. The conversation "
        "is with the silicon team: direct-die cooling, solder TIM1, a "
        "thinner die, or spreading the power over more area."
    ),
    "tim_consumes_budget": (
        "The TIM is consuming the budget that should be available to the "
        "cooling solution. Move to a lower-resistance interface — solder or "
        "liquid metal instead of paste — or reduce the bond line thickness."
    ),
    "rsa_unreachable": (
        "No manufacturable geometry reaches the required sink resistance. "
        "The heat transfer area available in this footprint is not enough. "
        "Options: increase the footprint, improve the TIM to free up budget, "
        "lower the coolant inlet temperature, or reduce the power density "
        "at the package level."
    ),
    "pressure_limited": (
        "Geometries exist that meet the thermal target, but all of them "
        "exceed your pressure budget. Either raise the pressure allowance "
        "and specify a larger pump, or accept a larger footprint so the "
        "same heat transfer can be achieved at lower velocity."
    ),
    "fin_efficiency_limited": (
        "The fins being proposed are too tall or too thin for the material, "
        "so their tips approach fluid temperature and contribute little. "
        "Use a higher-conductivity material such as copper, thicken the "
        "fins, or reduce fin height."
    ),
    "centre_starved": (
        "Geometries exist that meet the thermal target, but the coolant "
        "distributes away from the compute core. Because the two channel "
        "regions are hydraulically parallel, wide edge channels become "
        "the path of least resistance. Narrow the edge channels to force "
        "flow into the centre, or add flow-guiding features in the "
        "manifold."
    ),
    "margin_limited": (
        "Designs meet the thermal target but not with the margin you "
        "required. Either accept less margin — understanding the risk from "
        "worst-case ambient, TIM ageing, and manufacturing tolerance — or "
        "relax another constraint."
    ),
}

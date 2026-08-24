# Thermal Design Advisor — Code Walkthrough

A complete explanation of what the code does, module by module and stage
by stage. Written so you can defend every part of it in an interview, and
so you know exactly where to intervene when you want to change something.

---

## 1. Architecture at a glance

```
run.py                    entry point, 9 lines
│
└── thermal_advisor/
    │
    ├── core.py       737 lines   Pure calculations. Every function returns
    │                             a Step carrying formula + working + result.
    │
    ├── data.py       172 lines   Reference data: fluids, TIMs, materials,
    │                             screening bands. THE FILE TO EDIT when you
    │                             get real industrial numbers.
    │
    ├── guidance.py   529 lines   Educational text. What each parameter is,
    │                             why it matters, typical ranges, warnings.
    │
    ├── optimize.py   335 lines   The five-variable parametric search.
    │                             The inverse problem solver.
    │
    ├── diagnose.py   214 lines   Lever analysis and failure diagnosis.
    │                             Turns "infeasible" into "here is why".
    │
    ├── display.py    252 lines   Terminal rendering. Nothing else prints.
    │
    ├── report.py     667 lines   HTML (KaTeX) and Markdown export.
    │
    └── stages.py     815 lines   The workflow. Orchestrates everything.
```

**Design rule that shapes everything:** a calculation cannot return a bare
number. Every function in `core.py` returns a `Step` object that carries
the formula, symbol definitions, intermediate working, substitution, and
result together. This makes transparency structural rather than
something bolted on afterwards.

---

## 2. The Step object — why everything is built around it

```python
@dataclass
class Step:
    name: str            # "Reynolds number"
    symbol: str          # "Re"
    formula: str         # "Re = ρ·u·D_H / μ"      (terminal)
    substitution: str    # "= 992 × 0.43 × 0.00027 / 0.000653"
    value: float         # 178.2
    unit: str            # "—"
    note: str            # "LAMINAR — no turbulence model needed"
    latex: str           # r"Re = \frac{\rho u D_H}{\mu}"   (HTML report)
    symbols: list        # [("Re", "ratio of inertial to viscous", "—"), ...]
    intermediate: list   # [("Numerator", "992 × 0.43 × ...", "0.000116"), ...]
```

The display layer and the report layer both consume this. Neither can
show a number without also having the reasoning that produced it — which
is exactly the property you asked for.

---

## 3. Stage-by-stage walkthrough

### STAGE 0 — Problem definition

**File:** `stages.py :: stage0()`

Collects six numbers and two selections. Before each one, `display.teach()`
renders the guidance block from `guidance.py`:

```
WHAT IT IS      definition
WHY IT MATTERS  effect on the design
HOW IT IS USED  the formula it feeds
TYPICAL VALUES  ranges with meaning
WATCH OUT       the common mistake
```

**Collected:** Q, Tj_max, T_in, A_die, footprint, Rjc, coolant.

**Nothing is calculated here.** This stage exists because a design that
starts from geometry rather than constraints is already wrong.

---

### STAGE 1 — Thermal budget

**File:** `stages.py :: stage1()`
**Calls:** `core.thermal_budget()`, `core.max_resistance()`, `core.heat_flux()`

```
ΔT_budget   = Tj_max − T_in
R_total,max = ΔT_budget / Q
q″          = Q / A_die
R_available = R_total,max − Rjc
```

`R_available` is the single most important number in the whole tool. It
is the ceiling that `R_cs + R_base + R_sa` must fit inside. Rjc is
deducted here because it is a constraint, not a design variable.

**Failure exit:** if `ΔT_budget ≤ 0`, the coolant is hotter than the
junction limit and no cooling solution exists. If `R_available ≤ 0`, the
package alone consumes the budget — that conversation is with the
silicon team.

---

### STAGE 1b — Lever analysis

**File:** `diagnose.py :: lever_analysis()`

Only four variables exist in

```
R_available = (Tj_max − T_in)/Q − Rjc
```

so there are only four ways to buy more budget. The function evaluates
each and attaches an owner and an honest cost:

| Lever | Owner | Cost |
|---|---|---|
| Lower T_in | Facility | Chiller destroys PUE; condensation below dew point |
| Raise Tj_max | Silicon vendor | Weakest lever, and not yours to pull |
| Reduce Rjc | Silicon / package | Needs direct-die, solder TIM1, thinner die |
| Spread power | Architecture | Does not change budget, changes heat flux |

**Always shown**, even when the design closes comfortably, because
knowing which lever is strongest is useful information in itself.

---

### STAGE 2 — Interface resistance

**File:** `stages.py :: stage2()`
**Calls:** `core.contact_resistance()` ×2, `core.tim_bulk_resistance()`,
`core.case_to_sink()`

```
R_cs = R_contact,die + BLT/(k_TIM · A) + R_contact,sink
```

Note there are **two** contact terms — one at each interface — plus bulk
conduction. For a thin high-conductivity TIM such as solder, the contact
terms dominate, and the tool says so when they exceed 50% of R_cs.

**Failure exit:** if `R_available − R_cs ≤ 0`, the interface is eating
the budget. Move to solder or liquid metal, or reduce BLT.

---

### STAGE 3 — Cooling method selection

**File:** `stages.py :: stage3()`
**Calls:** `data.screen_by_heat_flux()`, `data.required_heatsink_volume()`

Three independent tests:

```
Test 1  Heat flux screen (fast)
        < 20 W/cm²   air very likely
        20–50        air with good design
        50–100       liquid indicated
        > 100        liquid required

Test 2  Resistance target — what is actually left for cooling

Test 3  Required air heat sink volume
        Volume ≈ R_v / R_sa,target
        compared against footprint × 60 mm
```

Test 3 is what closes the chicken-and-egg loop: it sizes an air solution
*before* any geometry exists, using a volumetric resistance figure of
merit.

---

### STAGE 4 — Geometry design (the inverse problem)

**File:** `optimize.py :: search()` and `evaluate()`

This is the heart of the tool. Five design variables:

```
w      channel width        0.15 – 1.50 mm    (9 values)
h      channel height       1.5  – 8.0  mm    (7 values)
t      fin thickness        0.15 – 0.50 mm    (5 values)
δ      base thickness       1.0  – 3.0  mm    (5 values)
V̇      flow rate            0.5  – 5.0  L/min (8 values)
                                              ─────────────
                                              12,600 combinations
```

If the user selects fixed flow, V̇ becomes a constraint and the search
drops to four variables.

#### What `evaluate()` does for each combination

```python
# 1. Fin footprint from 45° spreading through the base
L_fin    = √A_die + 2δ                  # clipped by plate side
A_spread = L_fin²

# 2. Channel count from footprint and pitch
N = plate_side / (w + t)

# 3. Geometry checks
AR = h / w                              # reject if > 20

# 4. Flow
D_H = 2wh/(w+h)
u   = V̇ / (N · w · h)
Re  = ρ u D_H / μ                       ← REGIME DECIDED HERE

# 5. Thermal entry length
x* = (L_fin/D_H) / (Re · Pr)

# 6. Nusselt — chosen BY the Reynolds result
if Re < 2300:
    Nu = Shah & London table by AR
    if x* < 0.05:
        Nu += entry-length correction   # developing flow
elif Re < 4000:
    REJECT                              # transition, unreliable
else:
    Nu = 0.023 Re^0.8 Pr^0.4            # Dittus-Boelter

# 7. Convection
h_conv = Nu · k_fluid / D_H

# 8. Fin efficiency — reject if below 0.60
m     = √(2h/(k_fin · t))
η_fin = tanh(mH)/(mH)

# 9. Areas and resistances
A_eff  = η_fin · N · 2 · h · L_fin
R_conv = 1/(h_conv · A_eff)
R_cal  = 1/(2 ṁ cp)
R_sa   = R_conv + R_cal
R_base = δ/(k_plate · A_spread)

# 10. Hydraulics
f  = 64/Re  or  (0.79 ln Re − 1.64)⁻²
ΔP = f (L/D_H)(ρu²/2)

# 11. Result
Tj     = T_in + Q(Rjc + R_cs + R_base + R_sa)
margin = Tj_max − Tj
```

#### The subtlety in the acceptance test

`R_sa,target` is **not fixed** — it depends on the base thickness, which
is itself a design variable:

```python
R_sa_target = R_available − R_cs − R_base(δ)
```

So each candidate is judged against its own budget. This is what lets the
search find the real optimum in the base-thickness trade-off:

```
δ thinner → lower R_base, but smaller L_fin → less area
δ thicker → larger L_fin → more area, but higher R_base
```

#### Rejection tracking

Every rejection is counted by reason in a `Counter`. This is what makes
diagnosis possible later:

```
geometry        too few channels fit
aspect_ratio    AR > 20, structural
transition      2300 < Re < 4000, unreliable
fin_efficiency  η < 0.60
thermal         R_sa above target
pressure        ΔP above budget
margin          below required headroom
```

The tool also keeps the **near miss** — the failing candidate closest to
the thermal target — so it can tell you how far off you were.

---

### Ranking — three points on the trade-off

**File:** `optimize.py :: rank()`

Two objectives are in genuine conflict:

```
narrower channel → higher h → lower R_sa → more margin
                 → much higher ΔP → bigger pump

more flow        → higher h and lower R_cal → more margin
                 → higher ΔP and pump power
```

So the tool returns three points rather than one answer:

```python
low_pressure  = min(candidates, key=P_pump)
high_margin   = max(candidates, key=margin)
balanced      = min(candidates, key=normalised euclidean distance)
```

The balanced option normalises both objectives to 0–1 and picks the
candidate closest to the ideal corner.

---

### STAGE 4b — Derivation chain

**File:** `stages.py`, inside `stage4()`

After selection, the tool replays the full chain for the chosen design in
order, so you can see how Reynolds was arrived at and what it then
decided. This exists because Reynolds cannot be an input — it is derived
from geometry and flow, and it is what selects the correlation.

---

### Sensitivity study

**File:** `optimize.py :: sensitivity()`

Runs the selected design with one variable changed at a time:

```
baseline
channel 30% narrower
channel 40% wider
fin 40% taller
base 0.5 mm thinner
base 0.5 mm thicker
flow +50%
flow −30%
```

Shows which lever actually moves Tj, ΔP, η_fin, Re, and pump power.

---

### STAGE 5 — Pump

**File:** `stages.py :: stage5()`

```
Operating point = (ΔP, V̇)          ← this is what specifies a pump
P_hydraulic     = ΔP × V̇            ← useful power into the fluid
P_pump          = P_hydraulic / η   ← electrical power drawn
```

Efficiency **divides**, it does not multiply — a pump has bearing
friction, internal leakage, and hydraulic losses, so it always draws more
than it delivers.

---

### STAGE 6 — CFD handoff

**File:** `stages.py :: stage6()`

Outputs, all derived from the calculations rather than being generic:

```
Geometry to build       full dimensioned specification
Physics setup           laminar → no turbulence model
                        turbulent → SST k-ω, with reasoning
Mesh                    first cell height COMPUTED for y+ = 1
                        (only when turbulent)
Boundary conditions     inlet velocity or mass flow, heat flux,
                        coupled solid–fluid interface, solver settings
Expected results        Tj, ΔP, h, coolant ΔT to compare against
Post-processing         checklist including flow uniformity and
                        grid independence
```

The first cell height calculation (`core.first_cell_height`) runs the
full chain: skin friction → wall shear → friction velocity → centroid
distance → doubled for cell height.

---

### STAGE 7 — Formula appendix and export

**File:** `report.py`

Two outputs:

**HTML** — self-contained, KaTeX renders the LaTeX, includes all the
educational blocks, the full calculation chain, lever analysis, geometry
specification, CFD setup, formula appendix, and a limitations section.

**Markdown** — same content, renders on GitHub.

---

## 4. Where to intervene

| To change | Edit |
|---|---|
| Fluid properties | `data.py :: FLUIDS` |
| TIM properties, contact resistance | `data.py :: TIM_LIBRARY` |
| Materials | `data.py :: SOLIDS` |
| Heat flux screening bands | `data.py :: HEAT_FLUX_BANDS` |
| Air volumetric resistance | `data.py :: VOLUMETRIC_RESISTANCE` |
| Manufacturing limits | `optimize.py :: LIMITS` |
| Search resolution | `optimize.py :: GRID` |
| Nusselt table | `core.py :: NU_RECT_TABLE` |
| Educational text | `guidance.py` |
| Failure explanations | `guidance.py :: FAILURE_CAUSES` |
| Report styling | `report.py :: _HEAD` |

---

## 5. What the tool does NOT do

Stated plainly, because these are the questions an interviewer will ask.

**It does not optimise.** It sweeps a grid using correlations. It does
not run a solver in the loop, use gradients, or converge on an optimum.
Calling correlation-based sizing "optimised geometry" would be
overclaiming.

**It does not model flow maldistribution.** Every channel is assumed to
receive equal flow. Real manifolds do not deliver that, and the resulting
starved channels are a common cause of hot spots that an average
temperature hides.

**It does not include minor losses.** Entrance, exit, bend, and manifold
losses can add 20–50% to pressure drop.

**It does not model non-uniform power.** The die is treated as a uniform
heat flux. Real power maps are peaked, and the hot spot can be 15–25 °C
above the average.

**It does not size air heat sinks.** The screening logic evaluates
whether air is viable, but the geometry search assumes a cold plate.

**Its Nusselt values above aspect ratio 8 are interpolated.** The Shah &
London table stops at 8; industry operates up to 20. The tool flags this
rather than hiding it.

---

## 6. How to describe it in an interview

*"It solves the inverse problem. Rather than checking a geometry someone
guessed, it starts from the thermal budget, works out what resistance is
left for the cooling solution after the package and the interface take
their share, then sweeps the manufacturable design space for geometries
that meet that target.*

*Base thickness is a design variable rather than an input, because it
trades its own conduction resistance against the fin footprint it creates
through 45° spreading — there is a real optimum there that a user would
not know to look for.*

*Reynolds is computed per candidate and is what selects the correlation,
including rejecting the transition band where neither laminar nor
turbulent models are reliable. It also checks thermal entry length,
because short cold plates often operate in the developing region where
Nusselt is higher than the fully developed value.*

*When nothing meets the target it reports why — which constraint
dominated, how close the near miss was, and which lever is worth pulling.
That last part matters because the strongest lever is often Rjc, and that
is a conversation with the silicon team rather than something you fix in
the cold plate."*

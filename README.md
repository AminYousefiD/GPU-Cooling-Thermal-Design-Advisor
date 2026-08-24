# Thermal Design Advisor

A physics-based design tool for electronics cooling. It explains every
parameter, shows every calculation, **proposes geometry from your
resistance target**, diagnoses failure when a design will not close, and
hands off to CFD.

It does not run the simulation. It tells you what to build and how to set
the simulation up. You do the CFD.

---

## What makes it different

Most cooling tools are calculators: you supply a geometry, they return a
temperature. This one works the other way round.

You supply the **constraints**. It derives the resistance budget, works
out what is left for the cooling solution, then searches the
manufacturable design space for geometries that meet the target — and
shows you the trade-off between them.

When nothing works, it tells you **which constraint is binding and what
to do about it**, rather than reporting "infeasible".

Every input is explained before it is requested: what it is, why it
matters, how it enters the calculation, and what a reasonable range looks
like. It is a calculator and a teaching tool at the same time.

---

## The workflow

```
STAGE 0   Problem definition
          Every input explained before it is requested

STAGE 1   Thermal budget and feasibility
          ΔT_budget   = Tj_max − T_in
          R_total,max = ΔT_budget / Q
          R_available = R_total,max − Rjc
          q″          = Q / A_die

STAGE 1b  Lever analysis  (always shown)
          Only four variables exist in R_available. This quantifies what
          each intervention is worth and who owns it:
            lower coolant inlet    · Facility
            raise junction limit   · Silicon vendor
            reduce Rjc             · Silicon / package team
            reduce power density   · Architecture

STAGE 2   Interface resistance
          R_cs = R_contact,die + BLT/(k_TIM·A) + R_contact,sink
          Contact resistance at BOTH interfaces, not just bulk conduction

STAGE 3   Cooling method selection
          Heat flux screen · resistance target · required air volume

STAGE 4   Geometry design — the inverse problem
          Five-variable parametric search: w, H, t, δ, V̇
          Base thickness is a design variable, because it trades its own
          resistance against the fin footprint it creates:
            L_fin    = √A_die + 2δ   (45° spreading)
            R_base   = δ/(k·A_spread)
          Returns three points on the trade-off frontier, plus a
          sensitivity study around the selected design

STAGE 5   Pump selection
          Operating point (ΔP, V̇), hydraulic power, shaft power

STAGE 6   CFD setup guidance
          Turbulence model with reasoning · computed first cell height ·
          boundary conditions · expected results to compare against

STAGE 7   Formula appendix and report export
          Self-contained HTML with KaTeX-rendered mathematics, plus
          Markdown for GitHub
```

---

## Running it

```bash
python run.py
```

No dependencies beyond the standard library. Python 3.10+.
Press Enter at any prompt to accept the default.

---

## Calculation chain

For each candidate geometry:

```
D_H     = 2wh/(w+h)
u       = V̇/(N·w·h),   N = plate_width/(w+t)
Re      = ρuD_H/μ                     → laminar or turbulent
x*      = (L/D_H)/(Re·Pr)             → developing or fully developed
Nu      = Shah & London table (laminar, by aspect ratio)
          + entry-length correction if x* < 0.05
          or Dittus-Boelter (turbulent)
h       = Nu·k_fluid/D_H
m       = √(2h/(k_fin·t))
η_fin   = tanh(mH)/(mH)               → must be ≥ 0.60
A_eff   = η_fin · N · 2 · H · L_fin
R_conv  = 1/(h·A_eff)
R_cal   = 1/(2·ṁ·cp)
R_sa    = R_conv + R_cal
R_base  = δ/(k_plate·A_spread)
f       = 64/Re  or  (0.79 ln Re − 1.64)⁻²
ΔP      = f·(L/D_H)·(ρu²/2)
Tj      = T_in + Q(Rjc + R_cs + R_base + R_sa)
```

Constraints applied: channel width ≥ 0.15 mm (clogging floor), fin
thickness ≥ 0.15 mm, aspect ratio ≤ 20, fin efficiency ≥ 0.60, Reynolds
outside the 2300–4000 transition band, pressure drop within budget,
thermal margin above the requirement.

---

## Example

750 W accelerator, 85 °C junction limit, 40 °C coolant inlet (ASHRAE W40),
800 mm² die, solder TIM, copper plate, water:

```
Thermal budget       45 °C
R_max                0.0600 °C/W
R_available          0.0450 °C/W      (after Rjc)
Heat flux            93.8 W/cm²       → liquid cold plate

Strongest lever      lower coolant inlet, worth 0.033 °C/W
                     but needs a chiller and risks condensation

Search               12,600 combinations, 5,103 passed

Selected (balanced)  0.2 × 4.0 mm channels, 117 of them
                     δ = 1.0 mm, 4.0 L/min, copper
                     Re = 412 (laminar, developing)
                     h = 10,811 W/m²·K, η_fin = 0.60
                     Tj = 62.0 °C, margin 23.0 °C
                     ΔP = 3.11 kPa, pump 0.345 W
```

---

## What it is not

**First-pass sizing, not optimisation.** It uses correlations to narrow
the design space. It does not run a solver or sweep a design space
against an objective function.

**Not a substitute for CFD.** It tells you where to start so simulation
time is spent on a sensible geometry rather than exploring blindly.

**Not a CAD tool.** Geometry specifications are output; drawing them is
your job.

---

## Documentation

- **[CODE_WALKTHROUGH.md](CODE_WALKTHROUGH.md)** — what the code does,
  module by module and stage by stage. Written so every part can be
  defended and so you know where to intervene.
- **[DATA_GAPS.md](DATA_GAPS.md)** — every number that is currently an
  engineering estimate rather than a sourced value, ranked by impact,
  with where to find the real figures.

---

## Known limitations

Stated plainly, because a reviewer who finds an undisclosed limitation
trusts nothing else in the document.

- Pressure drop covers straight-channel friction only. Entrance, exit,
  bend, and manifold losses can add 20–50% in a real plate.
- Contact resistance values are mid-range estimates by TIM type, not
  measured. Override them when real data is available.
- The Shah & London laminar Nusselt table extends only to aspect ratio 8.
  Above that, values are interpolated toward the parallel-plate limit and
  flagged as approximate — which is precisely the range where industry
  operates, so confirm in CFD.
- Flow is assumed uniformly distributed across channels. Real cold plates
  suffer maldistribution.
- The 45° spreading rule setting the fin footprint is a widely used
  engineering heuristic, not an exact result.
- Volumetric resistance figures used to screen air cooling are engineering
  estimates.
- Air heat sink geometry sizing is not implemented in this version.

---

## References

- Shah, R.K. & London, A.L., *Laminar Flow Forced Convection in Ducts*,
  Academic Press, 1978 — laminar Nusselt numbers and entry-length
  correlations.
- Dittus, F.W. & Boelter, L.M.K. — turbulent Nusselt correlation.
- ASHRAE liquid cooling classes (W17–W45) — coolant supply temperature
  and free cooling.

---

## License

MIT

# Thermal Design Advisor

A physics-based thermal design and preliminary CFD workflow for high-power electronics cooling.

Instead of starting with a predefined cooling geometry and simply calculating its temperature, this tool works from the engineering constraints backward. It establishes the thermal resistance budget, evaluates cooling feasibility, proposes a manufacturable liquid cold-plate geometry, estimates hydraulic performance, and provides the information needed to continue the design in CFD.

The goal is not to replace CFD. The goal is to make sure CFD starts from a physically reasonable design.

---

## Why I Built This

Thermal design of high-power accelerators, GPUs, and electronics often starts with a difficult question:

> **Given the power, junction-temperature limit, coolant conditions, package resistance, and pressure-drop constraints, what cooling geometry should I actually build?**

A CFD solver can evaluate a geometry once it exists, but it does not automatically tell the engineer what the first geometry should be.

This project addresses that gap.

The workflow is:

**Requirements → Thermal Budget → Cooling Selection → Geometry Sizing → Hydraulic Check → CFD Setup → Simulation → Engineering Validation**

The analytical model therefore acts as a fast first-pass design tool before computational resources are committed to CFD.

---

# Engineering Workflow

## Stage 0 — Problem Definition

The program collects the thermal, geometric, material, and hydraulic constraints.

Every major input is explained before it is requested:

- what the parameter represents,
- why it matters,
- how it enters the calculation,
- and what a reasonable engineering range looks like.

---

## Stage 1 — Thermal Budget and Feasibility

The allowable temperature rise is

\[
\Delta T_{budget}=T_{j,max}-T_{in}
\]

The maximum allowable total thermal resistance is

\[
R_{total,max}=\frac{\Delta T_{budget}}{Q}
\]

After accounting for junction-to-case resistance,

\[
R_{available}=R_{total,max}-R_{jc}
\]

The die heat flux is

\[
q''=\frac{Q}{A_{die}}
\]

This establishes whether the problem is physically feasible before geometry design begins.

---

## Stage 1b — Thermal Lever Analysis

The tool also evaluates which system-level variables have the greatest influence on the available thermal resistance.

Examples include:

- lower coolant inlet temperature — facility / cooling infrastructure,
- higher allowable junction temperature — silicon vendor,
- lower junction-to-case resistance — package design,
- lower power density — architecture.

This helps distinguish a cold-plate problem from a package, facility, or architecture problem.

---

## Stage 2 — Interface Resistance

The case-to-sink resistance includes both bulk TIM conduction and interface contact resistance:

\[
R_{cs}
=
R_{contact,die}
+
\frac{BLT}{k_{TIM}A}
+
R_{contact,sink}
\]

Ignoring contact resistance can produce an unrealistically optimistic thermal design.

---

## Stage 3 — Cooling Method Selection

The program screens the required cooling approach using:

- heat flux,
- available thermal resistance,
- estimated air-cooling capability,
- coolant conditions,
- and hydraulic constraints.

For sufficiently high heat flux, the workflow transitions to liquid cold-plate design.

---

# Stage 4 — Inverse Cold-Plate Design

This is the core of the project.

Instead of asking:

> What temperature will this geometry produce?

the tool asks:

> What geometry can satisfy the required thermal resistance?

A five-variable parametric search is performed over:

- channel width \(w\),
- channel height \(H\),
- fin thickness \(t\),
- base thickness \(\delta\),
- volumetric flow rate \(\dot V\).

Base thickness is treated as a design variable because it introduces a trade-off between conduction resistance and lateral heat spreading.

A simplified 45° spreading model is used:

\[
L_{fin}=\sqrt{A_{die}}+2\delta
\]

and

\[
R_{base}=\frac{\delta}{kA_{spread}}
\]

Candidate geometries are screened against thermal, hydraulic, manufacturing, and flow-regime constraints.

---

# Calculation Chain

For each candidate geometry:

```text
D_H     = 2wh/(w+h)

u       = V̇/(Nwh)

N       = plate_width/(w+t)

Re      = ρuD_H/μ

x*      = (L/D_H)/(Re·Pr)

Nu      = Shah & London correlation for laminar flow
          with developing-flow correction

          OR

          Dittus-Boelter correlation for turbulent flow

h       = Nu·k_fluid/D_H

m       = √(2h/(k_fin·t))

η_fin   = tanh(mH)/(mH)

A_eff   = η_fin · N · 2 · H · L_fin

R_conv  = 1/(h·A_eff)

R_cal   = 1/(2ṁcp)

R_sa    = R_conv + R_cal

R_base  = δ/(k_plate·A_spread)

f       = 64/Re
          or
          (0.79 ln(Re) − 1.64)^−2

ΔP      = f(L/D_H)(ρu²/2)

Tj      = T_in + Q(Rjc + R_cs + R_base + R_sa)
```

The design search applies constraints including:

- minimum channel width,
- minimum fin thickness,
- channel aspect ratio,
- fin efficiency,
- Reynolds-number regime,
- pressure-drop budget,
- and required thermal margin.

---

# Example — 750 W Accelerator

An example case was evaluated for a high-power accelerator:

| Parameter | Value |
|---|---:|
| Power | 750 W |
| Maximum junction temperature | 85 °C |
| Coolant inlet temperature | 40 °C |
| Die area | 800 mm² |
| Coolant | Water |
| Cold-plate material | Copper |
| TIM | Solder |

The analytical thermal budget gives:

| Result | Value |
|---|---:|
| Temperature budget | 45 °C |
| Maximum total resistance | 0.0600 °C/W |
| Available resistance after Rjc | 0.0450 °C/W |
| Heat flux | 93.8 W/cm² |
| Recommended cooling method | Liquid cold plate |

The parametric geometry search evaluated approximately **12,600 candidate combinations**, with approximately **5,100 satisfying the applied constraints**.

A representative balanced design produced:

| Design Parameter | Value |
|---|---:|
| Channel width | 0.2 mm |
| Channel height | 4.0 mm |
| Number of channels | 117 |
| Base thickness | 1.0 mm |
| Flow rate | 4.0 L/min |
| Material | Copper |
| Reynolds number | ~412 |
| Flow regime | Laminar / developing |
| Heat-transfer coefficient | ~10,811 W/m²K |
| Fin efficiency | ~0.60 |
| Predicted junction temperature | ~62 °C |
| Thermal margin | ~23 °C |
| Estimated pressure drop | ~3.11 kPa |
| Estimated pump power | ~0.345 W |

---

# Geometry Generated from the Analytical Design

The analytical solution provides the dimensions required to construct the first CFD geometry.

![Cold plate geometry](Results%20and%20Examples/Geometry.png)

This geometry represents the transition from the analytical sizing model to numerical simulation.

---

# CFD Cross-Check

The analytical design was subsequently reconstructed and simulated using CFD to examine whether the predicted thermal and flow behavior remained physically reasonable when spatial effects were introduced.

The CFD work is used here as an **engineering cross-check of the first-pass analytical design**, rather than as a claim of final high-fidelity validation.

## Mesh

The computational domain was discretized with refinement around the thermally and hydraulically important regions.

![CFD mesh](Results%20and%20Examples/Meshing-1.png)

![CFD mesh detail](Results%20and%20Examples/Mesh-2.png)

Further mesh refinement would be required for a formal mesh-independence study.

---

## Temperature Field

The simulation captures the spatial temperature distribution through the die/cold-plate system.


![Temperature contour](Results%20and%20Examples/Die_Temperature_Contour1.png)

The analytical model predicts a junction temperature of approximately **62 °C** for the representative design.

The CFD solution produces a temperature field in the same engineering range, while also revealing spatial non-uniformity that cannot be represented by the lumped analytical resistance network.

---

## Flow Field

The CFD model also provides the velocity distribution through the cooling domain.

![Fluid flow animation](Results%20and%20Examples/fluid_flow_animation.gif)

This allows qualitative examination of flow development and local velocity behavior that are reduced to average quantities in the analytical model.

---

# Analytical Model vs CFD

The two approaches serve different purposes.

| Analytical Design Tool | CFD |
|---|---|
| Very fast | Computationally expensive |
| Searches thousands of geometries | Evaluates a specific geometry |
| Uses engineering correlations | Solves spatial governing equations |
| Ideal for first-pass sizing | Ideal for detailed verification |
| Predicts average thermal behavior | Resolves local temperature and velocity fields |
| Identifies feasible design space | Identifies local flow/thermal effects |

The intended workflow is therefore not **analytical model versus CFD**.

It is:

> **Analytical design → candidate geometry → CFD cross-check → refinement**

---

# CFD Convergence History

The following monitor shows the temperature evolution during the cloud CFD run.

![CFD convergence history](Results%20and%20Examples/CFD_Convergence_History.png)

The simulation was performed in a cloud-based environment under finite computational-resource constraints. The available run therefore represents a preliminary engineering simulation rather than a completed mesh- and time-step-independent validation study.

The temperature history also indicates that the monitored solution was still evolving during portions of the simulation.

A higher-fidelity validation campaign would include:

1. systematic mesh refinement,
2. a mesh-independence study,
3. smaller time-step sizes where applicable,
4. additional iterations / simulation time,
5. tighter residual and monitor convergence criteria,
6. sensitivity analysis of boundary conditions,
7. comparison of pressure drop as well as temperature.

These improvements are expected to reduce numerical uncertainty and provide a more rigorous comparison with the analytical prediction.

For that reason, differences between the analytical and CFD temperatures should not automatically be interpreted as failure of either model. They may arise from discretization, incomplete convergence, boundary-condition implementation, geometric simplification, and the additional spatial physics resolved by CFD.

---

# Stage 5 — Pump Selection

For feasible designs, the tool estimates:

- operating flow rate,
- pressure drop,
- hydraulic power,
- and approximate shaft power.

This connects the thermal design to the hydraulic requirements of the cooling loop.

---

# Stage 6 — CFD Setup Guidance

The program provides guidance for transferring the analytical design into CFD, including:

- turbulence-model selection with reasoning,
- first-cell-height estimation,
- boundary-condition definition,
- expected thermal behavior,
- and quantities that should be compared with the analytical model.

The program itself does **not** run CFD.

It determines a physically reasonable starting point for the CFD model.

---

# Quick Start

## Requirements

- Python 3.10 or newer
- No external Python packages are required for the core tool

Clone the repository:

```bash
git clone <repository-url>
```

Enter the project directory:

```bash
cd GPU-Cooling-Thermal-Design-Advisor
```

Run:

```bash
python3 run.py
```

The program will guide the user through the required inputs.

Press **Enter** at a prompt to accept the default value.

---

# Output

The tool generates an engineering design report containing the thermal budget, selected cooling approach, candidate geometry, hydraulic calculations, and CFD setup guidance.

Example reports are available in:

```text
Results and Examples/
```

including:

- `thermal_design_report.html`
- `thermal_design_report.md`
- CFD geometry and mesh images
- temperature contours
- flow visualization
- convergence history

---

# Project Structure

```text
GPU-Cooling-Thermal-Design-Advisor/
│
├── run.py
│
├── thermal_advisor/
│   └── core calculation modules
│
├── Results and Examples/
│   ├── thermal_design_report.html
│   ├── thermal_design_report.md
│   ├── Geometry.png
│   ├── Meshing-1.png
│   ├── Mesh-2.png
│   ├── Die-Temperature.jpg
│   ├── Die_Temperature_Contour1.png
│   ├── fluid_flow_animation.gif
│   └── CFD_Convergence_History.png
│
├── CODE_WALKTHROUGH.md
├── DATA_GAPS.md
├── LICENSE
└── README.md
```

---

# What This Project Demonstrates

This project combines several parts of a practical electronics-cooling workflow:

**Thermal Engineering**

- thermal resistance networks,
- high heat-flux electronics cooling,
- conjugate heat-transfer reasoning,
- TIM and contact resistance,
- fin efficiency,
- developing internal flow.

**Fluid Mechanics**

- Reynolds-number evaluation,
- hydraulic diameter,
- friction-factor correlations,
- pressure-drop estimation,
- pump-power estimation.

**Engineering Design**

- inverse design from requirements,
- parametric geometry search,
- manufacturability constraints,
- sensitivity and trade-off analysis.

**Numerical Simulation**

- CFD geometry preparation,
- meshing,
- boundary-condition definition,
- temperature-field interpretation,
- flow-field interpretation,
- convergence assessment,
- analytical-to-CFD comparison.

**Software**

- Python-based engineering calculations,
- automated design-space exploration,
- engineering report generation,
- reproducible calculation workflow.

---

# What It Is Not

### Not a substitute for CFD

The analytical model is intended to identify sensible starting geometries and reduce unnecessary CFD design iterations.

### Not a final optimization solver

The current implementation performs parametric design-space exploration and constraint screening rather than formal multi-objective optimization.

### Not a CAD system

The tool outputs geometry specifications. CAD/CFD geometry is constructed separately.

---

# Known Limitations

- Pressure-drop calculations currently focus primarily on straight-channel friction. Entrance, exit, bend, and manifold losses may increase the real system pressure drop.
- Contact-resistance values are engineering estimates unless overridden with measured data.
- The laminar Nusselt-number implementation relies on Shah & London correlations and approximations outside the primary tabulated range.
- Analytical calculations assume uniform flow distribution between channels.
- Real cold plates may experience flow maldistribution.
- The 45° heat-spreading model is an engineering approximation.
- Air-cooling screening uses approximate volumetric-resistance ranges.
- Detailed air heat-sink geometry optimization is not implemented.
- The current CFD example has not yet undergone a complete mesh- and time-step-independence study.

These limitations are intentionally documented so that the analytical results are interpreted within the assumptions of the model.

---

# Documentation

For a deeper technical explanation:

- **[CODE_WALKTHROUGH.md](CODE_WALKTHROUGH.md)** — calculation architecture and stage-by-stage implementation.
- **[DATA_GAPS.md](DATA_GAPS.md)** — engineering estimates, uncertain inputs, and areas where measured or vendor data would improve fidelity.

---

# References

- Shah, R. K. & London, A. L., *Laminar Flow Forced Convection in Ducts*, Academic Press, 1978.
- Dittus, F. W. & Boelter, L. M. K., turbulent forced-convection heat-transfer correlation.
- ASHRAE liquid-cooling classes and facility-water temperature guidance.

---

# License

MIT
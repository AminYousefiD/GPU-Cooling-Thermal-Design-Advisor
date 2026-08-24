# Thermal Design Report

*Cold plate sizing and CFD handoff — 19 August 2026, 17:21*

## 1. Problem Definition

| Parameter | Value |
|---|---|
| Power | 750.0 W |
| Junction limit | 90.0 °C |
| Coolant inlet | 40.0 °C |
| Die area | 1017.0 mm² |
| Footprint | 5530.0 mm² |
| Rjc | 0.012 °C/W |
| TIM | Solder TIM (sTIM) |
| Coolant | 25% ethylene glycol @ 40 °C |
| Plate material | Copper |

## 2. Calculation Chain

### Thermal budget

$$
\Delta T_{budget} = T_{j,max} - T_{in}
$$

| Symbol | Meaning | Unit |
|---|---|---|
| `ΔT_budget` | Available temperature rise | °C |
| `Tj_max` | Maximum allowable junction temperature | °C |
| `T_in` | Coolant or ambient inlet temperature | °C |

Substituting: `= 90.0 − 40.0`

**ΔT_budget = 50 °C**

> Total temperature rise you may spend across the entire resistance chain. Everything downstream must fit inside this.

### Maximum allowable total resistance

$$
R_{max} = \frac{\Delta T_{budget}}{Q}
$$

| Symbol | Meaning | Unit |
|---|---|---|
| `R_max` | Maximum allowable total thermal resistance | °C/W |
| `ΔT_budget` | Available temperature rise | °C |
| `Q` | Power to dissipate | W |

Substituting: `= 50.0 / 750.0`

**R_max = 0.06667 °C/W**

> The hard ceiling on Rjc + Rcs + Rsa combined.

### Heat flux at die

$$
q'' = \frac{Q}{A_{die}}
$$

| Symbol | Meaning | Unit |
|---|---|---|
| `q″` | Heat flux at the die | W/cm² |
| `Q` | Power to dissipate | W |
| `A_die` | Die area | cm² |

**Working**

| Step | Expression | Result |
|---|---|---|
| Convert die area | `1017.0 mm² ÷ 100` | **10.17 cm²** |

Substituting: `= 750.0 W / 10.17 cm²`

**q″ = 73.75 W/cm²**

> Concentration, not magnitude, sets the difficulty. This drives the cooling-method screen.

### Contact resistance (die)

$$
R_{contact} = \frac{R''_{contact}}{A_{contact}}
$$

| Symbol | Meaning | Unit |
|---|---|---|
| `R_contact` | Lumped contact resistance | °C/W |
| `R″_contact` | Area-specific contact resistance | cm²·K/W |
| `A_contact` | Contact area | cm² |

**Working**

| Step | Expression | Result |
|---|---|---|
| Convert area | `1017.0 mm² ÷ 100` | **10.17 cm²** |

Substituting: `= 0.01 cm²·K/W / 10.17 cm²`

**R_c,die = 0.0009833 °C/W**

> Estimated from TIM type. Depends on surface finish, flatness, and mounting pressure — override if measured.

### TIM bulk conduction resistance

$$
R_{bulk} = \frac{BLT}{k_{TIM} \cdot A}
$$

| Symbol | Meaning | Unit |
|---|---|---|
| `R_bulk` | TIM bulk conduction resistance | °C/W |
| `BLT` | Bond line thickness (compressed) | m |
| `k_TIM` | TIM thermal conductivity | W/m·K |
| `A` | Contact area | m² |

**Working**

| Step | Expression | Result |
|---|---|---|
| Convert BLT | `0.04 mm ÷ 1000` | **0.000040 m** |
| Convert area | `1017.0 mm² ÷ 10⁶` | **0.001017 m²** |

Substituting: `= 0.00004 m / (55.0 × 0.001017 m²)`

**R_bulk = 0.0007151 °C/W**

> BLT is the compressed bond line thickness after assembly, not the amount applied.

### Contact resistance (sink)

$$
R_{contact} = \frac{R''_{contact}}{A_{contact}}
$$

| Symbol | Meaning | Unit |
|---|---|---|
| `R_contact` | Lumped contact resistance | °C/W |
| `R″_contact` | Area-specific contact resistance | cm²·K/W |
| `A_contact` | Contact area | cm² |

**Working**

| Step | Expression | Result |
|---|---|---|
| Convert area | `1017.0 mm² ÷ 100` | **10.17 cm²** |

Substituting: `= 0.01 cm²·K/W / 10.17 cm²`

**R_c,sink = 0.0009833 °C/W**

> Estimated from TIM type. Depends on surface finish, flatness, and mounting pressure — override if measured.

### Case-to-sink resistance (total)

$$
R_{cs} = R_{c,die} + R_{bulk} + R_{c,sink}
$$

| Symbol | Meaning | Unit |
|---|---|---|
| `R_cs` | Total case-to-sink resistance | °C/W |
| `R_c,die` | Contact resistance at the die interface | °C/W |
| `R_bulk` | Conduction through the TIM layer | °C/W |
| `R_c,sink` | Contact resistance at the sink interface | °C/W |

Substituting: `= 0.00098 + 0.00072 + 0.00098`

**R_cs = 0.002682 °C/W**

> Contact terms often exceed the bulk term for thin, high-conductivity TIMs.

### Hydraulic diameter

$$
D_H = \frac{4A_c}{P} = \frac{2wh}{w+h}
$$

| Symbol | Meaning | Unit |
|---|---|---|
| `D_H` | Hydraulic diameter | m |
| `A_c` | Channel cross-sectional area | m² |
| `P` | Wetted perimeter | m |
| `w` | Channel width | m |
| `h` | Channel height | m |

**Working**

| Step | Expression | Result |
|---|---|---|
| Cross-section | `0.00020 × 0.00300` | **0.000000600 m²** |
| Perimeter | `2(0.00020 + 0.00300)` | **0.00640 m** |

Substituting: `= 2(0.00020)(0.00300)/(0.00020+0.00300)`

**D_H = 0.000375 m**

> Lets circular-pipe correlations apply to non-circular channels.

### Channel velocity

$$
u = \frac{\dot{V}}{N \cdot w \cdot h}
$$

| Symbol | Meaning | Unit |
|---|---|---|
| `u` | Mean velocity in one channel | m/s |
| `V̇` | Total volumetric flow rate | m³/s |
| `N` | Number of parallel channels | — |
| `w, h` | Channel width and height | m |

**Working**

| Step | Expression | Result |
|---|---|---|
| Convert flow | `2.0 L/min ÷ 60000` | **0.0000333 m³/s** |
| Area, one channel | `0.00020 × 0.00300` | **0.000000600 m²** |
| Total flow area | `0.000000600 × 212` | **0.00012720 m²** |

Substituting: `= 0.000033 m³/s / (212 × 0.00000060 m²)`

**u = 0.2621 m/s**

> Assumes uniform distribution across channels — verify in CFD, since maldistribution is the most common cold-plate failure.

### Reynolds number

$$
Re = \frac{\rho \, u \, D_H}{\mu}
$$

| Symbol | Meaning | Unit |
|---|---|---|
| `Re` | Reynolds number — ratio of inertial to viscous forces | — |
| `ρ` | Fluid density | kg/m³ |
| `u` | Mean velocity | m/s |
| `D_H` | Hydraulic diameter | m |
| `μ` | Dynamic viscosity | Pa·s |

**Working**

| Step | Expression | Result |
|---|---|---|
| Numerator | `1030.0 × 0.2621 × 0.000375` | **0.101219** |
| Divide by μ | `÷ 0.0011` | **92.0** |

Substituting: `= 1030.0 × 0.262 × 0.000375 / 0.0011`

**Re = 92.02 —**

> LAMINAR — no turbulence model needed in CFD

### Convection coefficient

$$
h = \frac{Nu \cdot k_{fluid}}{D_H}
$$

| Symbol | Meaning | Unit |
|---|---|---|
| `h` | Convection heat transfer coefficient | W/m²·K |
| `Nu` | Nusselt number | — |
| `k_fluid` | Fluid thermal conductivity | W/m·K |
| `D_H` | Hydraulic diameter | m |

Substituting: `= 5.39 × 0.5 / 0.000375`

**h = 7187 W/m²·K**

> The single number that determines how well the coolant removes heat from the wall.

### Fin efficiency

$$
m = \sqrt{\frac{2h}{k_{fin} t}}, \qquad \eta_{fin} = \frac{\tanh(mH)}{mH}
$$

| Symbol | Meaning | Unit |
|---|---|---|
| `η_fin` | Fin efficiency | — |
| `m` | Fin parameter | 1/m |
| `h` | Convection coefficient | W/m²·K |
| `k_fin` | Fin material thermal conductivity | W/m·K |
| `t` | Fin thickness | m |
| `H` | Fin height | m |

**Working**

| Step | Expression | Result |
|---|---|---|
| Fin parameter m | `√(2×7186.7 / (385.0×0.00015))` | **498.89 1/m** |
| Dimensionless mH | `498.89 × 0.0030` | **1.4967** |
| tanh(mH) | `tanh(1.4967)` | **0.9045** |

Substituting: `m = 498.9 1/m, mH = 1.497`

**η_fin = 0.6044 —**

> Below ~0.6, the fins are too tall or too thin — the tip is near fluid temperature and contributing little.

### Effective heat transfer area

$$
A_{eff} = \eta_{fin} \cdot (N \cdot 2 \cdot H \cdot L)
$$

| Symbol | Meaning | Unit |
|---|---|---|
| `A_eff` | Effective heat transfer area | m² |
| `η_fin` | Fin efficiency | — |
| `N` | Number of channels | — |
| `H` | Fin height | m |
| `L` | Flow length | m |

**Working**

| Step | Expression | Result |
|---|---|---|
| Area per fin (2 sides) | `2 × 0.0030 × 0.0339` | **0.000203 m²** |
| Geometric total | `× 212` | **0.04311 m²** |
| Derate by efficiency | `× 0.6044` | **0.02605 m²** |

Substituting: `= 0.604 × (212 × 2 × 0.0030 × 0.0339)`

**A_eff = 0.02605 m²**

> Geometric area 0.0431 m², derated by fin efficiency.

### Convective resistance

$$
R_{conv} = \frac{1}{h \cdot A_{eff}}
$$

| Symbol | Meaning | Unit |
|---|---|---|
| `R_conv` | Convective resistance | °C/W |
| `h` | Convection coefficient | W/m²·K |
| `A_eff` | Effective heat transfer area | m² |

Substituting: `= 1 / (7186.7 × 0.0261)`

**R_conv = 0.005341 °C/W**

> Surface-to-fluid resistance.

### Caloric resistance

$$
R_{cal} = \frac{1}{2 \, \dot{m} \, c_p}
$$

| Symbol | Meaning | Unit |
|---|---|---|
| `R_cal` | Caloric resistance (coolant heating) | °C/W |
| `ṁ` | Mass flow rate | kg/s |
| `c_p` | Specific heat capacity | J/kg·K |

Substituting: `= 1 / (2 × 0.0343 × 3800)`

**R_cal = 0.003832 °C/W**

> Factor of 2 approximates using mean coolant temperature. This is why raising flow rate helps even when h is adequate.

### Friction factor

$$
f = 64 / Re
$$

Substituting: `= 64 / 92`

**f = 0.6955 —**

> Laminar.

### Pressure drop

$$
\Delta P = f \cdot \frac{L}{D_H} \cdot \frac{\rho u^2}{2}
$$

| Symbol | Meaning | Unit |
|---|---|---|
| `ΔP` | Pressure drop across the channel | Pa |
| `f` | Darcy friction factor | — |
| `L` | Channel length | m |
| `D_H` | Hydraulic diameter | m |
| `ρ` | Fluid density | kg/m³ |
| `u` | Mean velocity | m/s |

**Working**

| Step | Expression | Result |
|---|---|---|
| Length ratio | `0.0339 / 0.000375` | **90.4** |
| Dynamic pressure | `1030.0 × 0.2621² / 2` | **35.37 Pa** |

Substituting: `= 0.6955 × (0.0339/0.000375) × (1030.0×0.262²/2)`

**ΔP = 2223 Pa**

> Straight-channel friction only. Minor losses from bends, inlet, and outlet are not included in this version.

## 3. Lever Analysis

| Lever | Change | R_available | Gain | Owner |
|---|---|---|---|---|
| Lower coolant inlet | 40 → 25 °C  (−15 °C) | 0.07467 | +0.02000 | Facility |
| Lower coolant inlet | 40 → 15 °C  (−25 °C) | 0.08800 | +0.03333 | Facility |
| Raise junction limit | 90 → 100 °C | 0.06800 | +0.01333 | Silicon vendor |
| Reduce Rjc | 0.0120 → 0.0060 °C/W  (halved) | 0.06067 | +0.00600 | Silicon / package team |
| Reduce Rjc | 0.0120 → 0.0084 °C/W  (−30%) | 0.05827 | +0.00360 | Silicon / package team |
| Reduce power density | Same power, larger area (chiplet, larger die, multi-package) | 0.05467 | — | Architecture |

## 4. Selected Geometry

| Parameter | Value |
|---|---|
| Channel width | 0.2 mm |
| Channel height | 3.0 mm |
| Fin thickness | 0.15 mm |
| Base thickness | 1.0 mm |
| Channel count | 212 |
| Fin array width | 74.4 mm (74.2 used) |
| Fin array length | 33.9 mm |
| Aspect ratio | 15.0:1 |
| Flow rate | 2.0 L/min |
| Reynolds | 92 (laminar) |
| Nusselt | 5.39 |
| h | 7187 W/m²·K |
| Fin efficiency | 0.604 |
| R_base | 0.00103 °C/W |
| R_sa | 0.00917 °C/W |
| Pressure drop | 2.22 kPa |
| Pump power | 0.1235 W |

**PASSES** — Tj = 58.7 °C against a 90.0 °C limit, margin 31.3 °C.

## 5. Limitations

- First-pass sizing using correlations, not optimisation.
- Pressure drop is straight-channel friction only; minor losses can add 20–50%.
- Contact resistances are estimates by TIM type.
- Shah & London table extends to aspect ratio 8; above that Nu is interpolated and approximate.
- Uniform flow distribution assumed; verify in CFD.
- The 45° spreading rule is a heuristic.

---

*Generated by Thermal Design Advisor. Validate in simulation before committing to hardware.*
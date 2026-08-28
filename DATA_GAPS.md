# Data Gaps Register

Every number in this tool that is currently an **engineering estimate**
rather than a sourced value, ranked by how much it affects the result.

This exists because the tool carries your name. A reviewer who finds an
unsourced number you have not flagged will discount everything else.
A reviewer who sees this register will trust the rest.

---

## How to read this

```
IMPACT      how much the output changes if the value is wrong
CONFIDENCE  how sure we are of the current estimate
WHERE       the file and constant to edit
SOURCES     where to find the real number
```

---

# TIER 1 — High impact, verify first

These change the answer materially. Fix these before publishing.

---

## 1.1 TIM contact resistance

**REVISED following industry review — see note at the end of this
section.**

**Current values** (`data.py :: TIM_LIBRARY`, field `R_contact`)

| TIM | cm²·K/W per interface | Attach method |
|---|---|---|
| Thermal paste | 0.10 | pressed |
| Premium paste | 0.08 | pressed |
| Thermal pad | 0.15 | pressed |
| Graphite | 0.12 | pressed |
| Liquid metal | 0.005 | wetted |
| Solder | 0.001 | metallurgical |

**Impact:** MEDIUM-HIGH for pressed interfaces, LOW for bonded ones.
Applied at two interfaces, so it doubles. For a pressed interface with a
thin high-conductivity material, the contact terms can rival the bulk
term. For a bonded joint they should not.

**Confidence:** LOW for the absolute values, MEDIUM-HIGH for the relative
ordering between attach methods. These remain engineering estimates, not
vendor-measured data.

**Why it is hard:** contact resistance is not a material property. It
depends on surface roughness, flatness, mounting pressure, void
fraction, and how the material was applied. Datasheets usually quote
bulk conductivity only.

**Where to look:**
- Indium Corporation datasheets — they publish interfacial data
- Honeywell PTM series application notes
- Shin-Etsu thermal datasheets
- Remsburg, *Thermal Design of Electronic Equipment*, contact resistance
  chapter

**How to improve:** measure it (JEDEC JESD51-14 dual-interface gives
R_jc; back out the contact term from a known BLT), or take vendor data at
a specified mounting pressure.

---

### Revision note — attach method matters

The original model applied a single per-interface contact resistance
regardless of how the TIM was attached. Solder was assigned
0.01 cm²·K/W, which made the contact terms 73% of R_cs.

An industry contact reviewing the tool pointed out that for a properly
bonded solder TIM1, the contact resistance should not dominate the
case-to-sink term — and that a result showing otherwise suggests
checking the setup rather than accepting the number.

That is correct, and the reasoning is physical. Contact resistance
exists because air is trapped in the roughness between two surfaces
pressed together. A reflowed solder joint is a metallurgical bond: the
material melts and bonds to both faces, so there is no trapped air to
displace. Treating it like a pressed interface overstates the term
substantially.

The model now scales the contact term by attach method:

| | Contact share of R_cs | Predicted Tj | vs CFD (57.84 °C) |
|---|---|---|---|
| Before | 73% | 59.97 °C | +2.13 °C (3.7%) |
| After | 22% | 58.64 °C | +0.80 °C (1.4%) |

**A caution on reading that improvement.** The CFD model represented the
TIM as a solid body with coupled interfaces, which implicitly assumes a
perfect bond and no contact resistance at all. The revision therefore
made the analytical model and the CFD model consistent in their physical
assumption. The closer agreement reflects that consistency rather than
independently demonstrating higher accuracy.

The remaining gap in the model is that TIM1 (die to lid or cold plate)
and TIM2 (lid to cold plate) are collapsed into a single layer. A
package with an integrated heat spreader has two distinct interfaces
with different attach methods, and the tool does not currently
distinguish them.

---

## 1.2 Manufacturing limits — channel width floor

**Current value** (`optimize.py :: LIMITS["w_min"]`) — **0.15 mm**

**Impact:** HIGH. This is the lower bound of the search space, and the
search frequently lands on it. If the true floor is 0.20 mm, the tool is
proposing geometry that cannot be built.

**Confidence:** LOW. Came from an unsourced text describing a "clogging
limit". The reasoning is plausible — coolant carries particulate even
with filtration — but the specific number is not verified.

**Where to look:**
- Kandlikar, *Heat Transfer and Fluid Flow in Minichannels and
  Microchannels* — defines the channel size classifications
- Cold plate manufacturer capability: Boyd, Wakefield-Vette, Aavid,
  Lytron — their published minimum channel dimensions
- Skiving and diffusion bonding process limits from vendors
- Ask Ali: what is the smallest channel AMD actually specifies?

---

## 1.3 Aspect ratio ceiling

**Current value** (`optimize.py :: LIMITS["AR_max"]`) — **20**

**Impact:** HIGH, and it interacts with a correlation limit. The Shah &
London table stops at AR = 8. Between 8 and 20 the tool interpolates
toward the parallel-plate limit and flags the result as approximate —
which is precisely the range industry operates in.

**Confidence:** MEDIUM on the structural limit, LOW on the Nusselt values
above 8.

**Two separate problems:**

1. *Structural* — at what aspect ratio do fins deform under loop
   pressure? This depends on material, pressure, and fin thickness, so a
   single number is a simplification.

2. *Correlation* — the interpolation above AR 8 is a guess. Real
   fully-developed Nusselt values for AR 10–20 exist in the literature.

**Where to look:**
- Shah & London (1978) — the full book has more aspect ratios than the
  commonly reproduced table
- Kandlikar — microchannel Nusselt correlations at high aspect ratio
- Structural: FEA of the fin under pressure, or vendor guidance

---

## 1.4 Air heat sink volumetric resistance

**Current values** (`data.py :: VOLUMETRIC_RESISTANCE`)

| Regime | cm³·°C/W |
|---|---|
| Natural convection | 80 |
| Forced, low speed | 30 |
| Forced, typical | 20 |
| Forced, high speed | 12 |

**Impact:** MEDIUM-HIGH. This decides the air-versus-liquid
recommendation. If the figures are optimistic, the tool will recommend
air for problems that need liquid.

**Confidence:** LOW. Came from an unsourced text. The concept is real and
widely used, but these specific numbers are not verified.

**Where to look:**
- Remsburg — heat sink volumetric performance
- Simons, R.E., *Electronics Cooling* magazine articles on volumetric
  resistance
- Heat sink vendor selection charts (Aavid, Wakefield) — back out the
  figure from published R_sa versus volume

---

# TIER 2 — Moderate impact

---

## 2.1 The 45° spreading rule

**Current implementation** (`optimize.py :: evaluate()`)

```
L_fin = √A_die + 2δ
```

**Impact:** MEDIUM. Sets the fin footprint, which sets total heat
transfer area. Get it wrong and area is over- or under-estimated
proportionally.

**Confidence:** MEDIUM. This is a genuinely widespread engineering
heuristic. But real spreading angle depends on the ratio of base
conductivity to the convection coefficient below it, and on the
source-to-sink area ratio. It is not always 45°.

**Better approach available:** analytical spreading resistance
correlations exist that account for these properly.

**Where to look:**
- Lee, Song, Au & Moran — spreading resistance correlations, widely cited
- Yovanovich — spreading resistance in compound structures
- Incropera, *Fundamentals of Heat and Mass Transfer* — constriction and
  spreading resistance

---

## 2.2 Fin efficiency floor

**Current value** (`optimize.py :: LIMITS["eta_fin_min"]`) — **0.60**

**Impact:** MEDIUM. Rejects a large fraction of candidates — in test runs
it was the single most common rejection reason.

**Confidence:** MEDIUM-HIGH. You supplied this from industry experience
(60–70% typical), which is the best-sourced number in the tool.

**Note:** this is a design *convention*, not a physical limit. A fin at
55% efficiency still works; it just wastes material. Worth documenting as
a policy rather than a constraint.

---

## 2.3 Pump efficiency

**Current value** (`core.pumping_power()`, default) — **0.60**

**Impact:** LOW-MEDIUM. Scales the reported pump power linearly but does
not affect the thermal result or the geometry selection at all.

**Confidence:** MEDIUM. 60% is reasonable for a small centrifugal pump,
but real efficiency varies strongly with operating point on the pump
curve.

**Improvement:** take it from the actual pump curve at the computed
operating point, rather than assuming a constant.

---

## 2.4 Heat flux screening bands

**Current values** (`data.py :: HEAT_FLUX_BANDS`)

```
< 20 W/cm²    air very likely
20–50         air with good design
50–100        liquid indicated
> 100         liquid required
```

**Impact:** MEDIUM. First-pass screen only; the rigorous gate is the
R_sa,allowable calculation, so an error here is caught downstream.

**Confidence:** MEDIUM. You reviewed these and confirmed they match
industry practice, which is the best validation available short of a
citation.

---

# TIER 3 — Low impact or already sound

---

## 3.1 Fluid properties

**Current values** (`data.py :: FLUIDS`)

**Confidence:** HIGH for water — these are standard tabulated values.
MEDIUM for the glycol mixture, which varies by concentration and vendor.

**Action:** low priority. Verify the glycol figures against a coolant
datasheet if you use that option seriously.

---

## 3.2 Material conductivities

**Confidence:** HIGH. Copper 385, aluminium 205 W/m·K are standard.

**Minor caveat:** specific alloys differ. Al 6063 is 201; Al 6061 is
about 167. If alloy matters, add the specific grades.

---

## 3.3 Shah & London table values

**Current values** (`core.py :: NU_RECT_TABLE`)

**Confidence:** MEDIUM-HIGH. Transcribed from a screenshot you supplied,
and cross-checked against my recollection — they matched at AR 1, 2, 4,
and 8.

**Action:** verify against the original book or Incropera before
publishing. It is a five-minute check and removes a category of doubt.

---

## 3.4 Base plate thickness range

**Current values** (`optimize.py :: GRID["delta"]`) — 1.0 to 3.0 mm

**Confidence:** MEDIUM. Plausible, but the lower bound is a structural
question that depends on loop pressure and plate span.

---

# Priority order for improvement

If you fix nothing else, fix these three:

```
1. TIM contact resistance      dominates R_cs, currently unsourced
2. Channel width floor          bounds the search, search lands on it
3. Aspect ratio + Nusselt >8    the range industry actually uses
```

---

# Questions worth asking Ali

These are genuinely technical, show you are doing serious work, and give
him something concrete to answer rather than a vague catch-up:

1. What interfacial resistance does AMD assume for solder TIM in
   first-order thermal budgets?
2. What is the smallest channel width you would specify for a production
   cold plate, and what drives that floor — manufacturing or
   reliability?
3. Do you use aspect ratios above 10 in practice, and what Nusselt
   correlation do you trust in that range?
4. For first-pass sizing before CFD, what volumetric resistance figure
   do you use to decide air versus liquid?

---

# How to record improvements

When you replace an estimate with a sourced value, mark it in `data.py`:

```python
"R_contact": 0.008,   # SOURCED: Indium Corp datasheet 2026, 100 psi
```

versus

```python
"R_contact": 0.01,    # ESTIMATE: unverified, see DATA_GAPS.md 1.1
```

That distinction is what turns a script into an engineering tool.

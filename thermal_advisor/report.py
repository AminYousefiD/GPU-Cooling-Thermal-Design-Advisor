"""
report.py — Export the design session as a comprehensive document.

Produces a self-contained HTML file with LaTeX rendered via KaTeX, and a
Markdown version for GitHub. Both include the educational content, the
full calculation chain, the lever analysis, the geometry proposal with
its trade-offs, the manufacturing specification, and the CFD setup.

The intent is a design document, not a printout of numbers.
"""

import datetime
import html

from . import data as _d
from . import guidance as _g
from .core import Step


def _e(t):
    return html.escape(str(t))


_HEAD = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Thermal Design Report</title>
<link rel="stylesheet"
  href="https://cdn.jsdelivr.net/npm/katex@0.16.9/dist/katex.min.css">
<script defer
  src="https://cdn.jsdelivr.net/npm/katex@0.16.9/dist/katex.min.js"></script>
<script defer
  src="https://cdn.jsdelivr.net/npm/katex@0.16.9/dist/contrib/auto-render.min.js"
  onload="renderMathInElement(document.body,{delimiters:[
    {left:'$$',right:'$$',display:true}]});"></script>
<style>
:root{--bg:#fbfcfd;--card:#fff;--line:#e3e8ee;--ink:#1a2332;--dim:#657a91;
      --accent:#1a5fb4;--good:#1a7f4b;--warn:#a86800;--bad:#a02020;
      --code:#f4f6f9;--teach:#f0f6ff}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);
  font:16px/1.7 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif}
.wrap{max-width:920px;margin:0 auto;padding:0 24px 80px}
header{background:linear-gradient(135deg,#0f2942,#1a5fb4);color:#fff;
  padding:52px 24px 44px;margin-bottom:8px}
header h1{margin:0 0 8px;font-size:34px;letter-spacing:-.3px}
header p{margin:0;opacity:.88;font-size:15px}
nav{background:#0f2942;padding:12px 24px;margin-bottom:32px}
nav .wrap{padding:0;display:flex;gap:18px;flex-wrap:wrap}
nav a{color:#9fc4e8;text-decoration:none;font-size:13.5px}
nav a:hover{color:#fff}
h2{font-size:26px;margin:52px 0 10px;padding-bottom:11px;
   border-bottom:2px solid var(--accent)}
h3{font-size:19px;margin:34px 0 12px;color:var(--accent)}
h4{font-size:16.5px;margin:0 0 12px}
.summary{background:var(--card);border:1px solid var(--line);
  border-radius:10px;padding:18px 24px;margin:20px 0}
.summary table{width:100%;border-collapse:collapse}
.summary td{padding:8px 0;border-bottom:1px solid var(--line)}
.summary td:first-child{color:var(--dim);width:48%}
.summary td:last-child{font-weight:600;text-align:right}
.summary tr:last-child td{border-bottom:none}
.teach{background:var(--teach);border:1px solid #cfe2f7;
  border-left:3px solid var(--accent);border-radius:8px;
  padding:18px 24px;margin:20px 0}
.teach h4{color:var(--accent)}
.teach .lbl{font-size:11.5px;text-transform:uppercase;letter-spacing:.8px;
  color:var(--dim);font-weight:700;margin:14px 0 5px}
.teach .lbl:first-of-type{margin-top:0}
.teach code{background:#e2edfa;padding:2px 6px;border-radius:4px;
  font-size:13.5px}
.teach pre{background:#e2edfa;padding:10px 14px;border-radius:6px;
  overflow-x:auto;font-size:13.5px;margin:6px 0}
.warn-box{background:#fdf6e7;border:1px solid #e8d09a;
  border-left:3px solid var(--warn);border-radius:6px;padding:12px 16px;
  margin:12px 0;font-size:14.5px;color:#6b4700}
.calc{background:var(--card);border:1px solid var(--line);
  border-left:3px solid var(--accent);border-radius:8px;
  padding:20px 24px;margin:18px 0}
.eq{background:var(--code);border-radius:6px;padding:14px 18px;
  margin:12px 0;overflow-x:auto;text-align:center}
.lbl{font-size:11.5px;text-transform:uppercase;letter-spacing:.8px;
  color:var(--dim);margin:16px 0 6px;font-weight:700}
table.sym{width:100%;border-collapse:collapse;font-size:14.5px}
table.sym td{padding:5px 10px 5px 0;vertical-align:top}
table.sym td:first-child{font-family:ui-monospace,Menlo,monospace;
  font-weight:600;white-space:nowrap;width:115px}
table.sym td:last-child{color:var(--dim);white-space:nowrap;
  text-align:right;font-size:13px}
table.work{width:100%;border-collapse:collapse;font-size:14.5px;
  background:var(--code);border-radius:6px}
table.work td{padding:7px 12px;border-bottom:1px solid var(--line)}
table.work tr:last-child td{border-bottom:none}
table.work td:nth-child(2){font-family:ui-monospace,Menlo,monospace;
  color:var(--dim);font-size:13px}
table.work td:last-child{text-align:right;font-weight:600}
table.data{width:100%;border-collapse:collapse;font-size:14.5px;margin:14px 0}
table.data th{background:#0f2942;color:#fff;padding:9px 12px;
  text-align:left;font-size:13px}
table.data td{padding:8px 12px;border-bottom:1px solid var(--line)}
table.data tr:nth-child(even) td{background:#f7f9fc}
.sub{font-family:ui-monospace,Menlo,monospace;font-size:13.5px;
  color:var(--dim);margin:10px 0}
.res{background:#eef6ff;border:1px solid #c5dcf5;border-radius:6px;
  padding:12px 16px;margin:14px 0;font-size:17px;font-weight:700;
  color:var(--accent)}
.note{color:var(--dim);font-size:14.5px;font-style:italic;margin-top:12px;
  padding-left:14px;border-left:2px solid var(--line)}
.verdict{border-radius:10px;padding:22px 26px;margin:26px 0;font-size:16px}
.verdict.pass{background:#e9f7ef;border:1px solid #a8dfc1;color:var(--good)}
.verdict.warn{background:#fdf5e3;border:1px solid #e8d09a;color:var(--warn)}
.verdict.fail{background:#fdecea;border:1px solid #f0b7b2;color:var(--bad)}
.opt{background:var(--card);border:1px solid var(--line);border-radius:8px;
  padding:18px 22px;margin:16px 0}
.opt.sel{border:2px solid var(--good);background:#f6fdf9}
.opt h4{color:var(--accent)}
.opt .tag{display:inline-block;background:var(--good);color:#fff;
  font-size:11px;padding:3px 9px;border-radius:10px;margin-left:8px;
  vertical-align:middle}
ul.check{list-style:none;padding-left:0}
ul.check li{padding:7px 0 7px 30px;position:relative;color:var(--dim)}
ul.check li:before{content:"\\2610";position:absolute;left:6px;
  color:var(--accent);font-size:17px}
footer{margin-top:64px;padding-top:26px;border-top:1px solid var(--line);
  color:var(--dim);font-size:13.5px}
@media print{header,nav{background:#0f2942!important;
  -webkit-print-color-adjust:exact}.calc,.opt,.teach{break-inside:avoid}}
</style></head><body>
"""


def _teach_html(g) -> str:
    o = ['<div class="teach">', f'<h4>{_e(g.title)}</h4>']
    o.append('<div class="lbl">What it is</div>')
    o.append(f'<p>{_e(g.what)}</p>')
    o.append('<div class="lbl">Why it matters</div>')
    o.append(f'<p>{_e(g.why)}</p>')
    if g.how:
        o.append('<div class="lbl">How it is used</div>')
        o.append(f'<pre>{_e(g.how)}</pre>')
    if g.ranges:
        o.append('<div class="lbl">Typical values</div>')
        o.append('<table class="sym">')
        for label, meaning in g.ranges:
            o.append(f'<tr><td>{_e(label)}</td><td>{_e(meaning)}</td>'
                     f'<td></td></tr>')
        o.append('</table>')
    if g.warning:
        o.append(f'<div class="warn-box"><strong>Watch out.</strong> '
                 f'{_e(g.warning)}</div>')
    o.append('</div>')
    return "\n".join(o)


def _calc_html(step: Step) -> str:
    o = ['<div class="calc">', f'<h4>{_e(step.name)}</h4>']
    if step.latex:
        o.append(f'<div class="eq">$${step.latex}$$</div>')
    else:
        o.append(f'<div class="eq"><code>{_e(step.formula)}</code></div>')
    if step.symbols:
        o.append('<div class="lbl">Where</div><table class="sym">')
        for sym, meaning, unit in step.symbols:
            u = _e(unit) if unit and unit not in ("—", "-") else ""
            o.append(f'<tr><td>{_e(sym)}</td><td>{_e(meaning)}</td>'
                     f'<td>{u}</td></tr>')
        o.append('</table>')
    if step.intermediate:
        o.append('<div class="lbl">Working</div><table class="work">')
        for label, expr, res in step.intermediate:
            o.append(f'<tr><td>{_e(label)}</td><td>{_e(expr)}</td>'
                     f'<td>{_e(res)}</td></tr>')
        o.append('</table>')
    if step.substitution:
        o.append(f'<div class="lbl">Substituting</div>'
                 f'<div class="sub">{_e(step.substitution)}</div>')
    o.append(f'<div class="res">{_e(step.symbol)} = '
             f'{step.value:.4g} {_e(step.unit)}</div>')
    if step.note:
        o.append(f'<div class="note">{_e(step.note)}</div>')
    o.append('</div>')
    return "\n".join(o)


def _dtable(rows, headers=None) -> str:
    o = ['<table class="data">']
    if headers:
        o.append('<tr>' + ''.join(f'<th>{_e(h)}</th>' for h in headers)
                 + '</tr>')
    for r in rows:
        o.append('<tr>' + ''.join(f'<td>{_e(c)}</td>' for c in r) + '</tr>')
    o.append('</table>')
    return "\n".join(o)


def build_html(p) -> str:
    c = getattr(p, "selected", None)
    fluid = _d.FLUIDS[p.fluid_key]
    tim = _d.TIM_LIBRARY[p.tim_key]
    now = datetime.datetime.now().strftime("%d %B %Y, %H:%M")

    o = [_HEAD]
    o.append('<header><div class="wrap"><h1>Thermal Design Report</h1>'
             f'<p>Cold plate sizing, trade-off analysis, and CFD handoff '
             f'&middot; {now}</p></div></header>')
    o.append('<nav><div class="wrap">'
             '<a href="#problem">Problem</a>'
             '<a href="#budget">Thermal budget</a>'
             '<a href="#levers">Lever analysis</a>'
             '<a href="#interface">Interface</a>'
             '<a href="#geometry">Geometry</a>'
             '<a href="#pump">Pump</a>'
             '<a href="#cfd">CFD setup</a>'
             '<a href="#formulas">Formulas</a>'
             '<a href="#limits">Limitations</a>'
             '</div></nav>')
    o.append('<div class="wrap">')

    # ---------------- Problem ----------------
    o.append('<h2 id="problem">1. Problem Definition</h2>')
    o.append('<div class="summary"><table>')
    for k, v in [
        ("Power to dissipate", f"{p.Q} W"),
        ("Junction temperature limit", f"{p.Tj_max} °C"),
        ("Coolant inlet temperature", f"{p.T_in} °C"),
        ("Die area", f"{p.A_die_mm2} mm²"),
        ("Available footprint", f"{p.footprint_mm2} mm²"),
        ("Junction-to-case resistance", f"{p.Rjc} °C/W"),
        ("Thermal interface material", tim["name"]),
        ("Coolant", fluid.name),
        ("Cold plate material", _d.SOLIDS[p.solid_key]["name"]),
    ]:
        o.append(f'<tr><td>{_e(k)}</td><td>{_e(v)}</td></tr>')
    o.append('</table></div>')

    o.append('<h3>Understanding the inputs</h3>')
    for guide in (_g.POWER, _g.TJ_MAX, _g.T_IN, _g.A_DIE, _g.RJC):
        o.append(_teach_html(guide))

    # ---------------- Budget ----------------
    o.append('<h2 id="budget">2. Thermal Budget</h2>')
    o.append(_teach_html(_g.CONCEPTS["thermal_budget"]))
    o.append(_teach_html(_g.CONCEPTS["heat_flux"]))

    s1 = {"Thermal budget", "Maximum allowable total resistance",
          "Heat flux at die"}
    for st in p.log:
        if st.name in s1:
            o.append(_calc_html(st))

    o.append('<div class="summary"><table>')
    o.append(f'<tr><td>R_available (after Rjc)</td>'
             f'<td>{p.R_available:.5f} °C/W</td></tr>')
    o.append('</table></div>')
    o.append('<p class="note">This is the budget that R_cs (the interface), '
             'R_base (the plate), and R_sa (the fins) must all fit inside. '
             'Rjc is fixed by the package and has already been deducted.</p>')

    # ---------------- Levers ----------------
    if p.levers:
        o.append('<h2 id="levers">3. Lever Analysis</h2>')
        o.append('<p>Only four variables exist in '
                 'R_available = (Tj_max − T_in)/Q − Rjc. This quantifies '
                 'what each intervention is worth and who owns it — useful '
                 'even when the design closes comfortably.</p>')
        rows = []
        for lv in p.levers:
            gain = f"+{lv.delta:.5f}" if lv.delta > 0 else "—"
            rows.append([lv.name, lv.change, f"{lv.R_new:.5f}", gain,
                         lv.owner])
        o.append(_dtable(rows, ["Lever", "Change", "R_available",
                                "Gain", "Owner"]))
        from .diagnose import rank_levers
        best = rank_levers(p.levers)
        if best:
            o.append(f'<div class="verdict pass"><strong>Strongest lever: '
                     f'{_e(best.name)}</strong> ({_e(best.change)}) — worth '
                     f'{best.delta:.5f} °C/W.<br><br>{_e(best.cost)}</div>')

    # ---------------- Interface ----------------
    o.append('<h2 id="interface">4. Interface Resistance</h2>')
    o.append(_teach_html(_g.TIM_SELECT))
    o.append(_teach_html(_g.BLT))
    s2 = {"Contact resistance (die)", "TIM bulk conduction resistance",
          "Contact resistance (sink)", "Case-to-sink resistance (total)"}
    for st in p.log:
        if st.name in s2:
            o.append(_calc_html(st))

    # ---------------- Geometry ----------------
    o.append('<h2 id="geometry">5. Geometry Design</h2>')
    o.append('<p>This is the inverse problem: rather than checking a '
             'guessed geometry, the tool searches the manufacturable design '
             'space for geometries meeting the resistance target.</p>')
    for guide in (_g.BASE_THICKNESS, _g.CHANNEL_WIDTH, _g.CHANNEL_HEIGHT,
                  _g.FIN_THICKNESS, _g.ASPECT_RATIO, _g.FLOW_RATE):
        o.append(_teach_html(guide))

    o.append('<h3>Concepts applied in the search</h3>')
    for key in ("reynolds", "entry_length", "fin_efficiency", "caloric"):
        o.append(_teach_html(_g.CONCEPTS[key]))

    if p.search_report:
        r = p.search_report
        o.append('<h3>Search outcome</h3>')
        o.append(f'<p>Evaluated <strong>{r.total_tried}</strong> '
                 f'combinations; <strong>{r.passed}</strong> met every '
                 f'constraint.</p>')
        from .diagnose import summarise_rejections
        rows = summarise_rejections(r.rejections, r.total_tried)
        if rows:
            o.append(_dtable(rows, ["Rejection reason", "Count", "Share"]))

    if c:
        o.append('<h3>Selected geometry</h3>')
        o.append('<div class="opt sel">')
        o.append('<h4>Design specification<span class="tag">SELECTED</span>'
                 '</h4>')
        o.append(_dtable([
            ["Channel width (w)", f"{c.w} mm"],
            ["Channel height (H)", f"{c.h} mm"],
            ["Fin thickness (t)", f"{c.t} mm"],
            ["Base thickness (δ)", f"{c.delta} mm"],
            ["Fin pitch (w+t)", f"{c.w + c.t:.2f} mm"],
            ["Channel count (N)", f"{c.n}"],
            ["Fin array width", f"{c.W_fin:.1f} mm "
                                f"({c.width_used:.1f} mm occupied)"],
            ["Fin array length (flow)", f"{c.L_fin:.1f} mm"],
            ["Aspect ratio (H/w)", f"{c.AR:.1f} : 1"],
            ["Flow rate", f"{c.flow} L/min"],
        ], ["Parameter", "Value"]))
        o.append('</div>')

        o.append('<h3>Computed performance</h3>')
        o.append(_dtable([
            ["Hydraulic diameter", f"{c.D_H*1000:.4f} mm"],
            ["Channel velocity", f"{c.u:.4f} m/s"],
            ["Reynolds number", f"{c.Re:.0f} ({c.regime})"],
            ["Thermal entry parameter x*", f"{c.x_star:.5f}"
                + (" — developing" if c.developing else " — fully developed")],
            ["Nusselt number", f"{c.Nu:.2f}"
                + (" (interpolated, AR > 8)" if c.Nu_approx else "")],
            ["Convection coefficient", f"{c.h_conv:.0f} W/m²·K"],
            ["Fin efficiency", f"{c.eta_fin:.3f}"],
            ["Effective area", f"{c.A_eff:.5f} m²"],
            ["R_base", f"{c.R_base:.5f} °C/W"],
            ["R_conv", f"{c.R_conv:.5f} °C/W"],
            ["R_caloric", f"{c.R_cal:.5f} °C/W"],
            ["R_sa (total)", f"{c.R_sa:.5f} °C/W"],
            ["Friction factor", f"{c.f:.5f}"],
            ["Pressure drop", f"{c.dP:.0f} Pa ({c.dP/1000:.2f} kPa)"],
        ], ["Quantity", "Value"]))

        margin = c.margin
        cls = "pass" if margin >= 5 else ("warn" if margin >= 0 else "fail")
        word = ("PASSES" if margin >= 5 else
                ("PASSES — margin thin" if margin >= 0 else "FAILS"))
        o.append(f'<div class="verdict {cls}"><strong>{word}</strong><br>'
                 f'Predicted junction temperature '
                 f'<strong>{c.Tj:.1f} °C</strong> against a limit of '
                 f'{p.Tj_max} °C — margin <strong>{margin:.1f} °C</strong>.'
                 f'<br><br>Tj = T_in + Q(Rjc + R_cs + R_base + R_sa) = '
                 f'{p.T_in} + {p.Q}({p.Rjc:.5f} + {p.Rcs.value:.5f} + '
                 f'{c.R_base:.5f} + {c.R_sa:.5f})</div>')

        if c.Nu_approx:
            o.append(f'<div class="warn-box"><strong>Correlation limit.</strong> '
                     f'Aspect ratio {c.AR:.1f} exceeds the Shah &amp; London '
                     f'tabulated range (max 8). The Nusselt number was '
                     f'interpolated toward the parallel-plate limit and '
                     f'should be treated as approximate. This is a genuine '
                     f'correlation limitation, not a code error — confirm '
                     f'in CFD.</div>')

    # ---------------- Pump ----------------
    if c:
        o.append('<h2 id="pump">6. Pump Selection</h2>')
        o.append('<p>A pump is specified by its operating point — the '
                 'pressure it must deliver at the required flow.</p>')
        o.append(_dtable([
            ["Flow rate", f"{c.flow} L/min ({c.flow/60000:.7f} m³/s)"],
            ["Pressure rise required", f"{c.dP:.0f} Pa "
                                       f"({c.dP/1000:.2f} kPa)"],
            ["Hydraulic power (ΔP × V̇)", f"{c.P_hyd:.4f} W"],
            ["Pump power at 60% efficiency", f"{c.P_pump:.4f} W"],
        ], ["Quantity", "Value"]))
        o.append('<div class="eq">$$P_{hydraulic} = \\Delta P \\cdot '
                 '\\dot{V} \\qquad P_{pump} = \\frac{P_{hydraulic}}'
                 '{\\eta_{pump}}$$</div>')
        o.append('<p class="note">Efficiency divides, it does not multiply. '
                 'A pump has bearing friction, internal leakage, and '
                 'hydraulic losses, so electrical power drawn always exceeds '
                 'the useful power delivered to the fluid.</p>')
        o.append('<div class="warn-box"><strong>Size with margin.</strong> '
                 'Pressure drop here covers straight-channel friction only. '
                 'Entrance and exit losses, bends, and manifold distribution '
                 'can add 20–50% in a real plate. Confirm against the '
                 'manufacturer pump curve.</div>')

    # ---------------- CFD ----------------
    if c:
        o.append('<h2 id="cfd">7. CFD Setup</h2>')
        m_dot = c.flow / 60000.0 * fluid.rho

        o.append('<h3>Geometry to build</h3>')
        o.append(_dtable([
            ["Base plate", f"{c.W_fin:.1f} (W) × {c.L_fin:.1f} (L) × "
                           f"{c.delta} mm"],
            ["Material", _d.SOLIDS[p.solid_key]["name"]],
            ["Channels", f"{c.n} × ({c.w} mm wide × {c.h} mm deep)"],
            ["Fin thickness", f"{c.t} mm"],
            ["Fin pitch", f"{c.w + c.t:.2f} mm"],
            ["Array width occupied", f"{c.width_used:.1f} mm of "
                                     f"{c.W_fin:.1f} mm"],
            ["Channel length (flow)", f"{c.L_fin:.1f} mm"],
        ], ["Item", "Specification"]))
        o.append(f'<p class="note">Channel length ({c.L_fin:.1f} mm) '
                 f'follows the 45° spreading rule from the die. Array '
                 f'width ({c.W_fin:.1f} mm) comes from the available '
                 f'footprint and determines the channel count: '
                 f'{c.n} channels at {c.w + c.t:.2f} mm pitch occupy '
                 f'{c.width_used:.1f} mm.</p>')

        o.append('<h3>Physics</h3>')
        if c.Re < 2300:
            o.append(f'<div class="verdict pass"><strong>Laminar — do NOT '
                     f'enable a turbulence model.</strong><br>Re = '
                     f'{c.Re:.0f}, well below 2300. Applying a turbulence '
                     f'model here adds spurious eddy viscosity and will '
                     f'overpredict heat transfer.</div>')
            mesh = ('No y+ constraint applies. Still resolve the near-wall '
                    'region — aim for at least 8–10 cells across the '
                    'channel half-width to capture the thermal gradient.')
        else:
            o.append('<div class="verdict pass"><strong>Turbulent — use '
                     'SST k-ω.</strong><br>Blends k-ω near the wall with '
                     'k-ε in the free stream, with a shear stress limiter '
                     'that predicts separation correctly.</div>')
            mesh = 'Target y+ ≈ 1 at all heated walls.'
        o.append(f'<h3>Mesh</h3><p>{_e(mesh)}</p>')
        for st in p.log:
            if st.name.startswith("First cell height"):
                o.append(_calc_html(st))

        o.append('<h3>Boundary conditions</h3>')
        o.append(_dtable([
            ["Inlet", f"velocity {c.u:.4f} m/s at {p.T_in} °C"],
            ["Inlet (alternative)", f"mass flow {m_dot:.5f} kg/s"],
            ["Outlet", "pressure outlet, 0 Pa gauge"],
            ["Die surface", f"heat flux {p.q_flux.value*1e4:.0f} W/m²"],
            ["External walls", "adiabatic"],
            ["Solid–fluid interface", "coupled (conjugate heat transfer)"],
            ["Solver", "pressure-based, steady, energy ON"],
            ["Convergence", "1e-6 energy, 1e-4 continuity and momentum"],
        ], ["Boundary", "Setting"]))
        o.append('<div class="warn-box"><strong>Use a real power map.</strong> '
                 'A uniform heat flux computes an average and will pass on '
                 'paper while the real hot spot fails.</div>')

        dT_cool = p.Q / (m_dot * fluid.cp)
        o.append('<h3>Compare your CFD against these</h3>')
        o.append(_dtable([
            ["Junction temperature", f"{c.Tj:.1f} °C"],
            ["Pressure drop", f"{c.dP:.0f} Pa"],
            ["Convection coefficient", f"{c.h_conv:.0f} W/m²·K"],
            ["Coolant temperature rise", f"{dT_cool:.1f} °C"],
            ["Fin efficiency", f"{c.eta_fin:.3f}"],
        ], ["Quantity", "Predicted"]))
        o.append('<p class="note">If CFD disagrees by more than about 20%, '
                 'one of them is wrong. Check contact resistance and '
                 'boundary conditions first — they are the most commonly '
                 'idealised in a model and the most commonly wrong in '
                 'reality.</p>')

        o.append('<h3>Post-processing checklist</h3><ul class="check">')
        for item in [
            "Energy balance closes: heat in equals heat carried out",
            "Per-channel flow uniformity — maldistribution starves far "
            "channels and creates hot spots the average hides",
            "Actual y+ on heated walls, if turbulent",
            "Peak temperature location, not just the average",
            "Grid independence: refine and confirm results stop changing",
        ]:
            o.append(f'<li>{_e(item)}</li>')
        o.append('</ul>')

    # ---------------- Formulas ----------------
    o.append('<h2 id="formulas">8. Formulas Used</h2>')
    o.append('<p>Every relation applied in this analysis.</p>')
    seen = set()
    for st in p.log:
        if st.name in seen:
            continue
        seen.add(st.name)
        o.append('<div class="calc">')
        o.append(f'<h4>{_e(st.name)}</h4>')
        if st.latex:
            o.append(f'<div class="eq">$${st.latex}$$</div>')
        else:
            o.append(f'<div class="eq"><code>{_e(st.formula)}</code></div>')
        if st.symbols:
            o.append('<table class="sym">')
            for sym, meaning, unit in st.symbols:
                u = _e(unit) if unit and unit not in ("—", "-") else ""
                o.append(f'<tr><td>{_e(sym)}</td><td>{_e(meaning)}</td>'
                         f'<td>{u}</td></tr>')
            o.append('</table>')
        o.append('</div>')

    # ---------------- Limitations ----------------
    o.append('<h2 id="limits">9. Limitations</h2>')
    o.append('<p>Stated plainly, because a reviewer who finds an undisclosed '
             'limitation trusts nothing else in the document.</p>')
    o.append('<ul>')
    for lim in [
        "This is first-pass sizing using correlations, not optimisation and "
        "not a substitute for CFD.",
        "Pressure drop covers straight-channel friction only. Entrance, "
        "exit, bend, and manifold losses can add 20–50%.",
        "Contact resistance values are mid-range estimates by TIM type, not "
        "measured. Override them when real data is available.",
        "The Shah &amp; London laminar Nusselt table extends only to aspect "
        "ratio 8. Above that, values are interpolated toward the "
        "parallel-plate limit and flagged as approximate.",
        "Flow is assumed uniformly distributed across channels. Real cold "
        "plates suffer maldistribution; verify in CFD.",
        "The 45° spreading rule setting the fin footprint is a widely used "
        "engineering heuristic, not an exact result.",
        "Volumetric resistance figures used to screen air cooling are "
        "engineering estimates.",
        "Air heat sink geometry sizing is not implemented in this version.",
    ]:
        o.append(f'<li>{lim}</li>')
    o.append('</ul>')

    o.append('<footer>Generated by Thermal Design Advisor. '
             'Validate all results in simulation before committing to '
             'hardware.</footer>')
    o.append('</div></body></html>')
    return "\n".join(o)


# ----------------------------------------------------------------------
# Markdown
# ----------------------------------------------------------------------

def build_markdown(p) -> str:
    c = getattr(p, "selected", None)
    fluid = _d.FLUIDS[p.fluid_key]
    tim = _d.TIM_LIBRARY[p.tim_key]
    now = datetime.datetime.now().strftime("%d %B %Y, %H:%M")

    o = ["# Thermal Design Report", "",
         f"*Cold plate sizing and CFD handoff — {now}*", "",
         "## 1. Problem Definition", "",
         "| Parameter | Value |", "|---|---|"]
    for k, v in [
        ("Power", f"{p.Q} W"),
        ("Junction limit", f"{p.Tj_max} °C"),
        ("Coolant inlet", f"{p.T_in} °C"),
        ("Die area", f"{p.A_die_mm2} mm²"),
        ("Footprint", f"{p.footprint_mm2} mm²"),
        ("Rjc", f"{p.Rjc} °C/W"),
        ("TIM", tim["name"]),
        ("Coolant", fluid.name),
        ("Plate material", _d.SOLIDS[p.solid_key]["name"]),
    ]:
        o.append(f"| {k} | {v} |")

    o.append("")
    o.append("## 2. Calculation Chain")
    o.append("")
    for st in p.log:
        o.append(f"### {st.name}")
        o.append("")
        o.append(f"$$\n{st.latex or st.formula}\n$$")
        o.append("")
        if st.symbols:
            o.append("| Symbol | Meaning | Unit |")
            o.append("|---|---|---|")
            for sym, meaning, unit in st.symbols:
                o.append(f"| `{sym}` | {meaning} | {unit} |")
            o.append("")
        if st.intermediate:
            o.append("**Working**")
            o.append("")
            o.append("| Step | Expression | Result |")
            o.append("|---|---|---|")
            for label, expr, res in st.intermediate:
                o.append(f"| {label} | `{expr}` | **{res}** |")
            o.append("")
        if st.substitution:
            o.append(f"Substituting: `{st.substitution}`")
            o.append("")
        o.append(f"**{st.symbol} = {st.value:.4g} {st.unit}**")
        o.append("")
        if st.note:
            o.append(f"> {st.note}")
            o.append("")

    if p.levers:
        o.append("## 3. Lever Analysis")
        o.append("")
        o.append("| Lever | Change | R_available | Gain | Owner |")
        o.append("|---|---|---|---|---|")
        for lv in p.levers:
            gain = f"+{lv.delta:.5f}" if lv.delta > 0 else "—"
            o.append(f"| {lv.name} | {lv.change} | {lv.R_new:.5f} | "
                     f"{gain} | {lv.owner} |")
        o.append("")

    if c:
        o.append("## 4. Selected Geometry")
        o.append("")
        o.append("| Parameter | Value |")
        o.append("|---|---|")
        for k, v in [
            ("Channel width", f"{c.w} mm"),
            ("Channel height", f"{c.h} mm"),
            ("Fin thickness", f"{c.t} mm"),
            ("Base thickness", f"{c.delta} mm"),
            ("Channel count", f"{c.n}"),
            ("Fin array width", f"{c.W_fin:.1f} mm "
                                f"({c.width_used:.1f} used)"),
            ("Fin array length", f"{c.L_fin:.1f} mm"),
            ("Aspect ratio", f"{c.AR:.1f}:1"),
            ("Flow rate", f"{c.flow} L/min"),
            ("Reynolds", f"{c.Re:.0f} ({c.regime})"),
            ("Nusselt", f"{c.Nu:.2f}"),
            ("h", f"{c.h_conv:.0f} W/m²·K"),
            ("Fin efficiency", f"{c.eta_fin:.3f}"),
            ("R_base", f"{c.R_base:.5f} °C/W"),
            ("R_sa", f"{c.R_sa:.5f} °C/W"),
            ("Pressure drop", f"{c.dP/1000:.2f} kPa"),
            ("Pump power", f"{c.P_pump:.4f} W"),
        ]:
            o.append(f"| {k} | {v} |")
        o.append("")
        verdict = ("PASSES" if c.margin >= 5 else
                   ("MARGINAL" if c.margin >= 0 else "FAILS"))
        o.append(f"**{verdict}** — Tj = {c.Tj:.1f} °C against a "
                 f"{p.Tj_max} °C limit, margin {c.margin:.1f} °C.")
        o.append("")

    o.append("## 5. Limitations")
    o.append("")
    for lim in [
        "First-pass sizing using correlations, not optimisation.",
        "Pressure drop is straight-channel friction only; minor losses can "
        "add 20–50%.",
        "Contact resistances are estimates by TIM type.",
        "Shah & London table extends to aspect ratio 8; above that Nu is "
        "interpolated and approximate.",
        "Uniform flow distribution assumed; verify in CFD.",
        "The 45° spreading rule is a heuristic.",
    ]:
        o.append(f"- {lim}")

    o.append("")
    o.append("---")
    o.append("")
    o.append("*Generated by Thermal Design Advisor. Validate in simulation "
             "before committing to hardware.*")
    return "\n".join(o)


def save(p, basename="thermal_design_report"):
    files = []
    with open(f"{basename}.html", "w", encoding="utf-8") as f:
        f.write(build_html(p))
    files.append(f"{basename}.html")
    with open(f"{basename}.md", "w", encoding="utf-8") as f:
        f.write(build_markdown(p))
    files.append(f"{basename}.md")
    return files

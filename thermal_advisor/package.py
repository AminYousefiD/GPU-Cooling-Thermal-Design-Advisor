"""
package.py — Package architecture and thermal zones.

A processor package is not a uniform heat source. A chiplet accelerator
has a dense compute region and separate memory stacks, each with its own
power, area, temperature limit, and junction-to-case resistance.

This module turns an architecture description into a list of thermal
zones. Everything downstream works from those zones, so the rest of the
tool does not need to know whether the package was monolithic or
chiplet-based.
"""

import math
from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class Zone:
    """One thermal region on the package."""
    name: str
    power: float           # W, total across all instances
    width: float           # mm, one instance
    length: float          # mm, one instance
    count: int = 1
    Tj_max: float = 90.0   # degC
    Rjc: float = 0.015     # degC/W
    role: str = "compute"  # compute | memory

    @property
    def plan_area(self) -> float:
        """Plan area of ONE instance, mm2."""
        return self.width * self.length

    @property
    def total_area(self) -> float:
        return self.plan_area * self.count

    @property
    def power_each(self) -> float:
        return self.power / self.count if self.count else 0.0

    @property
    def heat_flux(self) -> float:
        """W/cm2 for one instance."""
        a = self.plan_area / 100.0
        return self.power_each / a if a > 0 else 0.0

    @property
    def heat_flux_si(self) -> float:
        """W/m2, for CFD boundary conditions."""
        return self.heat_flux * 1e4

    def budget(self, T_in: float) -> float:
        return self.Tj_max - T_in

    def R_available(self, T_in: float) -> float:
        """Resistance budget for one instance after Rjc is deducted."""
        if self.power_each <= 0:
            return float("inf")
        return self.budget(T_in) / self.power_each - self.Rjc


@dataclass
class Package:
    """
    Complete package: geometry, zones, layout.

    Convention:
      pkg_width   across the plate, perpendicular to flow
      pkg_length  along the flow direction
    """
    architecture: str
    total_power: float
    pkg_width: float
    pkg_length: float
    zones: List[Zone] = field(default_factory=list)
    gap: float = 2.25

    center_w: float = 0.0      # mm, across
    center_l: float = 0.0      # mm, along flow
    edge_w: float = 0.0        # mm, width of ONE memory column
    edge_l: float = 0.0        # mm, length of the memory column
    edge_margin: float = 0.0   # mm, package edge to memory column

    @property
    def compute_zone(self) -> Optional[Zone]:
        for z in self.zones:
            if z.role == "compute":
                return z
        return None

    @property
    def memory_zone(self) -> Optional[Zone]:
        for z in self.zones:
            if z.role == "memory":
                return z
        return None

    @property
    def critical_flux(self) -> float:
        return max((z.heat_flux for z in self.zones), default=0.0)

    @property
    def active_area(self) -> float:
        return sum(z.total_area for z in self.zones)

    @property
    def contact_area(self) -> float:
        """Area the cold plate contacts through the TIM, mm2."""
        return self.active_area

    # ---- aliases used by the workflow ----

    @property
    def footprint_w(self) -> float:
        return self.pkg_width

    @property
    def footprint_l(self) -> float:
        return self.pkg_length

    @property
    def center_width(self) -> float:
        return self.center_w

    @property
    def edge_width_each(self) -> float:
        return self.edge_w

    @property
    def edge_length(self) -> float:
        return self.edge_l

    def zone_by_region(self, region: str):
        """
        region: "center" returns the compute zone, "edge" the memory zone.
        Returns None when the package has no such region.
        """
        if region in ("center", "centre"):
            return self.compute_zone
        if region in ("edge", "memory"):
            return self.memory_zone
        return None

    def critical_zone(self, T_in: float):
        """
        The zone with the least resistance budget — the one that will
        fail first, and therefore the one the design must satisfy.
        """
        best, best_R = None, float("inf")
        for z in self.zones:
            R = z.R_available(T_in)
            if R < best_R:
                best, best_R = z, R
        return best

    def summary_rows(self):
        rows = []
        for z in self.zones:
            dims = f"{z.width:.1f} x {z.length:.1f}"
            if z.count > 1:
                dims += f"  (x{z.count})"
            pwr = f"{z.power_each:.1f}"
            if z.count > 1:
                pwr += f" each"
            rows.append([z.name, dims, f"{z.plan_area:.0f}", pwr,
                         f"{z.heat_flux:.1f}", f"{z.Tj_max:.0f}",
                         f"{z.Rjc:.3f}"])
        return rows


# ----------------------------------------------------------------------
# Builders
# ----------------------------------------------------------------------

def build_monolithic(total_power, die_w, die_l, pkg_w, pkg_l,
                     Tj_max, Rjc,
                     hbm_count=0, hbm_w=0.0, hbm_l=0.0,
                     memory_share=0.0, hbm_Tj_max=85.0,
                     hbm_Rjc=0.05) -> Package:
    """Monolithic die, optionally with on-package HBM."""
    mem_power = total_power * memory_share if hbm_count else 0.0
    die_power = total_power - mem_power

    zones = [Zone(name="Die", power=die_power, width=die_w, length=die_l,
                  count=1, Tj_max=Tj_max, Rjc=Rjc, role="compute")]

    if hbm_count:
        zones.append(Zone(name="HBM stack", power=mem_power,
                          width=hbm_w, length=hbm_l, count=hbm_count,
                          Tj_max=hbm_Tj_max, Rjc=hbm_Rjc, role="memory"))

    pkg = Package("monolithic", total_power, pkg_w, pkg_l, zones)
    pkg.center_w, pkg.center_l = die_w, die_l
    pkg.edge_w = 2 * hbm_w if hbm_count else 0.0
    return pkg


def build_chiplet(total_power, n_compute, area_compute,
                  n_io, area_io, stacked,
                  n_hbm, hbm_w, hbm_l, pkg_w, pkg_l,
                  memory_share, Tj_compute, Rjc_compute,
                  Tj_hbm, Rjc_hbm, gap=2.25) -> Package:
    """
    Chiplet package.

    If compute dies are stacked on the I/O dies (3D hybrid bonding), the
    PLAN area of the centre is the I/O area alone — the compute silicon
    sits on top and adds no footprint. This distinction changes the heat
    flux substantially, so it is asked explicitly.
    """
    if stacked:
        center_area = n_io * area_io
    else:
        center_area = n_compute * area_compute + n_io * area_io

    center_side = math.sqrt(center_area)

    mem_power = total_power * memory_share
    center_power = total_power - mem_power

    zones = [
        Zone(name="Compute + I/O", power=center_power,
             width=center_side, length=center_side, count=1,
             Tj_max=Tj_compute, Rjc=Rjc_compute, role="compute"),
        Zone(name="HBM stack", power=mem_power,
             width=hbm_w, length=hbm_l, count=n_hbm,
             Tj_max=Tj_hbm, Rjc=Rjc_hbm, role="memory"),
    ]

    pkg = Package("chiplet", total_power, pkg_w, pkg_l, zones, gap=gap)
    pkg.center_w = pkg.center_l = center_side

    # Memory sits as ONE column each side, stacks in line along the flow
    # direction. Across the plate that is one stack width; along the flow
    # it is the full column.
    per_side = max(1, n_hbm // 2)
    pkg.edge_w = hbm_w
    pkg.edge_l = per_side * hbm_l
    pkg.edge_margin = max(
        0.0, (pkg_w - 2 * hbm_w - 2 * gap - center_side) / 2.0)
    return pkg


def layout_check(pkg: Package):
    """
    Verify the layout fits in both directions.

    Across (perpendicular to flow):
        margin + memory + gap + centre + gap + memory + margin
    Along (flow direction):
        the memory column and the centre must both fit
    """
    m = pkg.edge_margin
    across = (m + pkg.edge_w + pkg.gap + pkg.center_w +
              pkg.gap + pkg.edge_w + m)
    along_needed = max(pkg.edge_l, pkg.center_l)

    rows = [
        ["Edge margin", f"{m:.2f} mm"],
        ["Memory column, left", f"{pkg.edge_w:.1f} mm"],
        ["Gap", f"{pkg.gap:.2f} mm"],
        ["Centre", f"{pkg.center_w:.1f} mm"],
        ["Gap", f"{pkg.gap:.2f} mm"],
        ["Memory column, right", f"{pkg.edge_w:.1f} mm"],
        ["Edge margin", f"{m:.2f} mm"],
        ["", ""],
        ["Total across", f"{across:.1f} mm"],
        ["Package width", f"{pkg.pkg_width:.1f} mm"],
        ["", ""],
        ["Memory column length", f"{pkg.edge_l:.1f} mm"],
        ["Centre length", f"{pkg.center_l:.1f} mm"],
        ["Package length (flow)", f"{pkg.pkg_length:.1f} mm"],
    ]

    fits = (across <= pkg.pkg_width * 1.02 and
            along_needed <= pkg.pkg_length * 1.02)
    return fits, across, rows


# ----------------------------------------------------------------------
# Cross-talk estimate
#
# ESTIMATE — see DATA_GAPS.md. Analytical tools cannot resolve 3D lateral
# conduction between a dense compute region and adjacent memory. This
# gives a bounded engineering figure so the user is not left with a
# self-heating number that is obviously optimistic. Based on typical gap
# distances and power densities, not on a validated correlation.
# ----------------------------------------------------------------------

CROSSTALK_LOW = 10.0
CROSSTALK_HIGH = 15.0


def crosstalk_estimate(pkg: Package):
    return CROSSTALK_LOW, CROSSTALK_HIGH


# ----------------------------------------------------------------------
# Workflow-facing wrappers
#
# The dual-region search lives in zoned.py. These thin wrappers let the
# workflow call it through the package module, which is where the
# architecture lives conceptually.
# ----------------------------------------------------------------------

CROSSTALK_ESTIMATE = CROSSTALK_HIGH


def search_dual(pkg, fluid, k_solid, T_in, Rcs, flow_total=None,
                dP_max_kPa=30.0, min_margin=8.0):
    """Dual-region geometry search. Returns (candidates, rejections)."""
    from . import zoned
    cands, report = zoned.search(pkg, fluid, k_solid, T_in, Rcs,
                                 flow_total, dP_max_kPa, min_margin)
    return cands, report.rejections


def rank_dual(cands):
    """Three representative designs from the trade-off frontier."""
    from . import zoned
    return zoned.rank(cands)

"""
display.py — Terminal presentation.

The user must see the formula, the symbol definitions, the intermediate
working, and the result at every step. Nothing is reported as a bare
number, and every input is explained before it is requested.
"""

import textwrap
from .core import Step
from .guidance import Guide

W = 76


class C:
    """ANSI colours. Disabled automatically if output is redirected."""
    import sys as _s
    _on = _s.stdout.isatty()
    HEAD = "\033[1;36m" if _on else ""
    OK = "\033[92m" if _on else ""
    WARN = "\033[93m" if _on else ""
    FAIL = "\033[91m" if _on else ""
    DIM = "\033[90m" if _on else ""
    BOLD = "\033[1m" if _on else ""
    ACC = "\033[95m" if _on else ""
    END = "\033[0m" if _on else ""


def rule(ch="-"):
    print(C.DIM + ch * W + C.END)


def banner(text: str):
    print()
    print(C.HEAD + "=" * W + C.END)
    print(C.HEAD + C.BOLD + f"  {text}" + C.END)
    print(C.HEAD + "=" * W + C.END)


def stage(n, title: str):
    print()
    print(C.HEAD + f"+-- STAGE {n} " + "-" * (W - 12 - len(str(n))) + C.END)
    print(C.HEAD + f"|  {C.BOLD}{title}{C.END}")
    print(C.HEAD + "+" + "-" * (W - 1) + C.END)


def wrap(text, indent=4, width=None):
    width = width or (W - indent - 2)
    for line in textwrap.wrap(text, width):
        print(" " * indent + line)


# ----------------------------------------------------------------------
# Guidance rendering
# ----------------------------------------------------------------------

def teach(g: Guide, compact=False):
    """Render an educational block for a parameter or concept."""
    print()
    print(f"  {C.ACC}{C.BOLD}{g.title}{C.END}")
    print(f"  {C.DIM}{'-' * (W - 4)}{C.END}")

    print(f"  {C.BOLD}WHAT IT IS{C.END}")
    wrap(g.what, 4)

    print()
    print(f"  {C.BOLD}WHY IT MATTERS{C.END}")
    wrap(g.why, 4)

    if g.how and not compact:
        print()
        print(f"  {C.BOLD}HOW IT IS USED{C.END}")
        for line in g.how.split("\n"):
            print(f"    {C.HEAD}{line}{C.END}")

    if g.ranges and not compact:
        print()
        print(f"  {C.BOLD}TYPICAL VALUES{C.END}")
        wlab = max(len(r[0]) for r in g.ranges)
        for label, meaning in g.ranges:
            print(f"    {C.OK}{label.ljust(wlab)}{C.END}  "
                  f"{C.DIM}{meaning}{C.END}")

    if g.warning:
        print()
        print(f"  {C.WARN}{C.BOLD}WATCH OUT{C.END}")
        for line in textwrap.wrap(g.warning, W - 6):
            print(f"    {C.WARN}{line}{C.END}")
    print()


# ----------------------------------------------------------------------
# Calculation rendering
# ----------------------------------------------------------------------

def show(step: Step, verbose: bool = True):
    """Render one calculation with its full derivation."""
    print()
    print(f"  {C.BOLD}{step.name}{C.END}")
    print(f"  {C.DIM}{'-' * (W - 4)}{C.END}")
    print(f"    {C.HEAD}{C.BOLD}{step.formula}{C.END}")

    if verbose and step.symbols:
        print()
        print(f"    {C.DIM}where{C.END}")
        wsym = max(len(s) for s, _, _ in step.symbols)
        for sym, meaning, unit in step.symbols:
            u = f"  [{unit}]" if unit and unit != "-" else ""
            print(f"      {C.BOLD}{sym.ljust(wsym)}{C.END}  "
                  f"{C.DIM}{meaning}{u}{C.END}")

    if verbose and step.intermediate:
        print()
        print(f"    {C.DIM}Working{C.END}")
        wlab = max(len(l) for l, _, _ in step.intermediate)
        for label, expr, res in step.intermediate:
            print(f"      {label.ljust(wlab)}  {C.DIM}{expr}{C.END}"
                  f"  =  {res}")

    if step.substitution:
        print()
        print(f"    {C.DIM}Substituting:{C.END}  {step.substitution}")
    print(f"    {C.OK}{C.BOLD}> {step.symbol} = "
          f"{step.value:.4g} {step.unit}{C.END}")

    if step.note:
        print()
        for line in textwrap.wrap(step.note, W - 8):
            print(f"    {C.DIM}-> {line}{C.END}")


def info(msg: str):
    wrap(msg, 2)


def good(msg: str):
    for i, line in enumerate(textwrap.wrap(msg, W - 6)):
        print(f"  {C.OK}{'+ ' if i == 0 else '  '}{line}{C.END}")


def warn(msg: str):
    for i, line in enumerate(textwrap.wrap(msg, W - 6)):
        print(f"  {C.WARN}{'! ' if i == 0 else '  '}{line}{C.END}")


def fail(msg: str):
    for i, line in enumerate(textwrap.wrap(msg, W - 6)):
        print(f"  {C.FAIL}{'x ' if i == 0 else '  '}{line}{C.END}")


def table(rows, headers=None):
    if not rows:
        return
    all_rows = ([headers] + rows) if headers else rows
    widths = [max(len(str(r[i])) for r in all_rows)
              for i in range(len(all_rows[0]))]
    for idx, r in enumerate(all_rows):
        line = "  " + "  ".join(str(c).ljust(widths[i])
                                for i, c in enumerate(r))
        if headers and idx == 0:
            print(C.BOLD + line + C.END)
            print(C.DIM + "  " + "-" * (sum(widths) + 2 * len(widths))
                  + C.END)
        else:
            print(line)


# ----------------------------------------------------------------------
# Input helpers
# ----------------------------------------------------------------------

def ask_float(prompt, default=None, unit="", guide: Guide = None):
    if guide:
        teach(guide)
    suffix = f" [{default}]" if default is not None else ""
    unit_s = f" ({unit})" if unit else ""
    while True:
        try:
            raw = input(f"  {C.BOLD}{prompt}{unit_s}{suffix}: "
                        f"{C.END}").strip()
        except EOFError:
            if default is not None:
                return float(default)
            raise
        if not raw and default is not None:
            return float(default)
        try:
            return float(raw)
        except ValueError:
            fail("Enter a number.")


def ask_int(prompt, default=None, guide: Guide = None):
    if guide:
        teach(guide)
    suffix = f" [{default}]" if default is not None else ""
    while True:
        try:
            raw = input(f"  {C.BOLD}{prompt}{suffix}: {C.END}").strip()
        except EOFError:
            if default is not None:
                return int(default)
            raise
        if not raw and default is not None:
            return int(default)
        try:
            return int(raw)
        except ValueError:
            fail("Enter a whole number.")


def ask_choice(prompt, options: dict, default=None, guide: Guide = None,
               why: str = ""):
    if guide:
        teach(guide)
    if why:
        wrap(why, 2)
    print()
    keys = list(options.keys())
    for i, k in enumerate(keys, 1):
        mark = f"{C.OK} (default){C.END}" if k == default else ""
        print(f"    {C.BOLD}{i}{C.END}. {options[k]}{mark}")
    print()
    while True:
        try:
            raw = input(f"  {C.BOLD}{prompt} [1-{len(keys)}]: "
                        f"{C.END}").strip()
        except EOFError:
            if default is not None:
                return default
            raise
        if not raw and default is not None:
            return default
        if raw.isdigit() and 1 <= int(raw) <= len(keys):
            return keys[int(raw) - 1]
        fail(f"Enter a number between 1 and {len(keys)}.")


def confirm(prompt="Continue to the next stage?") -> bool:
    print()
    rule()
    while True:
        try:
            raw = input(f"  {C.BOLD}{prompt} [Y/n]: {C.END}").strip().lower()
        except EOFError:
            return False
        if raw in ("", "y", "yes"):
            return True
        if raw in ("n", "no"):
            return False
        fail("Press Enter (or type 'y') to continue, or 'n' to stop.")

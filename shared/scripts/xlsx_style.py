"""Workbook conventions shared by equity_model.py and deal_model.py.

Banker-style colour code so a reader can audit the model:
  blue font   = hard-coded input (change these)
  black font  = formula
  green font  = value computed by the script, not a live formula
                (reverse DCF, sensitivity grids); rebuild to refresh.

This file is the source of truth in shared/scripts/; tools/sync_shared.py
copies it into each skill.
"""

from __future__ import annotations

from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

INPUT = Font(color="0000CC")
FORMULA = Font(color="000000")
STATIC = Font(color="1F7A1F")
BOLD = Font(bold=True)
TITLE = Font(bold=True, size=14)
HEADER_FILL = PatternFill("solid", fgColor="DDE4EE")
INPUT_FILL = PatternFill("solid", fgColor="FFF8DC")
THIN = Side(style="thin", color="999999")
TOP_BORDER = Border(top=THIN)

FMT = {
    "money": '#,##0;(#,##0);"-"',
    "money2": '#,##0.00;(#,##0.00);"-"',
    "pct": '0.0%;(0.0%);"-"',
    "x": '0.00"x"',
    "num": "#,##0.00",
    "int": "0",
    "years": '0.0" yrs"',
    "text": "@",
}


def col(i: int) -> str:
    """1-based column index to letter."""
    return get_column_letter(i)


def put(ws, ref: str, value, kind: str = "formula", fmt: str | None = None, bold: bool = False):
    """Write a cell with the colour code for its kind: input|formula|static|label."""
    c = ws[ref]
    c.value = value
    if kind == "input":
        c.font = Font(color=INPUT.color, bold=bold)
        c.fill = INPUT_FILL
    elif kind == "static":
        c.font = Font(color=STATIC.color, bold=bold)
    elif kind == "label":
        c.font = Font(bold=bold)
    else:
        c.font = Font(color=FORMULA.color, bold=bold)
    if fmt:
        c.number_format = FMT.get(fmt, fmt)
    return c


def header_row(ws, row: int, labels, start_col: int = 1):
    for i, label in enumerate(labels):
        c = ws.cell(row=row, column=start_col + i, value=label)
        c.font = BOLD
        c.fill = HEADER_FILL
        c.alignment = Alignment(horizontal="center")


def legend(ws, row: int):
    put(ws, f"A{row}", "Legend:", "label", bold=True)
    put(ws, f"B{row}", "input", "input")
    put(ws, f"C{row}", "formula", "formula")
    put(ws, f"D{row}", "script value (rebuild to refresh)", "static")


def widths(ws, first: int = 34, rest: int = 14, n: int = 20):
    ws.column_dimensions["A"].width = first
    for i in range(2, n + 2):
        ws.column_dimensions[col(i)].width = rest

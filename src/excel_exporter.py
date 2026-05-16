"""
===================================================
  EXCEL EXPORTER
===================================================
Writes all parsed resume data to a formatted Excel
workbook with one sheet per city + a summary sheet.

Output: output/Commission_Sales_Executives.xlsx

Features:
  - Separate tab for each city
  - Summary tab with counts and stats across all cities
  - Professional formatting (colors, bold headers, auto-width)
  - Hyperlinks in LinkedIn URL and Profile URL columns
  - Freeze panes on header row for easy scrolling
"""

import os
from typing import Dict, List

import openpyxl
from openpyxl.styles import (
    Font, PatternFill, Alignment, Border, Side
)
from openpyxl.utils import get_column_letter

from config.settings import EXCEL_HEADERS, EXCEL_OUTPUT_FILE, TARGET_CITIES
from src.logger import get_logger

logger = get_logger(__name__)

# ─────────────────────────────────────────────────────────
# COLOUR PALETTE
# ─────────────────────────────────────────────────────────
HEADER_BG_COLOR  = "1F4E79"   # Deep navy blue
HEADER_FONT_COLOR = "FFFFFF"  # White text
ALT_ROW_COLOR    = "D6E4F0"   # Light blue for alternating rows
SUMMARY_BG_COLOR = "2E75B6"   # Medium blue for summary sheet header


def style_header_cell(cell):
    """Apply bold white text on navy background to a header cell."""
    cell.font      = Font(bold=True, color=HEADER_FONT_COLOR, name="Arial", size=10)
    cell.fill      = PatternFill("solid", fgColor=HEADER_BG_COLOR)
    cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    thin           = Side(style="thin", color="FFFFFF")
    cell.border    = Border(left=thin, right=thin, bottom=thin)


def style_data_cell(cell, row_index: int, is_url: bool = False):
    """Apply standard formatting to a data cell. Alternates row colours."""
    bg = ALT_ROW_COLOR if row_index % 2 == 0 else "FFFFFF"
    cell.fill      = PatternFill("solid", fgColor=bg)
    cell.alignment = Alignment(vertical="top", wrap_text=True)
    cell.font      = Font(
        name="Arial", size=9,
        color="0563C1" if is_url else "000000",  # Blue for URLs
        underline="single" if is_url else None,
    )


def auto_fit_columns(sheet, max_width: int = 50):
    """
    Set column widths based on the maximum content length in each column.

    Args:
        sheet:     openpyxl worksheet object.
        max_width: Maximum column width (characters).
    """
    for col in sheet.columns:
        col_letter  = get_column_letter(col[0].column)
        max_len     = max(
            (len(str(cell.value or "")) for cell in col),
            default=10
        )
        # Clamp between 10 and max_width characters
        sheet.column_dimensions[col_letter].width = min(max(max_len + 2, 10), max_width)


def write_city_sheet(
    workbook:    openpyxl.Workbook,
    city:        str,
    records:     List[Dict],
):
    """
    Create or replace a worksheet for a given city and write all records.

    Args:
        workbook: The openpyxl workbook to add the sheet to.
        city:     City name (becomes the sheet tab name).
        records:  List of parsed resume dicts for this city.
    """
    # Create sheet with city name as tab title (max 31 chars for Excel)
    sheet_name = city[:31]
    if sheet_name in workbook.sheetnames:
        del workbook[sheet_name]
    sheet = workbook.create_sheet(title=sheet_name)

    # ── Row 1: Column Headers ──
    for col_idx, header in enumerate(EXCEL_HEADERS, start=1):
        cell = sheet.cell(row=1, column=col_idx, value=header)
        style_header_cell(cell)

    # Set header row height
    sheet.row_dimensions[1].height = 30

    # Freeze the header row so it stays visible while scrolling
    sheet.freeze_panes = "A2"

    # ── Rows 2+: Data Records ──
    url_columns = {"LinkedIn Profile URL", "Profile URL"}

    for row_idx, record in enumerate(records, start=2):
        for col_idx, header in enumerate(EXCEL_HEADERS, start=1):
            value   = record.get(header, "")
            is_url  = header in url_columns
            cell    = sheet.cell(row=row_idx, column=col_idx, value=str(value) if value else "")
            style_data_cell(cell, row_idx, is_url=is_url)

            # Add hyperlink for URL columns
            if is_url and value and str(value).startswith("http"):
                cell.hyperlink = str(value)

        # Set row height
        sheet.row_dimensions[row_idx].height = 20

    # Auto-fit column widths
    auto_fit_columns(sheet)

    logger.info(f"📊 Sheet '{city}': wrote {len(records)} records")
    return sheet


def write_summary_sheet(workbook: openpyxl.Workbook, city_counts: Dict[str, int]):
    """
    Create a Summary sheet showing record counts per city.

    Args:
        workbook:    The openpyxl workbook.
        city_counts: Dict mapping city name → number of records.
    """
    sheet = workbook.create_sheet(title="Summary", index=0)

    # Title
    sheet["A1"] = "Commission Sales Executives — Resume Database"
    sheet["A1"].font      = Font(bold=True, color=HEADER_FONT_COLOR, name="Arial", size=14)
    sheet["A1"].fill      = PatternFill("solid", fgColor=SUMMARY_BG_COLOR)
    sheet["A1"].alignment = Alignment(horizontal="center", vertical="center")
    sheet.merge_cells("A1:D1")
    sheet.row_dimensions[1].height = 35

    # Sub-headers
    headers = ["City", "Records Found", "Resumes Downloaded", "Tab Name"]
    for col, h in enumerate(headers, start=1):
        cell = sheet.cell(row=2, column=col, value=h)
        style_header_cell(cell)
    sheet.row_dimensions[2].height = 25

    # City rows
    total = 0
    for row_idx, (city, count) in enumerate(city_counts.items(), start=3):
        sheet.cell(row=row_idx, column=1, value=city).font      = Font(name="Arial", size=10)
        sheet.cell(row=row_idx, column=2, value=count).font     = Font(name="Arial", size=10)
        sheet.cell(row=row_idx, column=3, value="≥10").font     = Font(name="Arial", size=10)
        sheet.cell(row=row_idx, column=4, value=city[:31]).font = Font(name="Arial", size=10)

        if row_idx % 2 == 0:
            for col in range(1, 5):
                sheet.cell(row=row_idx, column=col).fill = PatternFill("solid", fgColor="D6E4F0")

        total += count

    # Total row
    total_row = 3 + len(city_counts)
    sheet.cell(row=total_row, column=1, value="TOTAL").font = Font(bold=True, name="Arial", size=10)
    sheet.cell(row=total_row, column=2, value=total).font   = Font(bold=True, name="Arial", size=10)
    for col in range(1, 5):
        sheet.cell(row=total_row, column=col).fill = PatternFill("solid", fgColor="FFE699")

    # Column widths
    sheet.column_dimensions["A"].width = 20
    sheet.column_dimensions["B"].width = 18
    sheet.column_dimensions["C"].width = 22
    sheet.column_dimensions["D"].width = 18

    logger.info(f"📋 Summary sheet written — total records: {total}")


def export_to_excel(city_data: Dict[str, List[Dict]]) -> str:
    """
    Main export function. Creates the full Excel workbook.

    Args:
        city_data: Dict mapping city name → list of parsed resume dicts.

    Returns:
        Path to the saved Excel file.
    """
    logger.info("📤 Exporting data to Excel...")

    # Ensure output directory exists
    os.makedirs(os.path.dirname(EXCEL_OUTPUT_FILE), exist_ok=True)

    # Create a fresh workbook (remove the default empty sheet)
    wb = openpyxl.Workbook()
    if "Sheet" in wb.sheetnames:
        del wb["Sheet"]

    # ── Write one sheet per city ──
    city_counts = {}
    for city in TARGET_CITIES:
        records = city_data.get(city, [])
        if records:
            write_city_sheet(wb, city, records)
        else:
            # Write empty sheet with headers so every city tab exists
            write_city_sheet(wb, city, [])
        city_counts[city] = len(records)

    # ── Write summary sheet (inserted as first tab) ──
    write_summary_sheet(wb, city_counts)

    # ── Save ──
    wb.save(EXCEL_OUTPUT_FILE)
    logger.info(f"✅ Excel saved: {EXCEL_OUTPUT_FILE}")
    return EXCEL_OUTPUT_FILE

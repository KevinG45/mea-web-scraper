import json
from pathlib import Path

import pandas as pd
from openpyxl import load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter


def get_versioned_path(output_dir: str, stem: str, suffix: str) -> Path:
    """Return the next available versioned path for a given file.

    Resolution order:
      india_missions.csv  (base — used only if it does not yet exist)
      india_missions_2.csv
      india_missions_3.csv
      ...

    The returned path is guaranteed NOT to exist yet.
    """
    base = Path(output_dir) / f"{stem}{suffix}"
    if not base.exists():
        return base
    n = 2
    while True:
        candidate = Path(output_dir) / f"{stem}_{n}{suffix}"
        if not candidate.exists():
            return candidate
        n += 1


def get_versioned_log_path(output_dir: str) -> Path:
    """Same versioning logic for the scrape log file."""
    return get_versioned_path(output_dir, "scrape_log", ".txt")


def export_csv(records: list[dict], output_dir: str) -> Path:
    output_path = get_versioned_path(output_dir, "india_missions", ".csv")
    df = pd.DataFrame(records)
    df.to_csv(output_path, index=False, encoding="utf-8-sig")
    return output_path


def export_json(records: list[dict], output_dir: str) -> Path:
    output_path = get_versioned_path(output_dir, "india_missions", ".json")
    content = json.dumps(records, ensure_ascii=False, indent=2)
    output_path.write_text(content, encoding="utf-8")
    return output_path


def export_excel(records: list[dict], output_dir: str) -> Path:
    output_path = get_versioned_path(output_dir, "india_missions", ".xlsx")
    df = pd.DataFrame(records)
    df.to_excel(output_path, index=False, engine="openpyxl")

    wb = load_workbook(output_path)
    ws = wb.active

    header_fill = PatternFill(fill_type="solid", fgColor="1B3A6B")
    header_font = Font(bold=True, color="FFFFFF")
    for cell in ws[1]:
        cell.fill = header_fill
        cell.font = header_font

    ws.freeze_panes = "A2"

    headers = [cell.value for cell in ws[1]]
    status_col_index = headers.index("scrape_status") + 1 if "scrape_status" in headers else None

    wrap_columns = {"emails_decoded", "phone_numbers", "error_notes"}
    for col_idx, header in enumerate(headers, start=1):
        max_length = len(str(header)) if header else 0
        for row in ws.iter_rows(min_row=2, min_col=col_idx, max_col=col_idx):
            value = row[0].value
            if value is not None:
                max_length = max(max_length, len(str(value)))
        width = max(15, min(60, max_length + 2))
        ws.column_dimensions[get_column_letter(col_idx)].width = width

        if header in wrap_columns:
            for row in ws.iter_rows(min_row=2, min_col=col_idx, max_col=col_idx):
                row[0].alignment = Alignment(wrap_text=True)

    if status_col_index:
        for row in ws.iter_rows(min_row=2):
            status_cell = row[status_col_index - 1]
            status_value = status_cell.value
            if status_value == "failed":
                fill = PatternFill(fill_type="solid", fgColor="FFD0D0")
            elif status_value == "partial":
                fill = PatternFill(fill_type="solid", fgColor="FFFACD")
            else:
                fill = None
            if fill:
                for cell in row:
                    cell.fill = fill

    wb.save(output_path)
    return output_path

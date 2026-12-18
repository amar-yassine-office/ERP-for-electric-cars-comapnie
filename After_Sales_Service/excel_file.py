from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from io import BytesIO
from typing import Any, Sequence

import xlsxwriter


@dataclass(frozen=True)
class ExcelSheetData:
    name: str
    headers: Sequence[str]
    rows: Sequence[Sequence[Any]]


class ExcelService:
    """خدمة مستقلة لتوليد ملفات Excel (.xlsx) في الذاكرة."""

    def __init__(
        self,
        *,
        header_bg_color: str = "#1F4E78",
        header_font_color: str = "#FFFFFF",
        number_format: str = "#,##0.00",
        date_format: str = "yyyy-mm-dd",
        max_col_width: int = 50,
    ) -> None:
        self.header_bg_color = header_bg_color
        self.header_font_color = header_font_color
        self.number_format = number_format
        self.date_format = date_format
        self.max_col_width = max_col_width

    def build_workbook(self, sheets: Sequence[ExcelSheetData]) -> BytesIO:
        output = BytesIO()
        workbook = xlsxwriter.Workbook(output, {"in_memory": True})

        header_fmt = workbook.add_format({
            "bold": True,
            "font_color": self.header_font_color,
            "bg_color": self.header_bg_color,
            "border": 1,
            "align": "center",
            "valign": "vcenter",
        })
        text_fmt = workbook.add_format({
            "border": 1,
            "valign": "vcenter",
        })
        number_fmt = workbook.add_format({
            "border": 1,
            "num_format": self.number_format,
            "valign": "vcenter",
        })
        date_fmt = workbook.add_format({
            "border": 1,
            "num_format": self.date_format,
            "valign": "vcenter",
        })

        for sheet in sheets:
            safe_name = self._sanitize_sheet_name(sheet.name)
            worksheet = workbook.add_worksheet(safe_name)
            self._populate_worksheet(
                worksheet=worksheet,
                headers=sheet.headers,
                rows=sheet.rows,
                header_fmt=header_fmt,
                text_fmt=text_fmt,
                number_fmt=number_fmt,
                date_fmt=date_fmt,
            )

        workbook.close()
        output.seek(0)
        return output

    def build_single_sheet(
        self,
        *,
        headers: Sequence[str],
        rows: Sequence[Sequence[Any]],
        sheet_name: str = "Report",
    ) -> BytesIO:
        sheet = ExcelSheetData(name=sheet_name, headers=headers, rows=rows)
        return self.build_workbook([sheet])

    def _populate_worksheet(
        self,
        *,
        worksheet: Any,
        headers: Sequence[str],
        rows: Sequence[Sequence[Any]],
        header_fmt: Any,
        text_fmt: Any,
        number_fmt: Any,
        date_fmt: Any,
    ) -> None:
        col_widths = [len(str(h)) for h in headers]

        if headers:
            worksheet.set_row(0, 24)
            worksheet.freeze_panes(1, 0)
            for col_idx, header in enumerate(headers):
                worksheet.write(0, col_idx, str(header), header_fmt)

        for row_idx, row in enumerate(rows, start=1):
            for col_idx, value in enumerate(row):
                self._write_cell(
                    worksheet=worksheet,
                    row_idx=row_idx,
                    col_idx=col_idx,
                    value=value,
                    text_fmt=text_fmt,
                    number_fmt=number_fmt,
                    date_fmt=date_fmt,
                )
                if col_idx < len(col_widths):
                    val_len = 0 if value is None else len(str(value))
                    if val_len > col_widths[col_idx]:
                        col_widths[col_idx] = val_len

        if headers and rows:
            worksheet.autofilter(0, 0, len(rows), len(headers) - 1)

        for col_idx, width in enumerate(col_widths):
            adjusted_width = min(max(width + 4, 10), self.max_col_width)
            worksheet.set_column(col_idx, col_idx, adjusted_width)

    @staticmethod
    def _write_cell(
        *,
        worksheet: Any,
        row_idx: int,
        col_idx: int,
        value: Any,
        text_fmt: Any,
        number_fmt: Any,
        date_fmt: Any,
    ) -> None:
        if value is None:
            worksheet.write_blank(row_idx, col_idx, None, text_fmt)
        elif isinstance(value, bool):
            worksheet.write_boolean(row_idx, col_idx, value, text_fmt)
        elif isinstance(value, (int, float, Decimal)):
            worksheet.write_number(row_idx, col_idx, float(value), number_fmt)
        elif isinstance(value, datetime):
            naive_dt = value.replace(tzinfo=None)
            worksheet.write_datetime(row_idx, col_idx, naive_dt, date_fmt)
        elif isinstance(value, date):
            worksheet.write_datetime(row_idx, col_idx, value, date_fmt)
        else:
            worksheet.write_string(row_idx, col_idx, str(value), text_fmt)

    @staticmethod
    def _sanitize_sheet_name(name: str) -> str:
        invalid_chars = set('[]:*?/\\')
        cleaned = "".join(ch for ch in name if ch not in invalid_chars).strip()
        return (cleaned or "Sheet1")[:31]


default_excel_service = ExcelService()


def generate_excel_report(
    headers: Sequence[str],
    rows: Sequence[Sequence[Any]],
    sheet_name: str = "Report",
) -> BytesIO:
    """دالة مختصرة جاهزة للاستدعاء المباشر في الـ API أو الـ Service."""
    return default_excel_service.build_single_sheet(
        headers=headers,
        rows=rows,
        sheet_name=sheet_name,
    )
"""خروجی‌گیر گزارش اکسل (.xls) و CSV صرفاً با کتابخانه استاندارد پایتون (بدون پکیج خارجی)."""

from __future__ import annotations

import csv
import io
from typing import Any
from xml.sax.saxutils import escape


def export_to_csv_bytes(headers: list[str], rows: list[list[Any]]) -> bytes:
    """تولید فایل CSV با کدگذاری UTF-8-SIG برای نمایش بی‌نقص فارسی در اکسل."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(headers)
    for row in rows:
        writer.writerow(["" if val is None else str(val) for val in row])
    # افزودن BOM در ابتدای فایل تا اکسل حروف فارسی را صحیح باز کند
    return buf.getvalue().encode("utf-8-sig")


def export_to_excel_xml_bytes(
    sheet_name: str,
    headers: list[str],
    rows: list[list[Any]],
) -> bytes:
    """تولید فایل اکسل واقعی (.xls) با فرمت SpreadsheetML XML و شیت راست‌چین (RTL).

    این فرمت بدون نیاز به openpyxl یا pandas مستقیماً در Microsoft Excel و LibreOffice Calc باز می‌شود.
    """
    safe_sheet = escape(sheet_name[:31] or "Report")
    parts: list[str] = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<?mso-application progid="Excel.Sheet"?>',
        '<Workbook xmlns="urn:schemas-microsoft-com:office:spreadsheet" '
        'xmlns:ss="urn:schemas-microsoft-com:office:spreadsheet">',
        "  <Styles>",
        '    <Style ss:ID="Header">',
        '      <Font ss:FontName="IRANSans" ss:Bold="1" ss:Color="#FFFFFF"/>',
        '      <Interior ss:Color="#1D4ED8" ss:Pattern="Solid"/>',
        '      <Alignment ss:Horizontal="Right" ss:Vertical="Center"/>',
        "    </Style>",
        '    <Style ss:ID="Cell">',
        '      <Font ss:FontName="IRANSans"/>',
        '      <Alignment ss:Horizontal="Right" ss:Vertical="Center"/>',
        "    </Style>",
        "  </Styles>",
        f'  <Worksheet ss:Name="{safe_sheet}" ss:RightToLeft="1">',
        "    <Table>",
    ]

    # ردیف سرستون‌ها
    parts.append("      <Row>")
    for h in headers:
        parts.append(
            f'        <Cell ss:StyleID="Header"><Data ss:Type="String">{escape(str(h))}</Data></Cell>'
        )
    parts.append("      </Row>")

    # ردیف داده‌ها
    for row in rows:
        parts.append("      <Row>")
        for val in row:
            if isinstance(val, (int, float)) and not isinstance(val, bool):
                parts.append(
                    f'        <Cell ss:StyleID="Cell"><Data ss:Type="Number">{val}</Data></Cell>'
                )
            else:
                text = "" if val is None else str(val)
                parts.append(
                    f'        <Cell ss:StyleID="Cell"><Data ss:Type="String">{escape(text)}</Data></Cell>'
                )
        parts.append("      </Row>")

    parts.extend(
        [
            "    </Table>",
            "  </Worksheet>",
            "</Workbook>",
        ]
    )
    return "\n".join(parts).encode("utf-8")

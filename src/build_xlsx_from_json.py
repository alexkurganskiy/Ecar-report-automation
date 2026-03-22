#!/usr/bin/env python3
import json
import sys
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side


def build_xlsx(input_json, out_xlsx):
    with open(input_json, 'r', encoding='utf-8') as f:
        dealers = json.load(f)

    rows = []
    for dealer in dealers:
        dealer_name = dealer.get('dealer', '')
        total_tasks = dealer.get('total_tasks', 0)
        period = dealer.get('period', '')
        for label in dealer.get('labels', []):
            avg_h = float(label.get('Среднее время выполнения (часы)', 0) or 0)
            rows.append({
                'Дилер': dealer_name,
                'Кол-во задач': total_tasks,
                'Метка': label.get('Метка', 'без метки'),
                'Кол-во задач по метке': label.get('Кол-во задач по метке', 0),
                'Среднее время выполнения (часы)': round(avg_h, 2),
                'Среднее время выполнения (минуты)': label.get('Среднее время выполнения (минуты)', round(avg_h * 60)),
                'Общее время выполнения (часы)': label.get('Общее время выполнения (часы)', 0),
                'Задачи с выходными (%)': label.get('Задачи с выходными (%)', 0),
                'Основные ответственные': label.get('Основные ответственные', ''),
                'Период': period,
            })

    wb = Workbook()
    ws = wb.active
    ws.title = 'Отчет'

    headers = [
        'Дилер', 'Кол-во задач', 'Метка', 'Кол-во задач по метке',
        'Среднее время выполнения (часы)', 'Среднее время выполнения (минуты)',
        'Общее время выполнения (часы)', 'Задачи с выходными (%)',
        'Основные ответственные', 'Период'
    ]

    hf = Font(bold=True, color='FFFFFF', size=11, name='Arial')
    hfill = PatternFill('solid', fgColor='1B2A4A')
    df_ = Font(size=10, name='Arial')
    tb = Border(
        left=Side('thin', 'D0D0D0'),
        right=Side('thin', 'D0D0D0'),
        top=Side('thin', 'D0D0D0'),
        bottom=Side('thin', 'D0D0D0')
    )

    for ci, h in enumerate(headers, 1):
        c = ws.cell(1, ci, h)
        c.font = hf
        c.fill = hfill
        c.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
        c.border = tb

    for ri, rec in enumerate(rows, 2):
        for ci, h in enumerate(headers, 1):
            c = ws.cell(ri, ci, rec[h])
            c.font = df_
            c.border = tb
            if ci in (2, 4, 5, 6, 7, 8):
                c.alignment = Alignment(horizontal='center')

    widths = [28, 12, 22, 18, 20, 22, 20, 18, 30, 22]
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[chr(64 + i)].width = w

    ws.auto_filter.ref = f"A1:J{len(rows) + 1}"
    ws.freeze_panes = 'A2'

    wb.save(out_xlsx)
    print(f"Rows: {len(rows)}")
    print(f"Saved: {out_xlsx}")


if __name__ == '__main__':
    build_xlsx(
        sys.argv[1] if len(sys.argv) > 1 else 'output/dealers.json',
        sys.argv[2] if len(sys.argv) > 2 else 'output/отчет_аналитика.xlsx',
    )

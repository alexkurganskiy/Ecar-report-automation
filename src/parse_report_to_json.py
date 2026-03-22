#!/usr/bin/env python3
import json
import re
import sys
from datetime import datetime, timezone

import pandas as pd

TEAM_MAP = {
    'тимур ковалёв': 'Команда контента',
    'тимур ковалев': 'Команда контента',
    'максим цветков': 'Команда контента',
    'уцукова марьям': 'Команда технической поддержки',
    'амаль абдуллаев': 'Команда технической поддержки',
    'хадижа расулова': 'Команда технической поддержки',
    'алина пироговская': 'Команда дизайна',
    'александр этяков': 'Команда менеджеров',
}


def extract_person_name(s):
    if not s or pd.isna(s):
        return None
    m = re.match(r'^([^(]+)', str(s).strip())
    return m.group(1).strip() if m else str(s).strip()


def get_team(name):
    if not name:
        return None
    nl = name.lower().strip()
    for k, v in TEAM_MAP.items():
        if k in nl or nl in k:
            return v
    return None


def extract_dealer(task_name):
    if not task_name or pd.isna(task_name):
        return None
    name = str(task_name).strip()
    parts = re.split(r'\s[-–—:|]\s', name, maxsplit=1)
    dealer = parts[0].strip() if parts else name
    return dealer[:80] if dealer else None


def split_labels(label_str):
    if not label_str or pd.isna(label_str):
        return []
    labels = [l.strip() for l in str(label_str).split(',') if l.strip()]
    return labels


def to_iso(val):
    if pd.isna(val):
        return None
    if isinstance(val, datetime):
        return val.isoformat()
    ts = pd.to_datetime(val, errors='coerce')
    if pd.isna(ts):
        return None
    return ts.to_pydatetime().isoformat()


def parse_report(input_xlsx, out_json):
    df = pd.read_excel(input_xlsx)

    tasks = []
    skipped_dates = 0
    skipped_title = 0

    for _, row in df.iterrows():
        title = row.get('Название')
        start = row.get('Взята в работу (время)') or row.get('Взята в работу')
        end = row.get('Выполнена (время)') or row.get('Выполнена')

        if pd.isna(start) or pd.isna(end):
            skipped_dates += 1
            continue

        dealer = extract_dealer(title)
        if not dealer:
            skipped_title += 1
            continue

        responsible = extract_person_name(row.get('Ответственный', ''))
        tasks.append({
            'task_name': str(title).strip(),
            'dealer': dealer,
            'labels': split_labels(row.get('Метки', '')),
            'start': to_iso(start),
            'end': to_iso(end),
            'responsible': responsible,
            'team': get_team(responsible),
        })

    payload = {
        'source_file': input_xlsx,
        'generated_at': datetime.now(timezone.utc).isoformat(),
        'meta': {
            'total_rows': int(len(df)),
            'parsed_tasks': int(len(tasks)),
            'skipped_missing_dates': int(skipped_dates),
            'skipped_empty_title': int(skipped_title),
        },
        'tasks': tasks,
    }

    with open(out_json, 'w', encoding='utf-8') as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)

    print(f"Parsed tasks: {len(tasks)}")
    print(f"Skipped missing dates: {skipped_dates}")
    print(f"Skipped empty title: {skipped_title}")
    print(f"Saved: {out_json}")


if __name__ == '__main__':
    parse_report(
        sys.argv[1] if len(sys.argv) > 1 else 'input/пример_отчета.xlsx',
        sys.argv[2] if len(sys.argv) > 2 else 'output/tasks.json',
    )

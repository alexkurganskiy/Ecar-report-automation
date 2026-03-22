#!/usr/bin/env python3
import json
import os
import sys
import time
from collections import defaultdict
from datetime import datetime, timedelta
from textwrap import dedent

from openai import OpenAI

SYSTEM_PROMPT = "Ты аналитик данных. Отвечай только валидным JSON."

NORMALIZE_PROMPT = dedent(
    """
    Нормализуй названия дилеров: у разных строк могут быть опечатки, разный регистр,
    лишние слова в начале/конце, но это может быть один и тот же дилер.

    Верни только JSON строго по схеме:
    {
      "dealer_map": [
        {"raw": "string", "normalized": "string"}
      ]
    }

    Правила:
    - Для каждого raw-значения должен быть один элемент в dealer_map.
    - Ничего не пропускай.
    - normalized должен быть коротким человеко-читаемым названием дилера.
    - Если не уверен, оставь normalized = raw.
    - Никакого текста вне JSON.
    """
).strip()

CONCLUSION_PROMPT = dedent(
    """
    Тебе переданы агрегированные метрики по дилерам.
    Для каждого дилера верни краткий бизнес-вывод на русском.

    Верни только JSON строго по схеме:
    {
      "conclusions": [
        {"dealer": "string", "conclusion": "string"}
      ]
    }

    Правила:
    - Один вывод на дилера.
    - Тон: деловой, короткий (1-2 предложения).
    - Если показатели хорошие — положительный вывод.
    - Если есть риски (долгое время, высокая доля выходных) — рекомендация.
    - Никакого текста вне JSON.
    """
).strip()


def parse_json_from_response(text):
    text = (text or "").strip()
    if text.startswith("```"):
        text = text.strip("`")
        text = text.replace("json", "", 1).strip()
    return json.loads(text)


def chunks(items, size):
    for i in range(0, len(items), size):
        yield items[i:i + size]


def request_with_retry(fn, attempts=3, base_delay=1.2):
    last_error = None
    for attempt in range(1, attempts + 1):
        try:
            return fn()
        except Exception as err:
            last_error = err
            if attempt == attempts:
                break
            sleep_s = base_delay * attempt
            print(f"Retry {attempt}/{attempts - 1} after error: {err}")
            time.sleep(sleep_s)
    raise last_error


def parse_dt(value):
    if not value:
        return None
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except Exception:
        return None


def biz_hours(start, end):
    if not start or not end:
        return 0.0
    if end <= start:
        return 0.0
    total = 0.0
    cur = start
    while cur < end:
        if cur.weekday() < 5:
            day_end = cur.replace(hour=23, minute=59, second=59, microsecond=999999)
            seg_end = end if end < day_end else day_end
            total += (seg_end - cur).total_seconds()
        cur = (cur + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    return round(total / 3600, 2)


def has_weekend(start, end):
    if not start or not end:
        return False
    d = start.date()
    end_d = end.date()
    while d <= end_d:
        if d.weekday() >= 5:
            return True
        d += timedelta(days=1)
    return False


def normalize_labels(labels):
    if not labels:
        return ["без метки"]

    result = set()
    for label in labels:
        l = str(label).strip().lower()
        if not l:
            continue
        if "цен" in l or "стоки" in l or l == "сток":
            result.add("цены, стоки")
        elif "заведение" in l or "создание карточек" in l:
            result.add("заведение карточек")
        elif "редактирование" in l:
            result.add("редактирование карточек")
        elif "добавить фото" in l:
            result.add("добавить фото")
        elif "перенос" in l:
            result.add("перенос карточек")
        elif "склад" in l or "логистик" in l:
            result.add("склады+логистика")
        elif "купон" in l or "другие" in l or "создание кабинета" in l:
            result.add("другие задачки")
        elif "после готовности" in l:
            continue
        elif "дизайн" in l:
            result.add("дизайн")
        else:
            result.add(l)
    return sorted(result) if result else ["без метки"]


def normalize_dealer_names(client, model, raw_dealers, api_timeout, normalize_batch):
    mapped = {}
    for batch in chunks(raw_dealers, normalize_batch):
        completion = request_with_retry(lambda: client.chat.completions.create(
            model=model,
            timeout=api_timeout,
            temperature=0,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": NORMALIZE_PROMPT},
                {
                    "role": "user",
                    "content": "Список raw дилеров JSON:\n" + json.dumps(batch, ensure_ascii=False),
                },
            ],
        ))

        payload = parse_json_from_response(completion.choices[0].message.content)
        rows = payload.get("dealer_map") if isinstance(payload, dict) else None
        if not isinstance(rows, list):
            raise ValueError("OpenAI normalization response must contain dealer_map list")

        for row in rows:
            if not isinstance(row, dict):
                continue
            raw = str(row.get("raw", "")).strip()
            normalized = str(row.get("normalized", "")).strip()
            if raw:
                mapped[raw] = normalized or raw

    for raw in raw_dealers:
        if raw not in mapped:
            mapped[raw] = raw

    return mapped


def local_fallback_conclusion(labels):
    if not labels:
        return "Недостаточно данных для выводов."
    avg_hours = sum(float(l.get("Среднее время выполнения (часы)", 0) or 0) for l in labels) / len(labels)
    avg_weekend = sum(float(l.get("Задачи с выходными (%)", 0) or 0) for l in labels) / len(labels)
    if avg_hours < 5 and avg_weekend < 30:
        return f"Задачи выполняются оперативно (среднее {avg_hours:.1f} ч). Рекомендуется поддерживать текущий уровень."
    if avg_hours < 20:
        return f"Среднее время — {avg_hours:.1f} ч. {avg_weekend:.0f}% задач затрагивают выходные. Рекомендуется оптимизировать нагрузку."
    return f"Среднее время — {avg_hours:.1f} ч, {avg_weekend:.0f}% задач затрагивают выходные. Необходимо пересмотреть приоритизацию."


def build_reports_locally(tasks, dealer_map):
    dealers = {}

    for task in tasks:
        raw_dealer = str(task.get("dealer", "")).strip()
        if not raw_dealer:
            continue

        dealer = (dealer_map.get(raw_dealer) or raw_dealer).strip() or raw_dealer
        task_name = str(task.get("task_name", "")).strip() or f"task_{id(task)}"
        start = parse_dt(task.get("start"))
        end = parse_dt(task.get("end"))
        responsible = (task.get("responsible") or "").strip()
        team = (task.get("team") or "").strip()

        d = dealers.setdefault(dealer, {
            "tasks_set": set(),
            "starts": [],
            "ends": [],
            "teams": set(),
            "labels": {},
        })

        d["tasks_set"].add(task_name)
        if start:
            d["starts"].append(start)
        if end:
            d["ends"].append(end)
        if team:
            d["teams"].add(team)

        dur = biz_hours(start, end)
        wknd = has_weekend(start, end)
        labels = set(normalize_labels(task.get("labels") or []))

        for label in labels:
            l = d["labels"].setdefault(label, {
                "task_ids": set(),
                "durations": [],
                "weekend_flags": [],
                "resp_counts": defaultdict(int),
            })
            l["task_ids"].add(task_name)
            l["durations"].append(dur)
            l["weekend_flags"].append(1 if wknd else 0)
            if responsible:
                l["resp_counts"][responsible] += 1

    reports = []

    for dealer_name in sorted(dealers.keys()):
        d = dealers[dealer_name]
        starts = d["starts"]
        ends = d["ends"]

        if starts and ends:
            period = f"{min(starts).strftime('%m/%d/%y')} – {max(ends).strftime('%m/%d/%y')}"
        else:
            period = ""

        labels_out = []
        for label_name in sorted(d["labels"].keys()):
            l = d["labels"][label_name]
            count = len(l["task_ids"])
            durations = l["durations"]
            avg_h = round(sum(durations) / len(durations), 2) if durations else 0.0
            total_h = round(sum(durations), 1) if durations else 0.0
            wknd_pct = round(sum(l["weekend_flags"]) / len(l["weekend_flags"]) * 100, 1) if l["weekend_flags"] else 0.0
            top_resp = sorted(l["resp_counts"].items(), key=lambda kv: kv[1], reverse=True)[:2]
            resp_text = ", ".join(name for name, _ in top_resp)

            labels_out.append({
                "Метка": label_name,
                "Кол-во задач по метке": count,
                "Среднее время выполнения (часы)": avg_h,
                "Среднее время выполнения (минуты)": round(avg_h * 60),
                "Общее время выполнения (часы)": total_h,
                "Задачи с выходными (%)": wknd_pct,
                "Основные ответственные": resp_text,
            })

        report = {
            "dealer": dealer_name,
            "total_tasks": len(d["tasks_set"]),
            "period": period,
            "teams": sorted(d["teams"]),
            "labels": labels_out,
            "conclusion": local_fallback_conclusion(labels_out),
        }
        reports.append(report)

    return reports


def enrich_conclusions_with_openai(client, model, reports, api_timeout):
    if not reports:
        return {}

    lightweight = [
        {
            "dealer": r["dealer"],
            "total_tasks": r["total_tasks"],
            "period": r["period"],
            "teams": r["teams"],
            "labels": [
                {
                    "Метка": l["Метка"],
                    "Кол-во задач по метке": l["Кол-во задач по метке"],
                    "Среднее время выполнения (часы)": l["Среднее время выполнения (часы)"],
                    "Задачи с выходными (%)": l["Задачи с выходными (%)"],
                }
                for l in r["labels"]
            ],
        }
        for r in reports
    ]

    completion = request_with_retry(lambda: client.chat.completions.create(
        model=model,
        timeout=api_timeout,
        temperature=0.2,
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": CONCLUSION_PROMPT},
            {
                "role": "user",
                "content": "Агрегированные метрики по дилерам JSON:\n" + json.dumps(lightweight, ensure_ascii=False),
            },
        ],
    ))

    payload = parse_json_from_response(completion.choices[0].message.content)
    rows = payload.get("conclusions") if isinstance(payload, dict) else None
    if not isinstance(rows, list):
        raise ValueError("OpenAI conclusion response must contain conclusions list")

    by_dealer = {}
    for row in rows:
        if not isinstance(row, dict):
            continue
        dealer = str(row.get("dealer", "")).strip()
        conclusion = str(row.get("conclusion", "")).strip()
        if dealer and conclusion:
            by_dealer[dealer] = conclusion

    return by_dealer


def analyze(input_json, out_json):
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY is not set")

    model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    api_timeout = int(os.getenv("OPENAI_API_TIMEOUT", "60"))
    normalize_batch = int(os.getenv("OPENAI_NORMALIZE_BATCH", "200"))

    with open(input_json, "r", encoding="utf-8") as f:
        payload = json.load(f)

    tasks = payload.get("tasks", []) if isinstance(payload, dict) else []
    if not isinstance(tasks, list) or not tasks:
        raise ValueError("No tasks found in input JSON")

    raw_dealers = sorted({(t.get("dealer") or "").strip() for t in tasks if (t.get("dealer") or "").strip()})
    if not raw_dealers:
        raise ValueError("No dealers found in input JSON")

    client = OpenAI(api_key=api_key)

    print(f"Normalize dealer names via OpenAI: {len(raw_dealers)} raw names")
    dealer_map = normalize_dealer_names(client, model, raw_dealers, api_timeout, normalize_batch)

    print("Aggregate metrics locally (fast deterministic calculations)")
    reports = build_reports_locally(tasks, dealer_map)

    print(f"Generate conclusions via OpenAI: {len(reports)} dealers")
    try:
        concl_map = enrich_conclusions_with_openai(client, model, reports, api_timeout)
        for r in reports:
            r["conclusion"] = concl_map.get(r["dealer"], r["conclusion"])
    except Exception as err:
        print(f"OpenAI conclusion enrichment failed, keep local conclusions: {err}")

    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(reports, f, ensure_ascii=False, indent=2)

    print(f"Model: {model}")
    print(f"Tasks: {len(tasks)}")
    print(f"Raw dealers: {len(raw_dealers)}")
    print(f"Dealers in response: {len(reports)}")
    print(f"Saved: {out_json}")


if __name__ == "__main__":
    analyze(
        sys.argv[1] if len(sys.argv) > 1 else "output/tasks.json",
        sys.argv[2] if len(sys.argv) > 2 else "output/dealers.json",
    )

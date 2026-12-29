"""Шаг 2. Разбор по правилам.

Правила делают дешёвую часть работы: отсекают записи, которые точно не опен-колл (итоги,
приглашения на открытие), и вынимают то, что записано однозначно, — срок, взнос, постоянный набор.
Всё, что требует понимания текста, остаётся модели (шаг 3).

Запуск:
    python app/parse.py
"""

import re
from datetime import date

from store import connect

MONTHS = ["январ", "феврал", "март", "апрел", "ма", "июн", "июл", "август", "сентябр", "октябр", "ноябр", "декабр"]

CALL_WORDS = ("опен-колл", "open call", "open-call", "приём заявок", "прием заявок", "заявки принима",
              "принимаем заявки", "принимает заявки", "принимают заявки", "принимает портфолио", "подать заявку", "дедлайн")
STOP_WORDS = ("подводим итоги", "итоги опен-колла", "список победителей", "приглашаем на открытие", "вернисаж")
OPEN_ENDED = ("постоянно", "без срока", "круглый год", "в течение всего года")

DAY_MONTH = re.compile(r"(?:до|по|дедлайн\W{0,3}|deadline\W{0,3})\s*(\d{1,2})\s+(" + "|".join(MONTHS) + r")[а-я]*\s*(\d{4})?",
                       re.IGNORECASE)
DOTTED = re.compile(r"(?:до|по|дедлайн\W{0,3}|deadline\W{0,3})\s*(\d{1,2})\.(\d{2})\.(\d{4})", re.IGNORECASE)
PAID = re.compile(r"(?:взнос|участие)[^.\n]{0,40}?(\d[\d\s\u00a0]*)\s*(₽|руб|евро|€)", re.IGNORECASE)


def looks_like_call(text):
    low = text.lower()
    return any(w in low for w in CALL_WORDS) and not any(w in low for w in STOP_WORDS)


def find_deadline(text, published):
    """Последний день подачи. Год не назван — ближайшая такая дата после публикации."""
    m = DOTTED.search(text)
    if m:
        try:
            return date(int(m.group(3)), int(m.group(2)), int(m.group(1))).isoformat()
        except ValueError:
            return ""
    m = DAY_MONTH.search(text)
    if not m:
        return ""
    day = int(m.group(1))
    month = next(i for i, name in enumerate(MONTHS, 1) if m.group(2).lower() == name)
    start = date.fromisoformat(published)
    try:
        if m.group(3):
            return date(int(m.group(3)), month, day).isoformat()
        found = date(start.year, month, day)
        return (found if found >= start else date(start.year + 1, month, day)).isoformat()
    except ValueError:
        return ""


def find_fee(text):
    low = text.lower()
    if "бесплатн" in low or "без взноса" in low or "взноса нет" in low:
        return "бесплатно"
    m = PAID.search(text)
    if m:
        unit = "₽" if m.group(2) in ("₽", "руб") else "евро"
        return f"платно, {' '.join(m.group(1).split())} {unit}"
    return ""


def run(db):
    db.execute("DELETE FROM calls")
    rows = db.execute("SELECT * FROM posts").fetchall()
    kept = 0
    for r in rows:
        if not looks_like_call(r["text"]):
            continue
        kept += 1
        open_ended = any(w in r["text"].lower() for w in OPEN_ENDED)
        deadline = "" if open_ended else find_deadline(r["text"], r["published"])
        db.execute("INSERT INTO calls VALUES (?,?,?,?,?)",
                   (r["channel"], r["post_id"], deadline, int(open_ended), find_fee(r["text"])))
    db.commit()
    return f"записей: {len(rows)}, похожих на опен-колл: {kept}"


if __name__ == "__main__":
    print(run(connect()))

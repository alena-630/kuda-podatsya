"""Шаг 1. Сбор записей.

В полной версии сервиса этот шаг каждый день читает каналы Telegram и сайты площадок.
В демо-версии записи берутся из файла data/sample_posts.json. Это учебные объявления:
организаторы, каналы и адреса в них вымышлены.

Чтобы демо не устаревало, даты в учебных текстах записаны отметками:
    {+12}   — через 12 дней от сегодняшнего дня, в виде «10 января 2027»
    {+12.}  — то же, в виде «10.01.2027»
    {-6}    — шесть дней назад
При загрузке отметки заменяются настоящими датами.

Запуск:
    python app/collect.py
"""

import json
import re
from datetime import date, timedelta

from store import DATA, connect

MONTHS = ["января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа",
          "сентября", "октября", "ноября", "декабря"]
MARK = re.compile(r"\{([+-]\d+)(\.?)\}")


def real_dates(text, today):
    def put(m):
        d = today + timedelta(days=int(m.group(1)))
        return d.strftime("%d.%m.%Y") if m.group(2) else f"{d.day} {MONTHS[d.month - 1]} {d.year}"
    return MARK.sub(put, text)


def run(db, today=None):
    today = today or date.today()
    posts = json.loads((DATA / "sample_posts.json").read_text(encoding="utf-8"))
    db.execute("DELETE FROM posts")
    for p in posts:
        published = (today - timedelta(days=p["days_ago"])).isoformat()
        db.execute("INSERT INTO posts VALUES (?,?,?,?,?)",
                   (p["channel"], p["post_id"], published, real_dates(p["text"], today), "\n".join(p["links"])))
    db.commit()
    return f"записей: {len(posts)}"


if __name__ == "__main__":
    print(run(connect()))

"""Страница со списком опен-коллов.

Запуск:
    python app/run.py      # собрать карточки
    python app/web.py      # открыть http://127.0.0.1:5056
"""

import sqlite3
from datetime import date, timedelta

from flask import Flask, g, render_template, request, url_for

from store import DB, USER_DB

app = Flask(__name__)

VIEWS = [("all", "Все"), ("want", "Хочу участвовать"), ("open", "Без срока"), ("past", "Недавно закончились")]
TYPES = [
    ("exhibition", "Выставки", ("выставка",)),
    ("fair", "Ярмарки", ("ярмарка",)),
    ("residency", "Резиденции", ("резиденция",)),
    ("grant", "Гранты и стипендии", ("грант или стипендия",)),
    ("prize", "Конкурсы и премии", ("конкурс или премия",)),
    ("other", "Другое", ("фестиваль", "обучение", "публикация", "другое")),
]
MEDIA = ["фотография", "видео и кино", "живопись", "графика", "скульптура и объект", "инсталляция",
         "перформанс", "цифровое и медиаискусство", "звук", "текстиль", "паблик-арт", "текст и литература"]
MONTHS = ["января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа",
          "сентября", "октября", "ноября", "декабря"]
KEEP_PAST = 30      # сколько дней после срока строка хранится на вкладке «Недавно закончились»


def db():
    if "db" not in g:
        g.db = sqlite3.connect(DB)
        g.db.row_factory = sqlite3.Row
    return g.db


def udb():
    """Отметки пользователя — в отдельной базе: пересборка карточек их не стирает."""
    if "udb" not in g:
        g.udb = sqlite3.connect(USER_DB)
        g.udb.execute("CREATE TABLE IF NOT EXISTS marks (item_key TEXT PRIMARY KEY)")
    return g.udb


@app.teardown_appcontext
def close_db(_):
    for name in ("db", "udb"):
        if name in g:
            g.pop(name).close()


def chosen(param, allowed):
    return [v for v in request.args.get(param, "").split(",") if v in allowed]


def link(**change):
    """Адрес этой же страницы с изменённым выбором; пустое значение убирает параметр."""
    args = {**request.args, **change}
    return url_for("index", **{k: v for k, v in args.items() if v})


def toggled(param, value, order):
    """Список после щелчка по одному из пунктов: добавить или убрать."""
    now = chosen(param, order)
    now = [v for v in now if v != value] if value in now else now + [value]
    return ",".join(v for v in order if v in now)


app.jinja_env.globals.update(link=link, toggled=toggled)


@app.route("/")
def index():
    type_keys = [k for k, _, _ in TYPES]
    view = request.args.get("view", "all")
    view = view if view in dict(VIEWS) else "all"
    types, media_on = chosen("type", type_keys), chosen("media", MEDIA)
    fee = request.args.get("fee", "")       # '', 'free', 'paid'
    geo = request.args.get("geo", "")       # '', 'ru', 'intl'
    # Поиск: все слова запроса должны встретиться в карточке. Ищет по всем вкладкам, фильтры при поиске не действуют.
    q = " ".join(request.args.get("q", "").split())[:80]
    words = q.lower().replace("ё", "е").split()

    today = date.today()
    wanted = {r[0] for r in udb().execute("SELECT item_key FROM marks")}
    type_of = {cat: key for key, _, cats in TYPES for cat in cats}
    view_counts = {key: 0 for key, _ in VIEWS}
    type_counts = {key: 0 for key in type_keys}
    items = []
    for r in db().execute("SELECT * FROM items"):
        days = (date.fromisoformat(r["deadline"]) - today).days if r["deadline"] else None
        past = days is not None and days < 0
        if past and days < -KEEP_PAST:
            continue
        media = [m for m in r["media"].split(", ") if m]
        if words:
            hay = " ".join(r[k] or "" for k in ("title", "organizer", "text", "place", "category")).lower().replace("ё", "е")
            if not all(w in hay for w in words):
                continue
        else:
            if geo and r["scope"] != geo:
                continue
            if fee == "free" and not r["fee"].startswith("бесплатно"):
                continue
            if fee == "paid" and not r["fee"].startswith("платно"):
                continue
            # Медиум не назван или принимаются любые — строку оставляем: решает пользователь.
            if media_on and media and media != ["все медиумы"] and not set(media) & set(media_on):
                continue
        open_ended = r["term"] == "без срока"
        in_view = {"all": not past, "want": r["key"] in wanted and not past, "open": open_ended, "past": past}
        for v, yes in in_view.items():
            view_counts[v] += yes
        if not words and not in_view[view]:
            continue
        kind = type_of.get(r["category"], "other")
        type_counts[kind] += 1
        if not words and types and kind not in types:
            continue
        items.append({**dict(r), "days": days, "want": r["key"] in wanted, "media_list": media,
                      "deadline_text": date.fromisoformat(r["deadline"]).strftime("%d.%m.%y") if r["deadline"] else "",
                      "posts": r["posts"].split("\n"),
                      "group": ("Срок прошёл — строки хранятся 30 дней" if past else "Без срока" if open_ended
                                else "Срок не указан" if days is None else "На этой неделе" if days <= 7
                                else "В ближайший месяц" if days <= 31 else "Позже")})
    # Сначала те, у кого срок ближе; без найденного срока — следом; постоянный набор — последним блоком.
    items.sort(key=lambda i: (i["deadline"] or ("9999-2" if i["term"] == "без срока" else "9999-1"), i["title"].lower()))
    if view == "past" and not words:
        items.sort(key=lambda i: i["deadline"], reverse=True)
    if words:               # в поиске закончившиеся — в конце
        items.sort(key=lambda i: i["days"] is not None and i["days"] < 0)
    return render_template("index.html", items=items, views=VIEWS, types=TYPES, type_keys=type_keys, view=view,
                           types_on=types, media_on=media_on, media_all=MEDIA, fee=fee, geo=geo, q=q,
                           view_counts=view_counts, type_counts=type_counts,
                           today=f"{today.day} {MONTHS[today.month - 1]} {today.year}")


@app.post("/mark")
def mark():
    """Галочка «Хочу участвовать» ставится и снимается без перезагрузки страницы."""
    key = request.form["key"]
    if request.form.get("on") == "1":
        udb().execute("INSERT OR IGNORE INTO marks VALUES (?)", (key,))
    else:
        udb().execute("DELETE FROM marks WHERE item_key = ?", (key,))
    udb().commit()
    return "", 204


if __name__ == "__main__":
    if not DB.exists():
        raise SystemExit("Сначала соберите карточки: python app/run.py")
    app.run(host="127.0.0.1", port=5056, debug=False)

"""Шаг 4. Сборка карточек.

Один опен-колл — одна карточка, даже если о нём написали несколько каналов. Записи склеиваются
по адресу заявки, а если адреса нет — по организатору и сроку. Срок и взнос, найденные правилами,
важнее пересказа модели.

Запуск:
    python app/build.py
"""

import json

from store import connect


CATEGORIES = ("выставка", "ярмарка", "резиденция", "грант или стипендия", "конкурс или премия",
              "фестиваль", "публикация", "обучение")


def category(answer):
    """Категория из списка; модель иногда отвечает своим словом («премия») — приводим к списку."""
    said = (answer.get("category") or "").lower()
    return next((c for c in CATEGORIES if said and (said == c or said in c.split(" или "))), "другое")


def fee(found, answer):
    """«Бесплатно» берём только из правил: модель склонна писать его и там, где о взносе не сказано."""
    said = answer.get("fee") or ""
    return found or (said if said.startswith("платно") else "")


def card_key(answer, links, deadline):
    url = answer.get("apply_url") or (links[0] if links else "")
    if url:
        return url.split("?")[0].rstrip("/").lower()
    return f"{(answer.get('organizer') or '').lower()}|{deadline}"


def run(db):
    db.execute("DELETE FROM items")
    rows = db.execute("""SELECT p.*, c.deadline, c.open_ended, c.fee, l.answer FROM posts p
                         JOIN calls c USING (channel, post_id) JOIN llm l USING (channel, post_id)
                         ORDER BY p.published""").fetchall()
    cards, dropped = {}, 0
    for r in rows:
        a = json.loads(r["answer"])
        if not a.get("is_open_call"):
            dropped += 1
            continue
        links = [u for u in r["links"].split("\n") if u]
        open_ended = bool(r["open_ended"] or a.get("open_ended"))
        deadline = "" if open_ended else (r["deadline"] or a.get("deadline") or "")
        key = card_key(a, links, deadline)
        post = f"{r['channel']}/{r['post_id']}"
        if key in cards:                       # тот же опен-колл из другого источника
            card = cards[key]
            card["posts"].append(post)
            if len(r["text"]) > len(card["text"]):
                card["text"] = r["text"]
            for field in ("deadline", "fee"):  # чего не было в первой записи, берём из второй
                card[field] = card[field] or {"deadline": deadline, "fee": fee(r["fee"], a)}[field]
            continue
        cards[key] = {
            "key": key, "title": a.get("summary") or r["text"].split("\n")[0][:110],
            "organizer": a.get("organizer") or "", "category": category(a),
            "deadline": deadline, "term": "без срока" if open_ended else "",
            "fee": fee(r["fee"], a), "media": ", ".join(a.get("media") or []),
            "audience": ", ".join(a.get("audience") or []), "place": a.get("place") or "",
            "scope": "intl" if a.get("scope") == "intl" else "ru", "gives": a.get("gives") or "",
            "form": a.get("apply_url") or (links[0] if links else ""),
            "posts": [post], "text": r["text"], "published": r["published"],
        }
    for c in cards.values():
        c["posts"] = "\n".join(c["posts"])
        db.execute("INSERT INTO items VALUES (:key,:title,:organizer,:category,:deadline,:term,:fee,:media,"
                   ":audience,:place,:scope,:gives,:form,:posts,:text,:published)", c)
    db.commit()
    return f"карточек: {len(cards)}, склеено повторов: {len(rows) - dropped - len(cards)}, отсеяно моделью: {dropped}"


if __name__ == "__main__":
    print(run(connect()))

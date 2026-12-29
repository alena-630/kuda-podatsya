"""Шаг 3. Разбор моделью.

Языковая модель читает объявление и возвращает поля в едином виде: опен-колл это или нет,
организатор, суть одной строкой, категория, медиумы, для кого, место, что получает участник.

Демо запускается без модели: ответы для учебных записей сохранены в data/sample_answers.json.
С ключом --ollama записи читает локальная модель через Ollama (https://ollama.com), ничего
не отправляя в облачные сервисы.

Запуск:
    python app/model.py                         # сохранённые ответы
    python app/model.py --ollama                # живой разбор локальной моделью
    python app/model.py --ollama --save         # и записать ответы в data/sample_answers.json
"""

import argparse
import json
import urllib.request

from store import DATA, connect

OLLAMA = "http://127.0.0.1:11434/api/chat"
ANSWERS = DATA / "sample_answers.json"

CATEGORIES = ["выставка", "ярмарка", "резиденция", "грант или стипендия", "конкурс или премия",
              "фестиваль", "публикация", "обучение", "другое"]
MEDIA = ["фотография", "видео и кино", "живопись", "графика", "скульптура и объект", "инсталляция",
         "перформанс", "цифровое и медиаискусство", "звук", "текстиль", "паблик-арт", "текст и литература"]
AUDIENCE = ["художники", "кураторы", "исследователи и критики", "дизайнеры и архитекторы", "писатели и драматурги"]

PROMPT = """Ты разбираешь объявления для художников. Прочитай запись и верни JSON с полями:
- "is_open_call": true, если это приглашение подать заявку на выставку, ярмарку, резиденцию, грант, конкурс, фестиваль, публикацию или лабораторию. false — реклама курса или услуг, анонс для зрителей, итоги, подборка.
- "organizer": кто проводит и принимает заявки — название галереи, фонда, фестиваля. Канал, который пересказывает чужое объявление, организатором не считается. Не назван — "".
- "summary": суть одной строкой до 110 знаков, без слов «опен-колл» и без срока.
- "category": одно из: {categories}.
- "deadline": последний день подачи, ГГГГ-ММ-ДД. Запись опубликована {published}. Срока нет — "".
- "open_ended": true, если заявки принимают постоянно.
- "fee": "бесплатно", "платно" или "платно, СУММА" — о взносе за участие. "бесплатно" — только если в тексте прямо сказано, что участие бесплатное или взноса нет. О взносе не сказано — "".
- "media": список из: {media}. Принимаются любые — ["все медиумы"]. Не сказано — [].
- "audience": список из: {audience}.
- "scope": "ru", если проходит в России или проводит российский организатор; "intl" — если за рубежом.
- "place": город и страна, где проходит событие; не названы — "".
- "gives": что получает участник, коротко; не сказано — "".
- "apply_url": адрес, куда подавать заявку; нет — "".

Пиши по-русски. Ничего не выдумывай: чего нет в тексте, оставляй пустым. Верни только JSON.

Запись:
{text}"""


def ask(model, text, published):
    prompt = (PROMPT.replace("{categories}", ", ".join(CATEGORIES)).replace("{media}", ", ".join(MEDIA))
              .replace("{audience}", ", ".join(AUDIENCE)).replace("{published}", published).replace("{text}", text))
    body = json.dumps({"model": model, "stream": False, "format": "json", "think": False,
                       "options": {"temperature": 0, "num_predict": 1000},
                       "messages": [{"role": "user", "content": prompt}]}).encode()
    req = urllib.request.Request(OLLAMA, data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=300) as resp:
        return json.loads(json.loads(resp.read())["message"]["content"])


def run(db, ollama=False, model="gemma4:26b", save=False):
    db.execute("DELETE FROM llm")
    rows = db.execute("SELECT p.* FROM posts p JOIN calls USING (channel, post_id)").fetchall()
    saved = {} if ollama else json.loads(ANSWERS.read_text(encoding="utf-8"))
    done = 0
    for r in rows:
        name = f"{r['channel']}/{r['post_id']}"
        if ollama:
            try:
                answer = ask(model, r["text"], r["published"])
            except Exception as err:        # сеть, сбой модели, кривой JSON — запись остаётся неразобранной
                print(f"  {name}: не разобрано ({err})")
                continue
            saved[name] = answer
        elif name in saved:
            answer = saved[name]
        else:
            continue
        db.execute("INSERT INTO llm VALUES (?,?,?)", (r["channel"], r["post_id"], json.dumps(answer, ensure_ascii=False)))
        done += 1
    db.commit()
    if ollama and save:
        # Срок в сохранённых ответах не хранится: даты учебных записей сдвигаются при каждой загрузке,
        # и срок берётся из правил (шаг 2).
        for answer in saved.values():
            answer.pop("deadline", None)
        ANSWERS.write_text(json.dumps(saved, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    passed = sum(1 for (a,) in db.execute("SELECT answer FROM llm") if json.loads(a).get("is_open_call"))
    return f"разобрано: {done} из {len(rows)}, опен-коллов: {passed}" + (f", модель {model}" if ollama else ", ответы из файла")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Разбор объявлений моделью")
    ap.add_argument("--ollama", action="store_true", help="читать записи локальной моделью через Ollama")
    ap.add_argument("--model", default="gemma4:26b", help="название модели в Ollama")
    ap.add_argument("--save", action="store_true", help="записать ответы модели в data/sample_answers.json")
    args = ap.parse_args()
    print(run(connect(), args.ollama, args.model, args.save))

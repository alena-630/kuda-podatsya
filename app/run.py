"""Весь прогон по порядку: сбор → правила → модель → карточки.

В полной версии этот прогон запускается каждый день по расписанию и пишет журнал.

Запуск:
    python app/run.py              # на учебных данных, ответы модели из файла
    python app/run.py --ollama     # записи читает локальная модель через Ollama
"""

import argparse
import time

import build
import collect
import model
import parse
from store import DB, connect

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Прогон: от записей до карточек")
    ap.add_argument("--ollama", action="store_true", help="читать записи локальной моделью через Ollama")
    ap.add_argument("--model", default="gemma4:26b", help="название модели в Ollama")
    args = ap.parse_args()

    DB.unlink(missing_ok=True)
    db = connect()
    steps = [("сбор записей", lambda: collect.run(db)),
             ("разбор по правилам", lambda: parse.run(db)),
             ("разбор моделью", lambda: model.run(db, args.ollama, args.model)),
             ("сборка карточек", lambda: build.run(db))]
    for name, step in steps:
        start = time.time()
        print(f"{name}: {step()} ({time.time() - start:.0f} с)")
    print("Готово. Страница: python app/web.py")

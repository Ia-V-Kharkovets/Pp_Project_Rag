"""Прогон контрольного набора: python eval/run_eval.py <курс> [модель]

Проверяет поиск (нужный файл и страница среди найденных), ключевые элементы,
наличие ссылки и отказы. Автооценка — только фильтр, итог ставит человек:
в отчёте есть пустая колонка для ручной оценки.
"""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from rag.answer import answer  # noqa: E402
from rag.config import LLM_MODEL  # noqa: E402

HERE = Path(__file__).resolve().parent


def check(q, a):
    if not q["answerable"]:
        return "отказ" if a.refused else "выдумал"
    if a.refused:
        return "ложный отказ"
    hit = any(s.file == q["file"] and s.page in q["pages"] for s in a.sources)
    keys = all(k.lower() in a.text.lower() for k in q["keys"])
    if not keys:
        return "нет ключевых элементов"
    if not a.cited:
        return "без ссылки"
    return "верно" if hit else "верно, поиск мимо"


def main():
    course = sys.argv[1]
    model = sys.argv[2] if len(sys.argv) > 2 else LLM_MODEL
    questions = json.loads((HERE / f"questions_{course}.json").read_text(encoding="utf-8"))
    rows = []
    for q in questions:
        t = time.time()
        a = answer(course, q["question"], model=model)
        verdict = check(q, a)
        best = a.sources[0].distance if a.sources else None
        rows.append((q, a, verdict, time.time() - t, best))
        print(f"#{q['id']:>2} {verdict:<22} {time.time() - t:5.1f} с  d={best:.2f}  {q['question']}")

    ok = sum(v in ("верно", "отказ") for _, _, v, _, _ in rows)
    out = HERE / f"report_{course}_{model.replace(':', '_')}.md"
    lines = [f"# Отчёт: {course}, {model}", "", f"Автооценка: {ok}/{len(rows)}", "",
             "| # | Вопрос | Автооценка | Время, с | Расстояние | Ответ | Ручная оценка |",
             "| --- | --- | --- | --- | --- | --- | --- |"]
    for q, a, v, dt, d in rows:
        text = a.text.replace("\n", " ").replace("|", "\\|")
        lines.append(f"| {q['id']} | {q['question']} | {v} | {dt:.1f} | {d:.2f} | {text} | |")
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\n{ok}/{len(rows)} · отчёт: {out}")


if __name__ == "__main__":
    main()

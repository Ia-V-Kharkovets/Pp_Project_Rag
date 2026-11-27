# RAG-наставник

Ассистент отвечает студентам только по материалам курса и ставит ссылку на фрагмент:
файл, страницу, раздел. LLM и эмбеддинги работают в Docker-контейнере Ollama,
векторный индекс хранится в Docker-контейнере Qdrant.


## Запуск

```bash
# В Windows должен быть запущен Docker Desktop.
docker start olama qdrant
docker exec olama ollama pull llama3.2:latest
docker exec olama ollama pull bge-m3:latest

# В WSL, из каталога проекта:
export PYTHONPATH="$PWD/.venv/lib/python3.14/site-packages"
python -m rag.ingest pilot                         # индекс курса из courses/pilot/
python -m streamlit run app.py --server.address 0.0.0.0 --server.port 8501
python eval/run_eval.py pilot                      # контрольный набор → eval/report_*.md
```

Интерфейс: `http://localhost:8501`.

Настройки можно переопределить переменными окружения `OLLAMA_URL`, `QDRANT_URL`,
`LLM_MODEL` и `EMBED_MODEL`. По умолчанию используются
`http://localhost:11434`, `http://localhost:6333`, `llama3.2:latest` и `bge-m3:latest`.

## Новый курс

1. Положить методички (PDF/MD/TXT) в `courses/<курс>/`.
2. `python -m rag.ingest <курс>`.
3. Написать контрольный набор `eval/questions_<курс>.json` (формат как у `questions_pilot.json`).

Код конвейера менять не нужно. Повторная индексация пересоздаёт только коллекцию
с именем этого курса; другие коллекции Qdrant не изменяются.

## Устройство

| Файл | Что делает |
| --- | --- |
| `rag/config.py` | модели, адреса Docker-сервисов, размер чанка 1000/200, top-k, порог расстояния 0.6 |
| `rag/ingest.py` | текст по страницам + раздел из закладок PDF → чанки → bge-m3 → Qdrant |
| `rag/answer.py` | поиск в Qdrant, отсечение по порогу, промпт «только по фрагментам, ссылка [n]» |
| `app.py` | Streamlit-чат с раскрывающимися источниками и диагностикой ошибок |
| `eval/run_eval.py` | автооценка + отчёт с колонкой для ручной оценки |
| `scripts/get_progit.py` | нарезка Pro Git на три пилотных PDF |

## Выводы прежнего пилота (26.09.2026, Ollama + ChromaDB)

- qwen2.5 7B: 14/14, около 20 с на ответ на GTX 1660 SUPER 6 ГБ (21% слоёв на CPU).
- qwen2.5 3B: 43%, выдумывает ответы на провокации (bisect, stash), поэтому не подходит.
- Порог расстояния отсекает только посторонние вопросы; отказ на соседних темах решает LLM.

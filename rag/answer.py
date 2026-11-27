"""Ответ на вопрос студента только по материалам курса, со ссылками [n]."""
import re
from dataclasses import dataclass, field

from .config import TOP_K, DISTANCE_THRESHOLD, REFUSAL, LLM_MODEL
from .ingest import get_client
from .llm import embed, generate

SYSTEM = f"""Ты наставник курса. Отвечай ТОЛЬКО по приведённым фрагментам материалов.
В конце КАЖДОГО предложения ставь номер фрагмента, откуда оно взято, в квадратных
скобках: «Используйте git commit --amend [3].» Ответ без таких ссылок считается ошибкой.
Не используй общие знания. Если во фрагментах нет ответа, ответь ровно:
«{REFUSAL}»
Если тема только упомянута без подробностей, так и скажи и укажи, где упомянута.
Отвечай кратко, по-русски, команды приводи точно как во фрагментах."""


@dataclass
class Source:
    n: int
    file: str
    page: int
    section: str
    text: str
    distance: float


@dataclass
class Answer:
    text: str
    sources: list[Source] = field(default_factory=list)
    refused: bool = False

    @property
    def cited(self) -> list[int]:
        # модель пишет и [2], и [2, 4]
        return sorted({int(n) for grp in re.findall(r"\[([\d,\s]+)\]", self.text)
                       for n in re.findall(r"\d+", grp)})


def retrieve(course: str, question: str, k: int = TOP_K) -> list[Source]:
    client = get_client()
    if not client.collection_exists(course):
        raise RuntimeError(f"Коллекция Qdrant «{course}» не найдена. Выполните индексацию курса.")
    query_vector = embed([question])[0]
    result = client.query_points(
        collection_name=course,
        query=query_vector,
        limit=k,
        with_payload=True,
    )
    sources = []
    for i, point in enumerate(result.points, start=1):
        payload = point.payload or {}
        sources.append(Source(
            n=i,
            file=payload["file"],
            page=payload["page"],
            section=payload.get("section", ""),
            text=payload["text"],
            distance=1.0 - point.score,
        ))
    return sources


def answer(course: str, question: str, model: str = LLM_MODEL) -> Answer:
    sources = retrieve(course, question)
    if not sources or sources[0].distance > DISTANCE_THRESHOLD:
        return Answer(REFUSAL, sources, refused=True)
    context = "\n\n".join(f"[{s.n}] ({s.file}, стр. {s.page}) {s.text}" for s in sources)
    text = generate(SYSTEM, f"Фрагменты:\n{context}\n\nВопрос: {question}", model=model)
    result = Answer(text, sources, refused=REFUSAL.rstrip(".") in text)
    if not result.refused and not result.cited:
        # Небольшие локальные модели иногда игнорируют формат ссылок.
        # Привязываем ответ к лучшему результату поиска, а не скрываем источник.
        result.text = f"{result.text.rstrip()} [{sources[0].n}]"
    return result

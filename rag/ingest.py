"""Построение индекса курса: python -m rag.ingest <курс>.

Берёт PDF, MD и TXT из courses/<курс>/, режет текст на чанки и сохраняет
эмбеддинги, текст и метаданные в коллекции Qdrant с именем курса.
"""
import sys
import uuid
from pathlib import Path

from pypdf import PdfReader
from qdrant_client import QdrantClient, models

from .config import COURSES_DIR, QDRANT_URL, CHUNK_SIZE, CHUNK_OVERLAP
from .llm import embed


def get_client() -> QdrantClient:
    return QdrantClient(url=QDRANT_URL, timeout=60)


def _outline_sections(reader: PdfReader) -> dict[int, str]:
    """Номер страницы (с 1) → заголовок ближайшего раздела из закладок."""
    starts = []

    def walk(items):
        for it in items:
            if isinstance(it, list):
                walk(it)
            else:
                try:
                    starts.append((reader.get_destination_page_number(it) + 1, it.title))
                except Exception:
                    pass

    walk(reader.outline or [])
    starts.sort()
    sections, current = {}, ""
    for page in range(1, len(reader.pages) + 1):
        for p, title in starts:
            if p == page:
                current = title
        sections[page] = current
    return sections


def read_pages(path: Path) -> list[tuple[int, str, str]]:
    """Список (страница, раздел, текст)."""
    if path.suffix.lower() == ".pdf":
        reader = PdfReader(path)
        sections = _outline_sections(reader)
        return [(i, sections.get(i, ""), page.extract_text() or "")
                for i, page in enumerate(reader.pages, start=1)]
    return [(1, "", path.read_text(encoding="utf-8"))]


def split(pages: list[tuple[int, str, str]]) -> list[tuple[str, int, str]]:
    """Режет текст файла сквозь границы страниц, чтобы не рвать абзац на переходе.
    Возвращает (чанк, страница начала, раздел)."""
    text, starts = "", []
    for page, section, page_text in pages:
        starts.append((len(text), page, section))
        text += " ".join(page_text.split()) + " "

    def where(pos):
        page, section = starts[0][1], starts[0][2]
        for off, p, s in starts:
            if off > pos:
                break
            page, section = p, s
        return page, section

    chunks, start = [], 0
    while start < len(text):
        end = min(start + CHUNK_SIZE, len(text))
        if end < len(text) and " " in text[start:end]:
            end = text.rfind(" ", start, end)
        chunk = text[start:end].strip()
        if len(chunk) > 50:
            chunks.append((chunk, *where(start)))
        if end == len(text):
            break
        start = max(end - CHUNK_OVERLAP, start + 1)
    return chunks


def ingest(course: str) -> int:
    files = sorted(p for p in (COURSES_DIR / course).iterdir()
                   if p.suffix.lower() in {".pdf", ".md", ".txt"})
    if not files:
        sys.exit(f"Нет материалов в {COURSES_DIR / course}")

    points: list[models.PointStruct] = []
    for f in files:
        chunks = split(read_pages(f))
        for chunk_number, (chunk, page, section) in enumerate(chunks):
            point_id = str(uuid.uuid5(uuid.NAMESPACE_URL,
                                      f"{course}:{f.name}:{chunk_number}"))
            points.append(models.PointStruct(
                id=point_id,
                vector=[],
                payload={"file": f.name, "page": page, "section": section,
                         "text": chunk},
            ))
        print(f"{f.name}: {len(chunks)} фрагментов")

    if not points:
        sys.exit("В материалах курса нет текста для индексации")

    client = get_client()
    if client.collection_exists(course):
        client.delete_collection(course)

    vector_size: int | None = None
    total = 0
    for offset in range(0, len(points), 32):
        batch = points[offset:offset + 32]
        embeddings = embed([p.payload["text"] for p in batch])
        if len(embeddings) != len(batch):
            raise RuntimeError("Ollama вернула неверное число эмбеддингов")
        if vector_size is None:
            vector_size = len(embeddings[0])
            client.create_collection(
                collection_name=course,
                vectors_config=models.VectorParams(
                    size=vector_size, distance=models.Distance.COSINE),
            )
        for point, vector in zip(batch, embeddings):
            if len(vector) != vector_size:
                raise RuntimeError("Несовместимая размерность эмбеддинга")
            point.vector = vector
        client.upsert(collection_name=course, points=batch, wait=True)
        total += len(batch)
        print(f"Загружено в Qdrant: {total}/{len(points)}")

    print(f"Итого {total} фрагментов в коллекции Qdrant «{course}»")
    return total


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Использование: python -m rag.ingest <курс>")
    ingest(sys.argv[1])

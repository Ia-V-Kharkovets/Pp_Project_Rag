"""Общие настройки: Ollama и Qdrant запущены в Docker Desktop."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
COURSES_DIR = ROOT / "courses"

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
QDRANT_URL = os.getenv("QDRANT_URL", "http://localhost:6333")
LLM_MODEL = os.getenv("LLM_MODEL", "llama3.2:latest")
EMBED_MODEL = os.getenv("EMBED_MODEL", "bge-m3:latest")

CHUNK_SIZE = 1000
CHUNK_OVERLAP = 200
TOP_K = 8                       # при 5 правило про rebase (8-е место) не попадало в контекст

# Косинусное расстояние лучшего фрагмента. Настоящие вопросы: 0.25–0.43,
# соседние провокации: 0.40–0.44, посторонние вопросы: ~0.72.
# Порог отсекает только посторонние, отказ на соседних темах решает LLM.
DISTANCE_THRESHOLD = 0.6

MAX_ANSWER_TOKENS = 400         # 3B однажды зациклилась на 518 с
REFUSAL = "В материалах курса нет информации по этому вопросу."

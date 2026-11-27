"""Тонкая обёртка над HTTP API Ollama: эмбеддинги и генерация."""
import requests

from .config import OLLAMA_URL, EMBED_MODEL, LLM_MODEL, MAX_ANSWER_TOKENS


def embed(texts: list[str]) -> list[list[float]]:
    r = requests.post(f"{OLLAMA_URL}/api/embed",
                      json={"model": EMBED_MODEL, "input": texts}, timeout=600)
    r.raise_for_status()
    return r.json()["embeddings"]


def generate(system: str, prompt: str, model: str = LLM_MODEL) -> str:
    r = requests.post(f"{OLLAMA_URL}/api/chat", json={
        "model": model,
        "stream": False,
        "messages": [{"role": "system", "content": system},
                     {"role": "user", "content": prompt}],
        "options": {"temperature": 0.1, "num_predict": MAX_ANSWER_TOKENS},
    }, timeout=900)
    r.raise_for_status()
    return r.json()["message"]["content"].strip()

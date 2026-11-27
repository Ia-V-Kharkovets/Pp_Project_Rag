"""Чат с наставником: streamlit run app.py"""
import streamlit as st

from rag.answer import answer
from rag.config import COURSES_DIR, EMBED_MODEL, LLM_MODEL

st.set_page_config(page_title="RAG-наставник", page_icon="🎓")
st.title("RAG-наставник")

courses = sorted(p.name for p in COURSES_DIR.iterdir() if p.is_dir())
if not courses:
    st.error("В папке courses нет материалов курсов.")
    st.stop()

course = st.sidebar.selectbox("Курс", courses)
st.sidebar.caption(f"LLM: {LLM_MODEL}")
st.sidebar.caption(f"Эмбеддинги: {EMBED_MODEL}")

if "history" not in st.session_state:
    st.session_state.history = []

for role, text, sources in st.session_state.history:
    with st.chat_message(role):
        st.markdown(text)
        if sources:
            with st.expander("Источники"):
                for s in sources:
                    st.markdown(f"**[{s.n}]** {s.file}, стр. {s.page} · {s.section}\n\n> {s.text}")

if q := st.chat_input("Вопрос по материалам курса"):
    st.session_state.history.append(("user", q, []))
    try:
        with st.spinner("Ищу в материалах и формирую ответ…"):
            a = answer(course, q)
    except Exception as exc:
        st.session_state.history.append((
            "assistant",
            "Не удалось получить ответ. Проверьте, что контейнеры Ollama и Qdrant запущены, а курс проиндексирован.",
            [],
        ))
        st.session_state.last_error = str(exc)
    else:
        st.session_state.last_error = None
        shown = [s for s in a.sources if s.n in a.cited] if not a.refused else []
        st.session_state.history.append(("assistant", a.text, shown))
    st.rerun()

if st.session_state.get("last_error"):
    with st.sidebar.expander("Диагностика"):
        st.code(st.session_state.last_error)

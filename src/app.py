"""
Streamlit demo app.

Two views, switched via sidebar radio:
  - Student view: pick board/grade/subject, ask a doubt, get a grounded
    answer, say "still confused" for a simpler re-explanation, flag
    questions for review, get practice questions on flagged items/gaps.
  - Teacher view: dashboard of which students need attention on which topics.

Run:  streamlit run src/app.py
"""

import sys
from pathlib import Path

# Streamlit runs this file directly, so `src` isn't on sys.path by default.
# Add the project root (parent of this file's directory) so `from src import ...` works
# regardless of the working directory you launch streamlit from.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import streamlit as st

from src.doubt_agent import answer_doubt
from src.gap_tracker import (
    compute_gaps_for_student,
    compute_teacher_dashboard,
    flag_question,
    get_flagged_questions,
    log_interaction,
    mark_topic_resolved,
    unflag_question,
)
from src.practice_gen import generate_practice
from src.retriever import list_available_filters, list_indexed_sources

st.set_page_config(page_title="Nivaran — Grounded Doubt-Solving Agent", page_icon="📘", layout="wide")

ALL_OPTION = "All"  # sentinel shown in dropdowns to mean "don't filter on this field"


def render_sources(sources):
    if not sources:
        return
    tags = ", ".join(
        f"{s.get('board', '?')} {s.get('grade', '?')} {s.get('subject', '?')} · "
        f"{s['chapter']} (p.{s['page']})"
        for s in sources
    )
    st.caption(f"📖 Sources: {tags}")


def render_board_grade_subject_picker():
    """
    Sidebar dropdowns for board/grade/subject, populated from whatever is
    actually indexed (never lets the student pick a combination that has
    no content). Returns (board, grade, subject) with None for any field
    left on "All" — retrieval treats None as "search across all values".
    """
    filters = list_available_filters()

    if not filters["boards"]:
        st.sidebar.warning(
            "No content indexed yet. Add PDFs under `data/raw_pdfs/<Board>/<Grade>/"
            "<Subject>/` and run `python -m src.ingest`."
        )
        return None, None, None

    board_choice = st.sidebar.selectbox("Board", [ALL_OPTION] + filters["boards"])
    grade_choice = st.sidebar.selectbox("Grade", [ALL_OPTION] + filters["grades"])
    subject_choice = st.sidebar.selectbox("Subject", [ALL_OPTION] + filters["subjects"])

    board = None if board_choice == ALL_OPTION else board_choice
    grade = None if grade_choice == ALL_OPTION else grade_choice
    subject = None if subject_choice == ALL_OPTION else subject_choice
    return board, grade, subject


def render_knowledge_base_panel(board, grade, subject):
    """
    Sidebar panel showing exactly what's indexed for the CURRENT board/grade/
    subject selection — chapters and page ranges — so the student knows what
    they can actually ask about instead of guessing.
    """
    sources = list_indexed_sources(board=board, grade=grade, subject=subject)
    if not sources:
        st.sidebar.info("No chapters indexed for this selection yet.")
        return

    with st.sidebar.expander(f"📚 Available chapters ({len(sources)})", expanded=True):
        for s in sources:
            page_range = (
                f"pages {s['page_min']}–{s['page_max']}"
                if s["page_min"] is not None
                else "page range unknown"
            )
            label = f"{s['board']} · {s['grade']} · {s['subject']} — {s['chapter']}"
            st.write(f"**{label}**")
            st.caption(f"{page_range} · {s['chunk_count']} indexed sections")


def student_view(board, grade, subject):
    st.title("📘 Nivaran")
    st.caption("Ask your doubt — grounded answers from your textbook, with citations.")

    if board or grade or subject:
        scope_label = " / ".join(x for x in [board, grade, subject] if x) or "All content"
        st.caption(f"🔎 Searching within: **{scope_label}**")

    student_id = st.sidebar.text_input("Student name / ID", value="demo_student")
    # Very simple topic tag for the demo — replace with LLM topic classification later.
    topic_tag = st.sidebar.text_input(
        "Topic (helps track gaps — e.g. 'photosynthesis')", value=""
    )

    question = st.text_area("What's confusing you?", height=100)

    col1, col2 = st.columns(2)
    ask_clicked = col1.button("Ask", type="primary")
    confused_clicked = col2.button("Still confused — explain simpler")

    if "last_question" not in st.session_state:
        st.session_state.last_question = None

    if ask_clicked and question.strip():
        st.session_state.last_question = question
        with st.spinner("Looking through the textbook..."):
            result = answer_doubt(question, simpler=False, board=board, grade=grade, subject=subject)
        st.session_state.last_result = result
        log_interaction(
            student_id=student_id,
            topic=topic_tag or question[:40],
            question=question,
            needed_simpler=False,
        )

    if confused_clicked and st.session_state.last_question:
        with st.spinner("Let me explain that differently..."):
            result = answer_doubt(
                st.session_state.last_question, simpler=True, board=board, grade=grade, subject=subject
            )
        st.session_state.last_result = result
        log_interaction(
            student_id=student_id,
            topic=topic_tag or st.session_state.last_question[:40],
            question=st.session_state.last_question,
            needed_simpler=True,
        )

    if st.session_state.get("last_result"):
        result = st.session_state.last_result
        st.markdown("### Answer")
        st.write(result["answer"])
        render_sources(result["sources"])

        if st.button("🚩 Flag this question", key="flag_current_question"):
            flag_question(
                student_id=student_id,
                topic=topic_tag or st.session_state.last_question[:40],
                question=st.session_state.last_question,
                answer=result["answer"],
            )
            st.success("Question flagged — see 'Your flagged questions' below.")

    st.divider()

    # --- Manually flagged questions (full text), with practice + unflag actions ---
    st.markdown("### Your flagged questions")
    flagged = get_flagged_questions(student_id)
    if not flagged:
        st.info("No flagged questions yet — click 🚩 on an answer to flag it for review.")
    else:
        for item in flagged:
            with st.expander(f"🚩 {item['question']}"):
                st.markdown("**Question:**")
                st.write(item["question"])
                st.markdown("**Answer given:**")
                st.write(item["answer"])

                col_a, col_b = st.columns(2)
                if col_a.button(
                    "Generate practice on this",
                    key=f"flagged_practice_{item['question_id']}",
                ):
                    with st.spinner("Generating practice questions..."):
                        practice = generate_practice(
                            item["topic"], board=board, grade=grade, subject=subject
                        )
                    st.markdown(practice["questions_text"])
                    render_sources(practice["sources"])

                if col_b.button(
                    "✅ Unflag", key=f"unflag_{item['question_id']}"
                ):
                    unflag_question(student_id, item["question_id"])
                    st.success("Unflagged.")
                    st.rerun()

    st.divider()

    # --- Auto-detected topic gaps (repeated questions / needed simpler explanation) ---
    st.markdown("### Topics you keep struggling with (auto-detected)")
    gaps = compute_gaps_for_student(student_id)
    if not gaps:
        st.info("No flagged gaps yet — keep asking questions!")
    else:
        for gap in gaps:
            with st.expander(f"📌 {gap['topic']}  (asked {gap['count']}x)"):
                col_a, col_b = st.columns(2)
                if col_a.button(
                    f"Generate practice for '{gap['topic']}'", key=f"practice_{gap['topic']}"
                ):
                    with st.spinner("Generating practice questions..."):
                        practice = generate_practice(
                            gap["topic"], board=board, grade=grade, subject=subject
                        )
                    st.markdown(practice["questions_text"])
                    render_sources(practice["sources"])

                if col_b.button(
                    f"✅ Mark '{gap['topic']}' as understood", key=f"resolve_{gap['topic']}"
                ):
                    mark_topic_resolved(student_id, gap["topic"])
                    st.success(f"Marked '{gap['topic']}' as understood.")
                    st.rerun()


def teacher_view():
    st.title("👩‍🏫 Nivaran — Teacher Dashboard")
    st.caption("Students sorted by number of flagged topics needing attention.")

    dashboard = compute_teacher_dashboard()
    if not dashboard:
        st.info("No student activity logged yet.")
        return

    for row in dashboard:
        flag_count = len(row["flagged_topics"])
        icon = "🔴" if flag_count >= 2 else ("🟡" if flag_count == 1 else "🟢")
        with st.expander(
            f"{icon} {row['student_id']} — {flag_count} flagged topic(s), "
            f"{row['total_questions']} total questions"
        ):
            if row["flagged_topics"]:
                st.write("**Needs attention on:**")
                for t in row["flagged_topics"]:
                    st.write(f"- {t}")
            else:
                st.write("No flagged topics.")
            st.caption(f"Last active: {row['last_active']}")


def main():
    st.sidebar.title("📘 Nivaran")
    view = st.sidebar.radio("View", ["Student", "Teacher"])
    st.sidebar.divider()

    board, grade, subject = render_board_grade_subject_picker()
    render_knowledge_base_panel(board, grade, subject)
    st.sidebar.divider()

    if view == "Student":
        student_view(board, grade, subject)
    else:
        teacher_view()


if __name__ == "__main__":
    main()

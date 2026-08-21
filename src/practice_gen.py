"""
Adaptive Practice Generator.

Given a flagged topic gap, retrieves the same grounded textbook content used
by the doubt-solving agent and asks the LLM to generate targeted practice
questions with worked solutions — so practice stays consistent with what the
student was actually taught, not generic questions off the internet.
"""

from src.llm_client import ask_llm
from src.retriever import retrieve

SYSTEM_PROMPT = """You are a tutor creating targeted practice questions.

Rules:
- Base every question ONLY on the textbook excerpts provided.
- Generate questions that specifically target the student's weak topic.
- Vary difficulty: start easier, build up.
- For each question, provide a clear worked solution.
- Format as a numbered list: Question, then Solution, for each item.
- Keep solutions complete but efficient — thorough enough to teach the step,
  without padding. Finish every question and solution you start; do not
  begin a question you won't have room to fully answer.
"""


def generate_practice(topic: str, num_questions: int = 3, board=None, grade=None, subject=None):
    """
    Returns a dict: {questions_text, sources}
    Pass board/grade/subject to narrow retrieval to that slice of the
    knowledge base, same as answer_doubt().
    """
    chunks = retrieve(topic, board=board, grade=grade, subject=subject)
    context = "\n\n---\n\n".join(
        f"[Source: {c['chapter']}, page {c['page']}]\n{c['text']}" for c in chunks
    ) or "No relevant textbook content found."

    user_prompt = f"""Textbook excerpts on the topic "{topic}":

{context}

Generate {num_questions} practice questions (with worked solutions) that
specifically help a student who is struggling with "{topic}".
"""

    # Scale the budget with how many questions were asked for, rather than a
    # fixed cap — each question + worked solution needs real room, especially
    # for math/chemistry-style topics with multi-step solutions.
    max_tokens = 700 * num_questions

    questions_text = ask_llm(SYSTEM_PROMPT, user_prompt, max_tokens=max_tokens)

    sources = [{"chapter": c["chapter"], "page": c["page"]} for c in chunks]

    return {
        "questions_text": questions_text,
        "sources": sources,
    }

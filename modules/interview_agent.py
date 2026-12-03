
import requests

OLLAMA_URL = "http://localhost:11434"
CHAT_MODEL = "qwen2.5:1.5b"


def generate_response(prompt):
    """Generate a response using the local Ollama model."""

    response = requests.post(
        f"{OLLAMA_URL}/api/chat",
        json={
            "model": CHAT_MODEL,
            "messages": [
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            "stream": False
        },
        timeout=120
    )

    response.raise_for_status()

    return response.json()["message"]["content"].strip()


def generate_questions(role, experience, skills, resume_context=""):
    """Generate personalized interview questions."""

    prompt = f"""
You are HireEase AI, an interview preparation assistant.

Generate 5 useful interview questions for this candidate.

Target role: {role}
Experience level: {experience}
Candidate skills: {", ".join(skills)}

Relevant resume information:
{resume_context[:2000]}

Include a mix of:
- Technical questions
- Practical or project-based questions
- Problem-solving questions
- HR or behavioral questions

Make questions relevant to the candidate's experience level.

Return only a numbered list of 5 questions.
"""

    return generate_response(prompt)


def generate_followup(question, answer, resume_context=""):
    """Generate a relevant follow-up question."""

    prompt = f"""
You are conducting a supportive mock interview.

Previous question:
{question}

Candidate's answer:
{answer}

Relevant resume information:
{resume_context[:1500]}

Generate ONE relevant follow-up question.
It should explore the candidate's reasoning, experience,
or understanding.

Return only the question.
"""

    return generate_response(prompt)

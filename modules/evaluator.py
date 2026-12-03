
import requests
import json
import re

OLLAMA_URL = "http://localhost:11434"
CHAT_MODEL = "qwen2.5:1.5b"


def evaluate_answer(question, answer, resume_context=""):
    """Evaluate an interview answer and provide constructive feedback."""

    if not answer.strip():
        raise ValueError("Please enter an answer before evaluation.")

    prompt = f"""
You are a supportive interview preparation coach.

Evaluate the candidate's answer based on:
1. Relevance to the question
2. Clarity and communication
3. Completeness
4. Technical accuracy, where applicable

Interview question:
{question}

Candidate's answer:
{answer}

Relevant resume context:
{resume_context[:1500]}

Return your response as valid JSON with these fields:
{{
    "score": 0,
    "relevance": "feedback",
    "clarity": "feedback",
    "completeness": "feedback",
    "strengths": ["strength 1", "strength 2"],
    "improvements": ["suggestion 1", "suggestion 2"],
    "overall_feedback": "constructive feedback"
}}

Score must be between 0 and 100.
Evaluate fairly. Do not make hiring predictions.
"""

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
            "stream": False,
            "format": "json"
        },
        timeout=120
    )

    response.raise_for_status()

    content = response.json()["message"]["content"]

    try:
        result = json.loads(content)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", content, re.DOTALL)

        if not match:
            raise ValueError("The AI returned an invalid evaluation.")

        result = json.loads(match.group())

    result["score"] = max(
        0, min(100, int(result.get("score", 0)))
    )

    return result

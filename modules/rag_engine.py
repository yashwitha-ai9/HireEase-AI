
import requests
import numpy as np

OLLAMA_URL = "http://localhost:11434"
EMBED_MODEL = "all-minilm:latest"


def create_embedding(text):
    response = requests.post(
        f"{OLLAMA_URL}/api/embed",
        json={
            "model": EMBED_MODEL,
            "input": text
        },
        timeout=60
    )
    response.raise_for_status()
    return response.json()["embeddings"][0]


def split_into_chunks(text, chunk_size=700, overlap=100):
    """Split resume text into overlapping chunks."""

    words = text.split()
    chunks = []

    start = 0

    while start < len(words):
        end = start + chunk_size
        chunk = " ".join(words[start:end])

        if chunk.strip():
            chunks.append(chunk)

        start += chunk_size - overlap

    return chunks


def build_resume_index(resume_text):
    """Create embeddings for resume chunks."""

    chunks = split_into_chunks(resume_text)

    if not chunks:
        return []

    index = []

    for chunk in chunks:
        embedding = create_embedding(chunk)

        index.append({
            "text": chunk,
            "embedding": embedding
        })

    return index


def retrieve_context(question, index, top_k=3):
    """Find the most relevant resume chunks for a question."""

    if not index:
        return ""

    question_embedding = np.array(
        create_embedding(question)
    )

    scores = []

    for item in index:
        chunk_embedding = np.array(item["embedding"])

        denominator = (
            np.linalg.norm(question_embedding)
            * np.linalg.norm(chunk_embedding)
        )

        if denominator == 0:
            similarity = 0
        else:
            similarity = np.dot(
                question_embedding,
                chunk_embedding
            ) / denominator

        scores.append((similarity, item["text"]))

    scores.sort(key=lambda item: item[0], reverse=True)

    return "\n\n".join(
        text for _, text in scores[:top_k]
    )

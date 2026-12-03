
from io import BytesIO
import re

from pypdf import PdfReader


def extract_resume_text(pdf_file):
    """Extract text from an uploaded PDF resume."""
    try:
        reader = PdfReader(BytesIO(pdf_file.getvalue()))

        pages = []
        for page in reader.pages:
            text = page.extract_text() or ""
            pages.append(text)

        return "\n".join(pages).strip()

    except Exception as error:
        raise ValueError(f"Could not read the PDF: {error}")


def extract_skills(resume_text):
    """Identify common technical skills mentioned in the resume."""

    skills_list = [
        "Python", "Java", "C", "C++", "JavaScript",
        "HTML", "CSS", "SQL", "R", "Machine Learning",
        "Deep Learning", "Artificial Intelligence",
        "Data Science", "Data Analysis", "Power BI",
        "Tableau", "React", "Flask", "Django",
        "Streamlit", "Git", "GitHub", "AWS",
        "Cloud Computing", "NumPy", "Pandas",
        "TensorFlow", "PyTorch", "MongoDB",
        "MySQL", "PostgreSQL", "Prompt Engineering",
        "Generative AI", "Natural Language Processing"
    ]

    text_lower = resume_text.lower()

    found_skills = [
        skill for skill in skills_list
        if re.search(
            r"(?<!\w)" + re.escape(skill.lower()) + r"(?!\w)",
            text_lower
        )
    ]

    return found_skills


def analyze_resume(pdf_file):
    """Extract resume content and prepare a basic analysis."""

    resume_text = extract_resume_text(pdf_file)

    if not resume_text:
        raise ValueError(
            "No readable text found. Please upload a text-based PDF."
        )

    skills = extract_skills(resume_text)

    return {
        "resume_text": resume_text,
        "skills": skills,
        "word_count": len(resume_text.split()),
        "character_count": len(resume_text)
    }

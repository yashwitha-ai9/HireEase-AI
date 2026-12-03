
import html
import json
import os
import re
import uuid
from datetime import datetime
from pathlib import Path

import streamlit as st

from modules.resume_analyzer import analyze_resume
from modules.rag_engine import build_resume_index, retrieve_context
from modules.interview_agent import generate_questions, generate_followup
from modules.evaluator import evaluate_answer


# ==================================================
# PAGE CONFIGURATION
# ==================================================

st.set_page_config(
    page_title="HireEase AI",
    page_icon="🎯",
    layout="wide",
    initial_sidebar_state="expanded",
)

DATA_DIR = Path("data")
DATA_FILE = DATA_DIR / "hireease_data.json"


# ==================================================
# LOCAL DATA STORAGE
# ==================================================

def load_database():
    DATA_DIR.mkdir(exist_ok=True)

    if not DATA_FILE.exists():
        return {
            "resume_data": None,
            "resume_index": [],
            "interviews": [],
        }

    try:
        with open(DATA_FILE, "r", encoding="utf-8") as file:
            data = json.load(file)

        return {
            "resume_data": data.get("resume_data"),
            "resume_index": data.get("resume_index", []),
            "interviews": data.get("interviews", []),
        }

    except (json.JSONDecodeError, OSError):
        return {
            "resume_data": None,
            "resume_index": [],
            "interviews": [],
        }



def save_database():
    DATA_DIR.mkdir(exist_ok=True)

    data = {
        "resume_data": st.session_state.resume_data,
        "resume_index": st.session_state.resume_index,
        "interviews": st.session_state.interviews,
    }

    temporary_file = DATA_FILE.with_name("hireease_data.tmp")

    try:
        with open(temporary_file, "w", encoding="utf-8") as file:
            json.dump(data, file, indent=2, ensure_ascii=False)
            file.flush()
            os.fsync(file.fileno())

        # Atomically replace the previous database file.
        os.replace(temporary_file, DATA_FILE)

    except PermissionError:
        st.warning(
            "Could not save interview data because the data file "
            "is being accessed by another process. Please try again."
        )

    except OSError as error:
        st.error(f"Could not save application data: {error}")


# ==================================================
# SESSION DEFAULTS
# ==================================================

database = load_database()

DEFAULTS = {
    "resume_data": database["resume_data"],
    "resume_index": database["resume_index"],
    "rag_ready": bool(database["resume_index"]),

    "interviews": database["interviews"],
    "current_interview_id": None,

    "questions": [],
    "current_question": 0,
    "evaluations": [],
    "interview_started": False,

    "target_role": "",
    "experience_level": "Fresher",

    "followup_question": None,
    "latest_feedback": None,
    "latest_followup_feedback": None,

    "question_completed": False,
    "awaiting_followup": False,
    "followup_error": None,

    "main_draft": "",
    "followup_draft": "",

    # Resume context is opt-in for each interview session.
    "interview_uses_resume": False,
    "use_resume_toggle": bool(database["resume_data"]),
    "restore_attempted": False,
    "history_notice": None,
}

for key, value in DEFAULTS.items():
    if key not in st.session_state:
        st.session_state[key] = value
def navigate_to(page_name):
    st.session_state.page_navigation = page_name


# ==================================================
# INTERVIEW STORAGE FUNCTIONS
# ==================================================

def safe_score(feedback):
    try:
        return max(
            0,
            min(100, int(float(feedback.get("score", 0))))
        )
    except (TypeError, ValueError, AttributeError):
        return 0


def calculate_average(evaluations):
    scores = [
        safe_score(item.get("feedback", {}))
        for item in evaluations
    ]

    return round(sum(scores) / len(scores), 1) if scores else 0


def get_current_snapshot():
    keys = [
        "questions",
        "current_question",
        "evaluations",
        "interview_started",
        "target_role",
        "experience_level",
        "followup_question",
        "latest_feedback",
        "latest_followup_feedback",
        "question_completed",
        "awaiting_followup",
        "followup_error",
        "main_draft",
        "followup_draft",
        "interview_uses_resume",
    ]

    return {
        key: st.session_state.get(key)
        for key in keys
    }


def get_interview_status(snapshot):
    questions = snapshot.get("questions", [])
    current = snapshot.get("current_question", 0)

    if not questions:
        return "Not started"

    if current >= len(questions):
        return "Completed"

    return "In Progress"


def save_current_interview():
    interview_id = st.session_state.current_interview_id

    if not interview_id:
        return

    for interview in st.session_state.interviews:

        if interview["id"] == interview_id:

            snapshot = get_current_snapshot()

            interview["snapshot"] = snapshot
            interview["uses_resume"] = bool(
                st.session_state.get("interview_uses_resume", False)
            )
            interview["role"] = st.session_state.target_role
            interview["experience"] = st.session_state.experience_level

            interview["updated_at"] = datetime.now().astimezone().isoformat(
                timespec="seconds"
            )

            interview["status"] = get_interview_status(snapshot)

            interview["average_score"] = calculate_average(
                st.session_state.evaluations
            )

            break

    save_database()


def create_interview_record():
    interview_id = str(uuid.uuid4())

    now = datetime.now().astimezone().isoformat(
        timespec="seconds"
    )

    record = {
        "id": interview_id,
        "role": st.session_state.target_role,
        "experience": st.session_state.experience_level,
        "created_at": now,
        "updated_at": now,
        "status": "In Progress",
        "average_score": 0,
        "uses_resume": bool(st.session_state.get("interview_uses_resume", False)),
        "snapshot": get_current_snapshot(),
    }

    st.session_state.interviews.insert(0, record)
    st.session_state.current_interview_id = interview_id

    save_database()


def load_interview(interview):
    snapshot = interview.get("snapshot", {})

    for key, value in snapshot.items():
        if key in DEFAULTS:
            st.session_state[key] = value

    saved_resume_mode = bool(
        snapshot.get(
            "interview_uses_resume",
            interview.get("uses_resume", False),
        )
    )
    st.session_state.interview_uses_resume = saved_resume_mode
    st.session_state.use_resume_toggle = saved_resume_mode
    st.session_state.current_interview_id = interview["id"]

    save_database()


def reset_interview():
    st.session_state.questions = []
    st.session_state.current_question = 0
    st.session_state.evaluations = []
    st.session_state.interview_started = False

    st.session_state.followup_question = None
    st.session_state.latest_feedback = None
    st.session_state.latest_followup_feedback = None

    st.session_state.question_completed = False
    st.session_state.awaiting_followup = False
    st.session_state.followup_error = None

    st.session_state.main_draft = ""
    st.session_state.followup_draft = ""
    st.session_state.interview_uses_resume = False
    st.session_state.current_interview_id = None


def open_saved_interview(interview_id):
    interview = next(
        (item for item in st.session_state.interviews if item.get("id") == interview_id),
        None,
    )
    if interview is None:
        st.session_state.history_notice = "That saved interview could not be found."
        return

    role_text = interview.get("role", "Interview")
    load_interview(interview)
    st.session_state.history_notice = f"Loaded interview for {role_text}."
    st.session_state.page_navigation = "💬 Mock Interview"


def start_new_interview():
    save_current_interview()
    reset_interview()
    st.session_state.page_navigation = "💬 Mock Interview"


def save_main_draft(widget_key):
    st.session_state.main_draft = st.session_state.get(
        widget_key, ""
    )
    save_current_interview()


def save_followup_draft(widget_key):
    st.session_state.followup_draft = st.session_state.get(
        widget_key, ""
    )
    save_current_interview()


def format_date(value):
    try:
        return datetime.fromisoformat(value).strftime(
            "%d %b %Y, %I:%M %p"
        )
    except (TypeError, ValueError):
        return "Date unavailable"


# ==================================================
# RESTORE MOST RECENT UNFINISHED INTERVIEW
# ==================================================

if not st.session_state.restore_attempted:
    st.session_state.restore_attempted = True

    if st.session_state.current_interview_id is None:
        unfinished = [
            item for item in st.session_state.interviews
            if item.get("status") == "In Progress"
        ]

        if unfinished:
            load_interview(unfinished[0])


# ==================================================
# UI DESIGN
# ==================================================

st.markdown(
    """
    <style>

    .stApp {
        background: #f5f7fb;
        color: #1e293b;
    }

    [data-testid="stHeader"] {
        background: rgba(245, 247, 251, 0.96);
    }

    .block-container {
        max-width: 1250px;
        padding-top: 2rem;
        padding-bottom: 3rem;
    }

    .stApp h1,
    .stApp h2,
    .stApp h3,
    .stApp h4 {
        color: #172554 !important;
        font-weight: 700;
    }

    .stApp p,
    .stApp label,
    .stApp .stMarkdown,
    .stApp [data-testid="stCaptionContainer"] {
        color: #334155;
    }


    /* SIDEBAR */

    [data-testid="stSidebar"] {
        background-color: #172554 !important;
        border-right: 1px solid #334b80 !important;
    }

    [data-testid="stSidebar"] p,
    [data-testid="stSidebar"] span,
    [data-testid="stSidebar"] label,
    [data-testid="stSidebar"] small,
    [data-testid="stSidebar"] [data-testid="stMarkdownContainer"],
    [data-testid="stSidebar"] [data-testid="stCaptionContainer"] p {
        color: #f8fafc !important;
        opacity: 1 !important;
    }

    [data-testid="stSidebar"] [data-testid="stRadio"] label {
        color: #ffffff !important;
        font-weight: 600 !important;
        opacity: 1 !important;
    }

    [data-testid="stSidebar"] hr {
        border-color: #475b85 !important;
    }


    /* SIDEBAR ALERT */

    [data-testid="stSidebar"] [data-testid="stAlert"] {
        background-color: #dbeafe !important;
        border: 1px solid #93c5fd !important;
        border-radius: 10px !important;
    }

    [data-testid="stSidebar"] [data-testid="stAlert"] p,
    [data-testid="stSidebar"] [data-testid="stAlert"] span {
        color: #1e3a8a !important;
        opacity: 1 !important;
        font-weight: 600 !important;
    }


    /* METRICS */

    div[data-testid="stMetric"] {
        background: #ffffff;
        border: 1px solid #e2e8f0;
        padding: 20px;
        border-radius: 14px;
        box-shadow: 0 2px 8px rgba(15, 23, 42, 0.04);
    }

    div[data-testid="stMetricLabel"] {
        color: #64748b !important;
    }

    div[data-testid="stMetricValue"] {
        color: #1d4ed8 !important;
        font-weight: 700;
    }


    /* BUTTONS */

    .stButton > button {
        background: #2563eb;
        color: #ffffff;
        border: 1px solid #2563eb;
        border-radius: 9px;
        padding: 0.55rem 1.2rem;
        font-weight: 600;
        transition: 0.2s;
    }

    .stButton > button:hover {
        background: #1d4ed8;
        color: #ffffff;
        border-color: #1d4ed8;
    }

    .stButton > button:focus {
        color: #ffffff;
        border-color: #1d4ed8;
    }


    /* INPUTS */

    .stTextInput input,
    .stTextArea textarea {
        background: #ffffff;
        color: #1e293b;
        border: 1px solid #cbd5e1;
        border-radius: 9px;
    }

    .stTextInput input::placeholder,
    .stTextArea textarea::placeholder {
        color: #94a3b8;
    }

    .stTextInput input:focus,
    .stTextArea textarea:focus {
        border-color: #3b82f6;
        box-shadow: 0 0 0 1px #3b82f6;
    }

    .stSelectbox div[data-baseweb="select"] {
        background: #ffffff;
        border-radius: 9px;
        border-color: #cbd5e1;
    }


    /* FILE UPLOADER */

    div[data-testid="stFileUploader"] {
        background: #ffffff;
        border: 1px dashed #93c5fd;
        border-radius: 12px;
        padding: 16px;
    }

    div[data-testid="stFileUploader"] section {
        background: #eff6ff;
        border-radius: 9px;
    }


    /* PROGRESS */

    .stProgress > div > div > div > div {
        background: #2563eb;
    }


    /* EXPANDERS */

    div[data-testid="stExpander"] {
        background: #ffffff;
        border: 1px solid #e2e8f0;
        border-radius: 12px;
    }

    div[data-testid="stExpander"] summary {
        color: #1e293b;
    }


    /* HERO CARD */

    .hero-card {
        background: linear-gradient(120deg, #dbeafe, #eff6ff);
        padding: 30px;
        border-radius: 18px;
        border: 1px solid #bfdbfe;
        margin-bottom: 22px;
    }

    .hero-card h1,
    .hero-card h3 {
        color: #1e3a8a !important;
    }

    .hero-card p {
        color: #334155;
        font-size: 16px;
    }


    /* FEATURE CARDS */

    .feature-card {
        background: #ffffff;
        padding: 22px;
        border-radius: 15px;
        border: 1px solid #e2e8f0;
        min-height: 145px;
        margin-bottom: 15px;
        box-shadow: 0 2px 8px rgba(15, 23, 42, 0.04);
    }

    .feature-card h3 {
        color: #1d4ed8 !important;
        font-size: 19px;
    }

    .feature-card p {
        color: #475569;
        font-size: 14px;
    }


    /* SKILL TAGS */

    .skill-tag {
        display: inline-block;
        background: #eff6ff;
        color: #1d4ed8 !important;
        border: 1px solid #bfdbfe;
        padding: 7px 13px;
        border-radius: 20px;
        margin: 5px 5px 5px 0;
        font-size: 13px;
        font-weight: 600;
    }


    /* INFO CARDS */

    .info-card {
        background: #ffffff;
        color: #334155;
        border: 1px solid #e2e8f0;
        border-left: 4px solid #2563eb;
        padding: 18px;
        border-radius: 12px;
        margin: 12px 0;
        box-shadow: 0 2px 8px rgba(15, 23, 42, 0.04);
    }

    div[data-testid="stAlert"] {
        border-radius: 10px;
    }

    </style>
    """,
    unsafe_allow_html=True,
)


# ==================================================
# GENERAL HELPERS
# ==================================================

def parse_questions(raw_text):
    questions = []

    for line in str(raw_text).splitlines():
        line = line.strip()

        if not line:
            continue

        line = re.sub(
            r"^\s*(?:\d+[\.\)\-]|[-*•])\s*",
            "",
            line
        )

        line = line.strip(" \t-•")

        if line:
            questions.append(line)

    return list(dict.fromkeys(questions))[:5]


def get_resume_context(question, use_resume=None):
    if use_resume is None:
        use_resume = st.session_state.get("interview_uses_resume", False)

    if not use_resume or not st.session_state.get("rag_ready", False):
        return ""

    try:
        return retrieve_context(
            question,
            st.session_state.resume_index
        )
    except Exception:
        return ""


def add_evaluation(question, answer, feedback, answer_type):
    st.session_state.evaluations.append(
        {
            "question": question,
            "answer": answer,
            "feedback": feedback,
            "type": answer_type,
        }
    )


def display_feedback(feedback):

    if not isinstance(feedback, dict):
        st.info("Feedback is not available.")
        return

    st.metric(
        "Practice Answer Score",
        f"{safe_score(feedback)}/100"
    )

    col1, col2 = st.columns(2)

    with col1:
        st.markdown("**Relevance**")
        st.write(feedback.get("relevance", "Not available"))

        st.markdown("**Clarity**")
        st.write(feedback.get("clarity", "Not available"))

    with col2:
        st.markdown("**Completeness**")
        st.write(feedback.get("completeness", "Not available"))

    st.markdown("**Your Strengths**")

    strengths = feedback.get("strengths", [])

    if isinstance(strengths, list) and strengths:
        for item in strengths:
            st.write(f"✅ {item}")
    else:
        st.write("No strengths listed.")

    st.markdown("**Areas to Improve**")

    improvements = feedback.get("improvements", [])

    if isinstance(improvements, list) and improvements:
        for item in improvements:
            st.write(f"💡 {item}")
    else:
        st.write("No improvement suggestions listed.")

    st.info(
        feedback.get("overall_feedback", "Keep practicing!")
    )


# ==================================================
# SIDEBAR NAVIGATION
# ==================================================

with st.sidebar:

    st.markdown("# 🎯 HireEase AI")
    st.caption("YOUR PERSONAL AI INTERVIEW COACH")
    st.divider()

    pages = [
        "🏠 Home",
        "📄 Resume Analysis",
        "💬 Mock Interview",
        "📊 Performance Report",
        "🕘 Interview History",
    ]

    if "page_navigation" not in st.session_state:
        st.session_state.page_navigation = "🏠 Home"

    page = st.radio(
        "NAVIGATION",
        pages,
        key="page_navigation",
        label_visibility="collapsed",
    )

    st.divider()

    if st.session_state.resume_data:
        st.success("Resume analyzed")
    else:
        st.warning("Resume not uploaded")

    if st.session_state.rag_ready:
        st.caption("Resume knowledge index: Ready")
    else:
        st.caption("Resume knowledge index: Not ready")

    st.caption("Powered by Python + Ollama")


# ==================================================
# HOME DASHBOARD
# ==================================================

if page == "🏠 Home":

    st.markdown(
        """
        <div class="hero-card">
            <h1>🎯 Welcome to HireEase AI</h1>
            <p>Prepare smarter. Practice better. Build interview confidence.</p>
            <p>Your AI-powered personal interview preparation assistant.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    evaluations = st.session_state.evaluations

    scores = [
        safe_score(item["feedback"])
        for item in evaluations
    ]

    average_score = (
        sum(scores) / len(scores)
        if scores else 0
    )

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Resume Status",
        "Ready" if st.session_state.resume_data else "Pending"
    )

    col2.metric(
        "Answers Evaluated",
        len(evaluations)
    )

    col3.metric(
        "Average Practice Score",
        f"{average_score:.1f}/100"
    )

    st.divider()
    st.subheader("Explore HireEase AI")

    col1, col2 = st.columns(2)

    with col1:
        st.markdown(
            """
            <div class="feature-card">
                <h3>📄 Resume Analysis</h3>
                <p>Upload a PDF resume, extract its text and identify technical skills.</p>
            </div>

            <div class="feature-card">
                <h3>🧠 Resume-Based RAG</h3>
                <p>Retrieve relevant resume information to personalize interview preparation.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with col2:
        st.markdown(
            """
            <div class="feature-card">
                <h3>💬 AI Mock Interview</h3>
                <p>Practice role-specific questions and receive adaptive follow-up questions.</p>
            </div>

            <div class="feature-card">
                <h3>📊 Performance Report</h3>
                <p>Review answer scores, strengths and improvement recommendations.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.markdown(
        f"""
        <div class="info-card">
            <b>🕘 Saved Interviews:</b>
            {len(st.session_state.interviews)}
        </div>
        """,
        unsafe_allow_html=True,
    )

    if not st.session_state.resume_data:
        st.info(
            "Start by uploading your resume under Resume Analysis."
        )

    st.divider()

    col1, col2, col3 = st.columns([1, 2, 1])

    with col2:
        st.button(
            "Get Started →",
            use_container_width=True,
            type="primary",
            on_click=navigate_to,
            args=("📄 Resume Analysis",),
        )


# ==================================================
# RESUME ANALYSIS
# ==================================================

elif page == "📄 Resume Analysis":

    st.title("📄 Resume Analysis")

    st.write(
        "Upload your PDF resume to extract information "
        "and prepare personalized interview questions."
    )

    uploaded_file = st.file_uploader(
        "Choose your resume",
        type=["pdf"],
        help="Upload a text-based PDF resume.",
        key="resume_uploader",
    )

    if st.button(
        "✨ Analyze My Resume",
        type="primary"
    ):

        if uploaded_file is None:
            st.warning("Please upload a PDF resume first.")

        else:
            try:

                with st.spinner("Extracting resume information..."):
                    resume_data = analyze_resume(uploaded_file)

                resume_index = []
                rag_ready = False

                with st.spinner("Building resume knowledge index..."):

                    try:
                        resume_index = build_resume_index(
                            resume_data["resume_text"]
                        )

                        rag_ready = bool(resume_index)

                    except Exception as rag_error:
                        st.warning(
                            "Resume text was extracted, but the RAG index "
                            f"could not be created: {rag_error}"
                        )

                st.session_state.resume_data = resume_data
                st.session_state.resume_index = resume_index
                st.session_state.rag_ready = rag_ready

                # Keep old interview records.
                reset_interview()

                save_database()

                st.success(
                    "Resume analysis completed successfully!"
                )

                if rag_ready:
                    st.success(
                        "Resume knowledge index created successfully."
                    )
                else:
                    st.info(
                        "Resume-based retrieval is currently unavailable, "
                        "but other features can still be used."
                    )

            except Exception as error:
                st.error(f"Resume analysis failed: {error}")

    if st.session_state.resume_data:

        data = st.session_state.resume_data

        st.divider()
        st.subheader("📋 Resume Overview")

        col1, col2, col3 = st.columns(3)

        col1.metric(
            "Word Count",
            data.get("word_count", 0)
        )

        col2.metric(
            "Skills Identified",
            len(data.get("skills", []))
        )

        col3.metric(
            "RAG Chunks",
            len(st.session_state.resume_index)
        )

        st.subheader("💡 Identified Technical Skills")

        skills = data.get("skills", [])

        if skills:

            skill_html = "".join(
                f'<span class="skill-tag">{html.escape(str(skill))}</span>'
                for skill in skills
            )

            st.markdown(
                skill_html,
                unsafe_allow_html=True
            )

        else:
            st.info("No matching skills were identified.")

        st.subheader("📑 Extracted Resume Content")

        with st.expander("View extracted text"):
            st.text(data.get("resume_text", ""))

        st.caption(
            "Skill identification uses a predefined keyword list. "
            "It may not identify every skill or determine proficiency."
        )

        st.divider()

    col1, col2 = st.columns(2)

    with col1:
        st.button(
            "← Previous: Home",
            use_container_width=True,
            on_click=navigate_to,
            args=("🏠 Home",),
        )

    with col2:
        st.button(
            "Next: Mock Interview →",
            type="primary",
            use_container_width=True,
            on_click=navigate_to,
            args=("💬 Mock Interview",),
        )


# ==================================================
# MOCK INTERVIEW
# ==================================================

elif page == "💬 Mock Interview":

    st.title("💬 AI Mock Interview")

    st.write(
        "Practice personalized interview questions "
        "and receive constructive AI feedback."
    )

    if not st.session_state.resume_data:
        st.info(
            "You can start a general role-based interview without uploading a resume. "
            "Upload a resume first if you want personalized resume-based practice."
        )

    st.subheader("Interview Configuration")

    col1, col2 = st.columns(2)

    with col1:
        role = st.text_input(
            "Target Job Role",
            value=st.session_state.target_role,
            placeholder="Example: Python Developer",
            key="target_role_input",
        )

    experience_options = [
        "Beginner",
        "Fresher",
        "Intermediate",
    ]

    current_level = st.session_state.experience_level

    if current_level not in experience_options:
        current_level = "Fresher"

    with col2:
        experience = st.selectbox(
            "Experience Level",
            experience_options,
            index=experience_options.index(current_level),
            key="experience_level_input",
        )

    use_resume_for_interview = st.checkbox(
        "Use my uploaded resume for personalized questions and feedback",
        disabled=not bool(st.session_state.resume_data),
        key="use_resume_toggle",
        help=(
            "When unchecked, this is a general role-based interview. "
            "Previously uploaded resume content will not be used."
        ),
    )

    if st.session_state.resume_data and not use_resume_for_interview:
        st.caption("General interview mode: your saved resume will not be used.")

    if st.button(
        "🚀 Generate Interview Questions",
        type="primary"
    ):

        if not role.strip():

            st.warning("Please enter your target job role.")

        else:

            try:

                with st.spinner(
                    "Preparing your personalized interview..."
                ):

                    resume_mode = bool(
                        use_resume_for_interview and st.session_state.resume_data
                    )
                    context = (
                        get_resume_context(
                            f"Skills, projects and experience relevant to {role}",
                            use_resume=resume_mode,
                        )
                        if resume_mode else ""
                    )
                    resume_skills = (
                        st.session_state.resume_data.get("skills", [])
                        if resume_mode else []
                    )

                    raw_result = generate_questions(
                        role.strip(),
                        experience,
                        resume_skills,
                        context,
                    )

                    questions = parse_questions(raw_result)

                    if not questions:
                        raise ValueError(
                            "The AI did not generate any questions. "
                            "Please try again."
                        )

                reset_interview()
                st.session_state.interview_uses_resume = bool(
                    use_resume_for_interview and st.session_state.resume_data
                )

                st.session_state.questions = questions
                st.session_state.target_role = role.strip()
                st.session_state.experience_level = experience
                st.session_state.interview_started = True

                create_interview_record()

                st.success("Your interview is ready!")
                st.rerun()

            except Exception as error:
                st.error(
                    f"Question generation failed: {error}"
                )

    # ------------------------------------------
    # INTERVIEW QUESTIONS
    # ------------------------------------------

    if st.session_state.questions:

        st.divider()

        current = st.session_state.current_question
        total = len(st.session_state.questions)

        if current < total:

            st.progress(
                (current + 1) / total
            )

            st.caption(
                f"QUESTION {current + 1} OF {total}"
            )

            question = st.session_state.questions[current]

            safe_question = html.escape(str(question))

            st.markdown(
                f"""
                <div class="hero-card">
                    <h3>🎯 Interview Question</h3>
                    <p>{safe_question}</p>
                </div>
                """,
                unsafe_allow_html=True,
            )

            interview_id = (
                st.session_state.current_interview_id
                or "temporary"
            )

            st.caption(
                "Interview mode: "
                + ("Resume-based" if st.session_state.interview_uses_resume else "General")
            )

            # ----------------------------------
            # MAIN ANSWER
            # ----------------------------------

            if (
                not st.session_state.awaiting_followup
                and not st.session_state.question_completed
            ):

                main_key = f"main_{interview_id}_{current}"

                answer = st.text_area(
                    "Your Answer",
                    value=st.session_state.main_draft,
                    key=main_key,
                    height=160,
                    placeholder="Type your interview answer here...",
                    on_change=save_main_draft,
                    args=(main_key,),
                )

                if st.button(
                    "Evaluate My Answer",
                    type="primary",
                    key=f"evaluate_{interview_id}_{current}",
                ):

                    if not answer.strip():

                        st.warning("Please enter your answer.")

                    else:

                        try:

                            with st.spinner(
                                "Evaluating your answer..."
                            ):

                                context = get_resume_context(question)

                                feedback = evaluate_answer(
                                    question,
                                    answer,
                                    context,
                                )

                                feedback["score"] = safe_score(feedback)

                            add_evaluation(
                                question,
                                answer,
                                feedback,
                                "Main Question",
                            )

                            st.session_state.latest_feedback = feedback
                            st.session_state.main_draft = answer

                            # Generate follow-up.
                            try:

                                with st.spinner(
                                    "Preparing a follow-up question..."
                                ):

                                    followup = generate_followup(
                                        question,
                                        answer,
                                        context,
                                    )

                                followup = str(followup).strip()

                                if followup:

                                    st.session_state.followup_question = followup
                                    st.session_state.awaiting_followup = True

                                else:

                                    st.session_state.question_completed = True
                                    st.session_state.followup_error = (
                                        "The model did not return a follow-up question."
                                    )

                            except Exception as followup_error:

                                st.session_state.followup_question = None
                                st.session_state.awaiting_followup = False
                                st.session_state.question_completed = True
                                st.session_state.followup_error = str(
                                    followup_error
                                )

                            save_current_interview()
                            st.rerun()

                        except Exception as error:

                            st.error(
                                f"Answer evaluation failed: {error}"
                            )

            # ----------------------------------
            # FOLLOW-UP QUESTION
            # ----------------------------------

            if st.session_state.awaiting_followup:

                st.divider()

                st.subheader("🧠 Your Answer Feedback")

                display_feedback(
                    st.session_state.latest_feedback
                )

                st.divider()

                st.subheader("🔄 Adaptive Follow-up Question")

                st.write(
                    st.session_state.followup_question
                )

                followup_key = (
                    f"followup_{interview_id}_{current}"
                )

                followup_answer = st.text_area(
                    "Your Follow-up Answer",
                    value=st.session_state.followup_draft,
                    key=followup_key,
                    height=150,
                    placeholder="Answer the follow-up question...",
                    on_change=save_followup_draft,
                    args=(followup_key,),
                )

                if st.button(
                    "Submit Follow-up Answer",
                    type="primary",
                    key=f"submit_followup_{interview_id}_{current}",
                ):

                    if not followup_answer.strip():

                        st.warning("Please enter your answer.")

                    else:

                        try:

                            with st.spinner(
                                "Evaluating your follow-up answer..."
                            ):

                                followup_context = get_resume_context(
                                    st.session_state.followup_question
                                )

                                feedback = evaluate_answer(
                                    st.session_state.followup_question,
                                    followup_answer,
                                    followup_context,
                                )

                                feedback["score"] = safe_score(feedback)

                            add_evaluation(
                                st.session_state.followup_question,
                                followup_answer,
                                feedback,
                                "Follow-up Question",
                            )

                            st.session_state.latest_followup_feedback = feedback
                            st.session_state.followup_draft = followup_answer

                            st.session_state.awaiting_followup = False
                            st.session_state.question_completed = True

                            save_current_interview()
                            st.rerun()

                        except Exception as error:

                            st.error(
                                f"Follow-up evaluation failed: {error}"
                            )

            # ----------------------------------
            # COMPLETED QUESTION
            # ----------------------------------

            if st.session_state.question_completed:

                st.divider()

                st.subheader("✅ Question Completed")

                if st.session_state.followup_error:

                    st.info(
                        "A follow-up question could not be generated. "
                        "You can continue with the next question."
                    )

                st.markdown("**Main Answer Feedback**")

                display_feedback(
                    st.session_state.latest_feedback
                )

                if st.session_state.latest_followup_feedback:

                    st.divider()

                    st.markdown("**Follow-up Answer Feedback**")

                    display_feedback(
                        st.session_state.latest_followup_feedback
                    )

                if st.button(
                    "➡️ Next Question",
                    type="primary",
                    key=f"next_{interview_id}_{current}",
                ):

                    st.session_state.current_question += 1

                    st.session_state.followup_question = None
                    st.session_state.latest_feedback = None
                    st.session_state.latest_followup_feedback = None

                    st.session_state.awaiting_followup = False
                    st.session_state.question_completed = False
                    st.session_state.followup_error = None

                    st.session_state.main_draft = ""
                    st.session_state.followup_draft = ""

                    save_current_interview()
                    st.rerun()

        # --------------------------------------
        # INTERVIEW COMPLETED
        # --------------------------------------

        else:

            st.balloons()

            st.success(
                "🎉 Congratulations! You completed your mock interview."
            )

            all_scores = [
                safe_score(item["feedback"])
                for item in st.session_state.evaluations
            ]

            average = (
                sum(all_scores) / len(all_scores)
                if all_scores else 0
            )

            col1, col2 = st.columns(2)

            col1.metric(
                "Answers Evaluated",
                len(st.session_state.evaluations)
            )

            col2.metric(
                "Average Practice Score",
                f"{average:.1f}/100"
            )

            st.info(
                "Your interview has been saved in Interview History. "
                "Open Performance Report to review your results."
            )

            save_current_interview()

    st.divider()

    col1, col2 = st.columns(2)

    with col1:
        st.button(
            "← Previous: Resume Analysis",
            use_container_width=True,
            on_click=navigate_to,
            args=("📄 Resume Analysis",),
        )

    with col2:
        interview_completed = (
            bool(st.session_state.questions)
            and st.session_state.current_question
            >= len(st.session_state.questions)
        )

        st.button(
            "Next: Performance Report →",
            disabled=not interview_completed,
            type="primary",
            use_container_width=True,
            on_click=navigate_to,
            args=("📊 Performance Report",),
        )    

# ==================================================
# PERFORMANCE REPORT
# ==================================================

elif page == "📊 Performance Report":

    st.title("📊 Interview Performance Report")

    evaluations = st.session_state.evaluations

    if not evaluations:

        st.info(
            "Your report will appear after you complete "
            "at least one interview answer."
        )

    else:

        scores = [
            safe_score(item["feedback"])
            for item in evaluations
        ]

        average_score = sum(scores) / len(scores)
        highest_score = max(scores)

        st.subheader("📈 Overall Performance")

        col1, col2, col3 = st.columns(3)

        col1.metric(
            "Average Score",
            f"{average_score:.1f}/100"
        )

        col2.metric(
            "Highest Score",
            f"{highest_score}/100"
        )

        col3.metric(
            "Answers Evaluated",
            len(evaluations)
        )

        st.divider()

        st.subheader("Answer Score Chart")

        for i, score in enumerate(scores, start=1):

            col1, col2 = st.columns([1, 5])

            with col1:
                st.write(f"**Answer {i}**")

            with col2:
                st.progress(
                    max(0, min(int(score), 100)),
                    text=f"{score}/100"
                )

        st.caption(
            "Each bar represents one evaluated main or follow-up answer."
        )

        all_strengths = []
        all_improvements = []

        for item in evaluations:

            feedback = item.get("feedback", {})

            strengths = feedback.get("strengths", [])
            improvements = feedback.get("improvements", [])

            if isinstance(strengths, list):
                all_strengths.extend(strengths)

            if isinstance(improvements, list):
                all_improvements.extend(improvements)

        col1, col2 = st.columns(2)

        with col1:

            st.subheader("💪 Your Strengths")

            unique_strengths = list(
                dict.fromkeys(all_strengths)
            )

            if unique_strengths:

                for strength in unique_strengths:
                    st.write(f"✅ {strength}")

            else:
                st.write("No strengths recorded yet.")

        with col2:

            st.subheader("🎯 Areas to Improve")

            unique_improvements = list(
                dict.fromkeys(all_improvements)
            )

            if unique_improvements:

                for improvement in unique_improvements:
                    st.write(f"💡 {improvement}")

            else:
                st.write("No improvement suggestions recorded.")

        st.divider()

        st.subheader("📝 Detailed Answer History")

        for index, item in enumerate(evaluations):

            feedback = item.get("feedback", {})
            score = safe_score(feedback)

            with st.expander(
                f"{item.get('type', 'Answer')} {index + 1} — {score}/100"
            ):

                st.markdown("**Question**")
                st.write(item.get("question", ""))

                st.markdown("**Your Answer**")
                st.write(item.get("answer", ""))

                st.markdown("**AI Feedback**")
                display_feedback(feedback)

        st.caption(
            "All scores and feedback are AI-generated practice guidance. "
            "They are not predictions of actual interview or hiring outcomes."
        )

        st.divider()

        st.button(
            "Start a New Interview",
            on_click=start_new_interview,
        )

    st.divider()

    col1, col2 = st.columns(2)

    with col1:
        st.button(
            "← Previous: Mock Interview",
            use_container_width=True,
            on_click=navigate_to,
            args=("💬 Mock Interview",),
        )

    with col2:
        st.button(
            "Next: Interview History →",
            type="primary",
            use_container_width=True,
            on_click=navigate_to,
            args=("🕘 Interview History",),
        )


# ==================================================
# INTERVIEW HISTORY
# ==================================================

elif page == "🕘 Interview History":

    st.title("🕘 Interview History")

    st.write(
        "View, reopen and continue your previously saved interview sessions."
    )

    # Save latest progress before displaying history.
    save_current_interview()

    interviews = st.session_state.interviews

    if not interviews:

        st.info(
            "No saved interviews yet. Generate your first mock interview "
            "to see it listed here."
        )

    else:

        st.caption(
            f"{len(interviews)} saved interview session(s)"
        )

        for interview in interviews:

            snapshot = interview.get("snapshot", {})
            questions = snapshot.get("questions", [])
            current = snapshot.get("current_question", 0)

            status = interview.get("status", "In Progress")
            role_text = interview.get("role", "Interview")
            score = interview.get("average_score", 0)

            with st.container(border=True):

                col1, col2 = st.columns([4, 1])

                with col1:

                    st.subheader(f"💼 {role_text}")

                    st.caption(
                        f"Created: {format_date(interview.get('created_at'))}"
                    )

                    if status == "Completed":
                        progress_text = f"{len(questions)}/{len(questions)}"
                    else:
                        progress_text = f"{current}/{len(questions)}"

                    interview_mode = (
                        "Resume-based" if interview.get("uses_resume", False)
                        else "General"
                    )
                    st.write(
                        f"**Status:** {status}  ·  "
                        f"**Progress:** {progress_text} questions  ·  "
                        f"**Average score:** {score}/100"
                    )
                    st.caption(f"Mode: {interview_mode}")

                with col2:

                    st.write("")
                    st.write("")

                    st.button(
                        "Open / Continue",
                        key=f"open_{interview['id']}",
                        type="primary",
                        on_click=open_saved_interview,
                        args=(interview["id"],),
                    )

                    if st.button(
                        "Delete",
                        key=f"delete_{interview['id']}",
                    ):

                        st.session_state.interviews = [
                            item for item in st.session_state.interviews
                            if item["id"] != interview["id"]
                        ]

                        if (
                            st.session_state.current_interview_id
                            == interview["id"]
                        ):
                            reset_interview()

                        save_database()
                        st.rerun()

                if questions:

                    with st.expander("View saved questions and answers"):

                        evaluations = snapshot.get("evaluations", [])

                        for q_index, question_text in enumerate(
                            questions,
                            start=1
                        ):

                            st.markdown(
                                f"**Question {q_index}**"
                            )

                            st.write(question_text)

                            related = [
                                item for item in evaluations
                                if item.get("question") == question_text
                            ]

                            for answer_item in related:

                                st.markdown("**Saved Answer**")

                                st.write(
                                    answer_item.get("answer", "")
                                )

                                st.caption(
                                    f"{answer_item.get('type', 'Answer')} "
                                    f"score: "
                                    f"{safe_score(answer_item.get('feedback', {}))}/100"
                                )

    if st.session_state.get("history_notice"):

        st.success(st.session_state.history_notice)
        st.session_state.history_notice = None
        st.divider()

    col1, col2 = st.columns(2)

    with col1:
        st.button(
            "← Previous: Performance Report",
            use_container_width=True,
            on_click=navigate_to,
            args=("📊 Performance Report",),
        )

    with col2:
        st.button(
            "Back to Mock Interview →",
            type="primary",
            use_container_width=True,
            on_click=navigate_to,
            args=("💬 Mock Interview",),
        )

# ==================================================
# FINAL SAVE
# ==================================================

save_current_interview()
save_database()

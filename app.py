import json
import time
from uuid import uuid4

import streamlit as st

from src.database import (
    query_historic_facts,
    setup_and_populate_db,
)
from src.generator import generate_quiz
from src.search import get_live_news_context


QUIZ_DURATION_SECONDS = 60


st.set_page_config(
    page_title="AI Sports Quiz Generator",
    page_icon="🏆",
    layout="wide",
)


st.markdown(
    """
<style>
.stApp {
    background:
        radial-gradient(
            circle at top left,
            rgba(37, 99, 235, 0.13),
            transparent 30%
        ),
        radial-gradient(
            circle at top right,
            rgba(124, 58, 237, 0.13),
            transparent 28%
        ),
        linear-gradient(
            180deg,
            #f8fbff 0%,
            #eef4ff 100%
        );
}

.main .block-container {
    max-width: 1050px;
    padding-top: 2rem;
    padding-bottom: 5rem;
}

.hero-card {
    background: rgba(255, 255, 255, 0.94);
    border: 1px solid rgba(148, 163, 184, 0.25);
    border-radius: 26px;
    padding: 34px;
    margin-bottom: 24px;
    box-shadow: 0 18px 45px rgba(15, 23, 42, 0.09);
}

.hero-title {
    color: #0f172a;
    font-size: 42px;
    font-weight: 850;
    line-height: 1.15;
    margin-bottom: 10px;
}

.hero-subtitle {
    color: #475569;
    font-size: 18px;
    line-height: 1.7;
}

.quiz-heading-card {
    background: rgba(255, 255, 255, 0.95);
    border: 1px solid rgba(148, 163, 184, 0.22);
    border-radius: 20px;
    padding: 22px 26px;
    margin-top: 24px;
    margin-bottom: 20px;
    box-shadow: 0 10px 28px rgba(15, 23, 42, 0.06);
}

.quiz-title {
    color: #0f172a;
    font-size: 28px;
    font-weight: 800;
}

.difficulty-badge {
    display: inline-block;
    border-radius: 999px;
    padding: 6px 13px;
    margin-left: 8px;
    font-size: 14px;
    font-weight: 750;
}

.badge-easy {
    color: #166534;
    background: #dcfce7;
    border: 1px solid #86efac;
}

.badge-medium {
    color: #9a3412;
    background: #ffedd5;
    border: 1px solid #fdba74;
}

.badge-hard {
    color: #991b1b;
    background: #fee2e2;
    border: 1px solid #fca5a5;
}

.question-label {
    color: #2563eb;
    font-size: 20px;
    font-weight: 800;
    margin-bottom: 4px;
}

.score-card {
    background: linear-gradient(
        135deg,
        #eff6ff,
        #f5f3ff
    );
    border: 1px solid #c7d2fe;
    border-radius: 22px;
    padding: 28px;
    text-align: center;
    margin: 26px 0;
    box-shadow: 0 12px 30px rgba(79, 70, 229, 0.12);
}

.score-heading {
    color: #0f172a;
    font-size: 24px;
    font-weight: 800;
    margin-bottom: 8px;
}

.score-number {
    color: #4f46e5;
    font-size: 46px;
    font-weight: 900;
    line-height: 1.1;
}

.score-message {
    color: #475569;
    font-size: 17px;
    margin-top: 10px;
}

.timer-normal {
    color: #1d4ed8;
    font-size: 18px;
    font-weight: 800;
}

.timer-warning {
    color: #dc2626;
    font-size: 18px;
    font-weight: 850;
}

div.stButton > button,
div[data-testid="stFormSubmitButton"] > button {
    width: 100%;
    min-height: 48px;
    border: none;
    border-radius: 12px;
    background: linear-gradient(
        90deg,
        #2563eb,
        #7c3aed
    );
    color: white;
    font-weight: 750;
}

div.stButton > button:hover,
div[data-testid="stFormSubmitButton"] > button:hover {
    color: white;
    transform: translateY(-1px);
    box-shadow: 0 10px 24px rgba(79, 70, 229, 0.25);
}

div[data-baseweb="select"] > div {
    min-height: 48px;
    border-radius: 12px;
    background: white;
}

div[role="radiogroup"] {
    background: #f8fafc;
    border: 1px solid #e2e8f0;
    border-radius: 14px;
    padding: 12px 16px;
    margin-bottom: 20px;
}

[data-testid="stSidebar"] {
    background: linear-gradient(
        180deg,
        #f8fafc,
        #eef2ff
    );
}
</style>
""",
    unsafe_allow_html=True,
)


@st.cache_resource
def initialize_knowledge_base():
    return setup_and_populate_db()


initialize_knowledge_base()


DEFAULT_STATE = {
    "quiz_data": None,
    "quiz_sport": None,
    "quiz_difficulty": None,
    "historic_context": [],
    "live_context": "",
    "quiz_id": None,
    "quiz_started_at": None,
    "quiz_submitted": False,
    "score": None,
}


for state_name, default_value in DEFAULT_STATE.items():
    if state_name not in st.session_state:
        st.session_state[state_name] = default_value


def clear_answer_state():
    for key in list(st.session_state.keys()):
        if key.startswith("answer_"):
            del st.session_state[key]


def reset_quiz():
    clear_answer_state()

    for state_name, default_value in DEFAULT_STATE.items():
        st.session_state[state_name] = default_value


def get_difficulty_badge(difficulty):
    badges = {
        "Easy": ("🟢", "badge-easy"),
        "Medium": ("🟠", "badge-medium"),
        "Hard": ("🔴", "badge-hard"),
    }

    return badges[difficulty]


def answer_key(index):
    return f"answer_{st.session_state.quiz_id}_{index}"


st.markdown(
    """
<div class="hero-card">
<div class="hero-title">🏆 AI-Powered Sports Quiz Generator</div>
<div class="hero-subtitle">
Generate fresh and fact-grounded sports quizzes using Gemini,
ChromaDB retrieval and live web search.
</div>
</div>
""",
    unsafe_allow_html=True,
)


with st.sidebar:
    st.title("🏆 AI Sports Quiz")
    st.caption("Configure your quiz")

    sport = st.selectbox(
        "Select sport",
        [
            "Cricket",
            "Football",
            "Tennis",
            "Badminton",
            "Basketball",
        ],
    )

    difficulty = st.radio(
        "Difficulty",
        ["Easy", "Medium", "Hard"],
    )

    generate_clicked = st.button(
        "✨ Generate Fresh Quiz",
        use_container_width=True,
    )

    st.markdown("---")

    st.markdown(
        """
**Powered by**

🧠 Gemini  
🔎 DuckDuckGo Search  
🗂️ ChromaDB RAG
"""
    )


if generate_clicked:
    clear_answer_state()

    with st.spinner(
        "Retrieving facts and generating your quiz..."
    ):
        try:
            historic_context = query_historic_facts(
                sport=sport,
                query_text=(
                    f"{sport} history rules championships "
                    f"records achievements"
                ),
                n_results=4,
            )

            live_context = get_live_news_context(sport)

            quiz_data = generate_quiz(
                sport=sport,
                difficulty=difficulty,
                historic_context=historic_context,
                live_context=live_context,
            )

            st.session_state.quiz_data = quiz_data
            st.session_state.quiz_sport = sport
            st.session_state.quiz_difficulty = difficulty
            st.session_state.historic_context = historic_context
            st.session_state.live_context = live_context
            st.session_state.quiz_id = uuid4().hex
            st.session_state.quiz_started_at = time.time()
            st.session_state.quiz_submitted = False
            st.session_state.score = None

            st.success("Quiz generated successfully!")

        except Exception as error:
            st.error(f"Failed to generate quiz: {error}")


if not st.session_state.quiz_data:
    st.info(
        "Select a sport and difficulty from the sidebar, "
        "then click **Generate Fresh Quiz**."
    )


if st.session_state.quiz_data:
    badge_icon, badge_class = get_difficulty_badge(
        st.session_state.quiz_difficulty
    )

    st.markdown(
        f"""
<div class="quiz-heading-card">
<span class="quiz-title">{st.session_state.quiz_sport} Quiz</span>
<span class="difficulty-badge {badge_class}">
{badge_icon} {st.session_state.quiz_difficulty}
</span>
</div>
""",
        unsafe_allow_html=True,
    )

    total_questions = len(
        st.session_state.quiz_data
    )

    answered_count = sum(
        st.session_state.get(
            answer_key(index)
        )
        is not None
        for index in range(total_questions)
    )

    st.write(
        f"**Progress: {answered_count} of "
        f"{total_questions} questions answered**"
    )

    st.progress(
        answered_count / total_questions
    )


    @st.fragment(run_every="1s")
    def show_timer():
        if (
            st.session_state.quiz_started_at is None
            or st.session_state.quiz_submitted
        ):
            return

        elapsed_seconds = int(
            time.time()
            - st.session_state.quiz_started_at
        )

        remaining_seconds = max(
            0,
            QUIZ_DURATION_SECONDS
            - elapsed_seconds,
        )

        timer_class = (
            "timer-warning"
            if remaining_seconds <= 15
            else "timer-normal"
        )

        st.markdown(
            f"""
<div class="{timer_class}">
⏱ Time remaining: {remaining_seconds} seconds
</div>
""",
            unsafe_allow_html=True,
        )


    show_timer()

    st.markdown("---")

    for index, item in enumerate(
        st.session_state.quiz_data
    ):
        with st.container(border=True):
            st.markdown(
                f"""
<div class="question-label">Question {index + 1}</div>
""",
                unsafe_allow_html=True,
            )

            st.write(item["question"])

            st.radio(
                "Choose your answer",
                item["options"],
                key=answer_key(index),
                index=None,
                disabled=(
                    st.session_state.quiz_submitted
                ),
            )


    if not st.session_state.quiz_submitted:
        submit_clicked = st.button(
            "✅ Submit Quiz",
            use_container_width=True,
        )

        if submit_clicked:
            user_answers = [
                st.session_state.get(
                    answer_key(index)
                )
                for index in range(
                    total_questions
                )
            ]

            if any(
                answer is None
                for answer in user_answers
            ):
                st.warning(
                    "Please answer all questions "
                    "before submitting."
                )

            else:
                score = sum(
                    user_answers[index]
                    == st.session_state.quiz_data[
                        index
                    ]["answer"]
                    for index in range(
                        total_questions
                    )
                )

                st.session_state.score = score
                st.session_state.quiz_submitted = True

                st.rerun()


    if st.session_state.quiz_submitted:
        score = st.session_state.score

        percentage = round(
            score
            / total_questions
            * 100
        )

        if percentage == 100:
            message = "Outstanding—perfect score! 🌟"

        elif percentage >= 80:
            message = "Great job! You know your sport. 🎉"

        elif percentage >= 60:
            message = "Good effort—keep practising! 👍"

        else:
            message = "Keep learning and try again! 💪"

        if percentage >= 80:
            st.balloons()

        st.markdown(
            f"""
<div class="score-card">
<div class="score-heading">🏆 Quiz Completed!</div>
<div class="score-number">{score} / {total_questions}</div>
<div class="score-message">
Accuracy: {percentage}%<br>
{message}
</div>
</div>
""",
            unsafe_allow_html=True,
        )

        st.progress(
            score / total_questions
        )

        st.subheader(
            "📊 Answer Review"
        )

        for index, item in enumerate(
            st.session_state.quiz_data
        ):
            selected_answer = (
                st.session_state.get(
                    answer_key(index)
                )
            )

            correct_answer = item["answer"]

            with st.container(border=True):
                st.markdown(
                    f"### Question {index + 1}"
                )

                st.write(
                    item["question"]
                )

                if (
                    selected_answer
                    == correct_answer
                ):
                    st.success(
                        f"🟢 Correct: "
                        f"{correct_answer}"
                    )

                else:
                    st.error(
                        f"🔴 Your answer: "
                        f"{selected_answer}"
                    )

                    st.success(
                        f"🟢 Correct answer: "
                        f"{correct_answer}"
                    )

                st.info(
                    "💡 Explanation: "
                    f"{item['explanation']}"
                )

        left_column, right_column = (
            st.columns(2)
        )

        with left_column:
            if st.button(
                "🔄 Generate Another Quiz",
                use_container_width=True,
            ):
                reset_quiz()
                st.rerun()

        with right_column:
            download_data = json.dumps(
                {
                    "sport": (
                        st.session_state.quiz_sport
                    ),
                    "difficulty": (
                        st.session_state.quiz_difficulty
                    ),
                    "questions": (
                        st.session_state.quiz_data
                    ),
                },
                indent=2,
            )

            st.download_button(
                "⬇️ Download Quiz",
                data=download_data,
                file_name=(
                    f"{st.session_state.quiz_sport.lower()}"
                    "_quiz.json"
                ),
                mime="application/json",
                use_container_width=True,
            )


    with st.expander(
        "🔍 Inspect Ground-Truth RAG Context"
    ):
        st.markdown(
            "### ChromaDB historical context"
        )

        if st.session_state.historic_context:
            for index, fact in enumerate(
                st.session_state.historic_context,
                start=1,
            ):
                st.write(
                    f"**Historical Source "
                    f"{index}:** {fact}"
                )

        else:
            st.write(
                "No historical context "
                "was retrieved."
            )

        st.markdown(
            "### Live web-search context"
        )

        st.code(
            st.session_state.live_context,
            language="text",
        )
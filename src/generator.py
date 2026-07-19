from typing import List

from google import genai

from google.genai import types

from pydantic import BaseModel, Field, field_validator

from src.config import GEMINI_API_KEY


if not GEMINI_API_KEY:
    raise ValueError(
        "GEMINI_API_KEY is missing. Add it to your .env file."
    )


client = genai.Client(api_key=GEMINI_API_KEY)


class QuizQuestion(BaseModel):
    question: str = Field(
        description="The multiple-choice sports question."
    )

    options: List[str] = Field(
        description="Exactly four answer options prefixed A), B), C), and D)."
    )

    answer: str = Field(
        description="The complete correct option exactly as it appears in options."
    )

    explanation: str = Field(
        description="A short factual explanation of the correct answer."
    )

    @field_validator("options")
    @classmethod
    def validate_options(cls, options):
        if len(options) != 4:
            raise ValueError(
                "Each question must contain exactly four options."
            )

        return options

    @field_validator("answer")
    @classmethod
    def validate_answer(cls, answer, info):
        options = info.data.get("options", [])

        if options and answer not in options:
            raise ValueError(
                "The correct answer must exactly match one option."
            )

        return answer

    @field_validator("explanation")
    @classmethod
    def validate_explanation(cls, explanation):
        if not explanation.strip():
            raise ValueError(
                "Every question must include an explanation."
            )

        return explanation.strip()


class QuizResponse(BaseModel):
    questions: List[QuizQuestion]

    @field_validator("questions")
    @classmethod
    def validate_questions(cls, questions):
        if len(questions) != 5:
            raise ValueError(
                "The quiz must contain exactly five questions."
            )

        return questions


def generate_quiz(
    sport,
    difficulty,
    historic_context,
    live_context,
):
    """
    Generate five structured quiz questions using Gemini.

    The questions are grounded using historical ChromaDB facts
    and recent web-search context.
    """

    if historic_context:
        historical_text = "\n".join(
            f"Historical Source {index}: {fact}"
            for index, fact in enumerate(
                historic_context,
                start=1,
            )
        )
    else:
        historical_text = (
            "No historical facts were retrieved from ChromaDB."
        )

    web_text = (
        live_context
        if live_context
        else "No live web-search context was retrieved."
    )

    prompt = f"""
You are an expert sports quiz-generation agent.

Generate exactly five multiple-choice quiz questions.

SPORT:
{sport}

DIFFICULTY:
{difficulty}

HISTORICAL CHROMADB CONTEXT:
{historical_text}

LIVE WEB-SEARCH CONTEXT:
{web_text}

Rules:

1. Use only information supported by the supplied context.
2. Generate exactly five unique questions.
3. Match the selected difficulty:
   - Easy: popular facts, basic rules and famous achievements.
   - Medium: tournament history, records and notable statistics.
   - Hard: detailed records, advanced rules and less-obvious facts.
4. Every question must have exactly four options.
5. Prefix options with A), B), C), and D).
6. The answer must exactly match one complete option.
7. Include a clear one-to-three-sentence explanation.
8. Do not ask questions about websites, publishers or search providers.
9. Do not say "according to the context" or "according to Source 1."
10. Avoid unsupported or uncertain recent claims.
11. Make incorrect options plausible but clearly incorrect.
12. Keep every question directly related to {sport}.
"""

    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=QuizResponse,
            temperature=0.6,
        ),
    )

    if response.parsed is None:
        raise ValueError(
            "Gemini did not return a valid structured quiz."
        )

    parsed_quiz = response.parsed

    return [
        question.model_dump()
        for question in parsed_quiz.questions
    ]
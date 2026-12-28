import os
import json
import time
import streamlit as st

from google import genai
from google.genai import types
from google.genai.errors import APIError
from pydantic import BaseModel, Field


class BulletDiff(BaseModel):
    original: str
    improved: str
    reason: str


class SkillPrepItem(BaseModel):
    skill: str
    priority: str
    why_it_matters: str
    prep_action: str


class ResumeReview(BaseModel):
    match_score: int = Field(ge=0, le=100)
    strengths: list[str]
    missing_keywords: list[str]
    bullet_diffs: list[BulletDiff]
    prep_roadmap: list[SkillPrepItem]
    focus_topics_for_interview: list[str]


class InterviewTurnResponse(BaseModel):
    user_transcript: str
    score: int = Field(ge=0, le=10)
    strengths: list[str]
    mistakes: list[str]
    missing_concepts: list[str]
    sample_answer: str
    star_tips: list[str]
    feedback_summary: str
    next_question: str


class FinalInterviewReport(BaseModel):
    overall_score: int = Field(ge=0, le=100)
    communication_assessment: str
    confidence_assessment: str
    overall_strengths: list[str]
    recurring_mistakes: list[str]
    missing_technical_concepts: list[str]
    corrected_answers: list[str]
    star_method_tips: list[str]
    improvement_roadmap: list[str]
    common_mistakes_to_avoid: list[str]
    technical_interview_tips: list[str]
    hr_interview_tips: list[str]
    confidence_tips: list[str]
    final_advice: str


MODELS = [
    # Gemini 2.0 Flash is retired; use the current stable Flash model.
    "gemini-3.5-flash-lite",
]


def get_client():
    api_key = None
    try:
        api_key = st.secrets.get("GEMINI_API_KEY")
    except Exception:
        pass
    api_key = api_key or os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise ValueError(
            "GEMINI_API_KEY is missing. Add it to Streamlit secrets "
            "or set it as an environment variable."
        )
    return genai.Client(api_key=api_key)


def generate_with_fallback(client, contents, config):
    last_error = None
    for model_name in MODELS:
        for attempt in range(2):
            try:
                return client.models.generate_content(
                    model=model_name, contents=contents, config=config
                )
            except APIError as error:
                last_error = error
                code = getattr(error, "code", None)
                if code == 404:
                    break
                if code in (429, 503):
                    if attempt == 0:
                        time.sleep(2)
                        continue
                    break
                raise
    if last_error:
        raise RuntimeError(
            f"All configured Gemini models failed. Last error: {last_error}"
        ) from last_error
    raise RuntimeError("No Gemini model could generate a response.")


def parse_response(response):
    response_text = getattr(response, "text", None)
    if not response_text:
        raise ValueError("Gemini returned an empty response. Please try again.")
    try:
        return json.loads(response_text)
    except json.JSONDecodeError as error:
        raise ValueError("Gemini returned invalid JSON. Please try again.") from error


def analyze_resume(resume_text: str, job_description: str) -> dict:
    if not resume_text.strip():
        raise ValueError("The uploaded resume contains no readable text.")
    if not job_description.strip():
        raise ValueError("Please provide a job description.")

    client = get_client()
    prompt = f"""
You are an expert technical recruiter and campus placement coach.
Analyze the candidate's resume against the job description.

Return:
- match_score: realistic integer from 0 to 100
- strengths: 3-5 genuine strengths
- missing_keywords: important skills/tools missing from the resume
- bullet_diffs: rewrite 3-4 actual weak bullets with original, improved, reason
- prep_roadmap: 4-5 prioritized skills with priority, why_it_matters, prep_action
- focus_topics_for_interview: 3-4 interview areas

Never invent achievements or numerical results. Use placeholders if needed.
Be honest, specific and constructive.

RESUME:
{resume_text}

JOB DESCRIPTION:
{job_description}
"""
    config = types.GenerateContentConfig(
        response_mime_type="application/json",
        response_schema=ResumeReview,
    )
    result = parse_response(generate_with_fallback(client, prompt, config))
    return ResumeReview.model_validate(result).model_dump()


def start_voice_interview(
    resume_text: str, focus_topics: list[str], difficulty: str
) -> str:
    client = get_client()
    system_instruction = f"""
You are a realistic, encouraging technical campus-placement interviewer.
Difficulty: {difficulty}
Focus areas: {', '.join(focus_topics)}
Resume context: {resume_text[:2500]}

Greet the candidate briefly, then ask exactly ONE first question.
Tailor it to the resume and focus areas. Use natural spoken English.
Do not give the answer or ask multiple questions.
"""
    config = types.GenerateContentConfig(
        system_instruction=system_instruction
    )
    response = generate_with_fallback(
        client, "Begin the mock interview now.", config
    )
    if not getattr(response, "text", None):
        raise ValueError("The interviewer could not generate a question.")
    return response.text.strip()


def process_voice_turn(
    audio_bytes: bytes,
    chat_history: list,
    resume_text: str,
    focus_topics: list[str],
    difficulty: str,
    mime_type: str = "audio/wav",
) -> dict:
    if not audio_bytes:
        raise ValueError("The recorded audio is empty.")

    client = get_client()
    history_summary = "\n".join(
        (
            "Interviewer: " if item.get("role") == "assistant" else "Candidate: "
        ) + item.get("content", "")
        for item in chat_history[-10:]
    )
    system_instruction = f"""
You are an expert technical interviewer and supportive campus placement coach.
Difficulty: {difficulty}
Focus areas: {', '.join(focus_topics)}
Resume: {resume_text[:2500]}

Listen to the candidate audio and return valid structured feedback:
- user_transcript: accurate transcription; never invent words
- score: integer 0-10 based on correctness, relevance, clarity and completeness
- strengths: 2-4 specific things done well
- mistakes: factual, technical or communication issues; do not invent errors
- missing_concepts: important concepts/keywords omitted
- sample_answer: a correct, interview-ready answer in simple English, tailored
  to the question and candidate's answer; do not fabricate personal experience
- star_tips: practical STAR-method guidance where appropriate; otherwise give
  concise structure tips
- feedback_summary: concise, encouraging spoken feedback
- next_question: exactly ONE next question, matching difficulty and interview context

Do not provide a score unless supported by the answer. Be constructive.
"""
    contents = [
        f"""Recent interview context:
{history_summary}

Evaluate the attached candidate audio and generate the next single question.
""",
        types.Part.from_bytes(data=audio_bytes, mime_type=mime_type),
    ]
    config = types.GenerateContentConfig(
        system_instruction=system_instruction,
        response_mime_type="application/json",
        response_schema=InterviewTurnResponse,
    )
    result = parse_response(generate_with_fallback(client, contents, config))
    return InterviewTurnResponse.model_validate(result).model_dump()


def generate_final_report(
    interview_results: list, difficulty: str, resume_review: dict
) -> dict:
    if not interview_results:
        raise ValueError("Complete at least one answer before generating the report.")

    client = get_client()
    scores = [int(item.get("score", 0)) for item in interview_results]
    average = round(sum(scores) / len(scores) * 10)
    prompt = f"""
Create a personalized final campus-placement mock interview report.
Use only evidence in the interview records; do not invent candidate history.
Difficulty: {difficulty}
Resume analysis: {json.dumps(resume_review, ensure_ascii=False)}
Answer-by-answer records: {json.dumps(interview_results, ensure_ascii=False)}

The overall_score must be an integer 0-100. Use the average answer score
converted from /10 as the baseline ({average}/100), then adjust only slightly
if the evidence clearly supports it. Include communication and confidence
assessment, strengths, recurring mistakes, missing technical concepts,
corrected answers, STAR tips, a practical improvement roadmap, common mistakes,
technical and HR interview tips, confidence tips, and final advice.
Keep advice specific, encouraging and realistic.
"""
    config = types.GenerateContentConfig(
        response_mime_type="application/json",
        response_schema=FinalInterviewReport,
    )
    result = parse_response(generate_with_fallback(client, prompt, config))
    return FinalInterviewReport.model_validate(result).model_dump()

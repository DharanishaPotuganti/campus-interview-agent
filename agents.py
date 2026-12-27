import os
import json
import time
import streamlit as st
from google import genai
from google.genai import types
from google.genai.errors import APIError
from pydantic import BaseModel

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
    match_score: int
    strengths: list[str]
    missing_keywords: list[str]
    bullet_diffs: list[BulletDiff]
    prep_roadmap: list[SkillPrepItem]
    focus_topics_for_interview: list[str]

class InterviewTurnResponse(BaseModel):
    user_transcript: str
    feedback_and_score: str
    next_question: str

MODELS = ["gemini-3.5-flash-lite", "gemini-3.0-flash", "gemini-2.5-flash-lite"]

def get_client():
    api_key = st.secrets.get("GEMINI_API_KEY") or os.environ.get("GEMINI_API_KEY")
    return genai.Client(api_key=api_key)

def generate_with_fallback(client, contents, config):
    last_error = None
    for model_name in MODELS:
        for attempt in range(2):
            try:
                return client.models.generate_content(
                    model=model_name,
                    contents=contents,
                    config=config,
                )
            except APIError as e:
                last_error = e
                if e.code in (429, 503):
                    time.sleep(1.5)
                    continue
                elif e.code == 404:
                    break
                raise e
    raise last_error

def analyze_resume(resume_text: str, job_description: str) -> dict:
    client = get_client()
    prompt = f"""
    You are an expert technical recruiter and career coach for campus placements.
    Analyze the Resume against the Job Description.
    
    Provide:
    1. match_score (0-100).
    2. strengths (3-5 bullet points).
    3. missing_keywords (important technical skills/tools missing from the resume).
    4. bullet_diffs: Extract 3 to 4 actual weak or generic bullet points from the resume, rewrite each with strong action verbs and measurable impact, and explain why the change helps.
    5. prep_roadmap: 4 to 5 prioritized skills/concepts (High/Medium priority) the candidate must learn or revise before the real interview, with a concrete action step for each.
    6. focus_topics_for_interview: 3-4 weak areas to probe during the mock interview.

    RESUME:
    {resume_text}

    JOB DESCRIPTION:
    {job_description}
    """
    config = types.GenerateContentConfig(
        response_mime_type="application/json",
        response_schema=ResumeReview,
        temperature=0.3,
    )
    response = generate_with_fallback(client, prompt, config)
    return json.loads(response.text)

def start_voice_interview(resume_text: str, focus_topics: list[str], difficulty: str) -> str:
    client = get_client()
    system_instruction = f"""
    You are a realistic, encouraging technical interviewer conducting a spoken voice mock interview.
    Difficulty Level: {difficulty}.
    Focus Areas from Candidate's Resume Gaps: {', '.join(focus_topics)}.
    Resume Context: {resume_text[:1500]}

    Rules:
    - Keep your spoken response concise (2-3 sentences max) so it sounds natural when read aloud.
    - Briefly greet the candidate and ask your FIRST question tailored to the {difficulty} difficulty level.
    """
    config = types.GenerateContentConfig(
        system_instruction=system_instruction,
        temperature=0.6,
    )
    response = generate_with_fallback(client, "Begin the voice interview now.", config)
    return response.text

def process_voice_turn(
    audio_bytes: bytes,
    chat_history: list,
    resume_text: str,
    focus_topics: list[str],
    difficulty: str,
) -> dict:
    client = get_client()
    system_instruction = f"""
    You are a technical interviewer conducting a spoken voice-to-voice campus placement interview.
    Difficulty Level: {difficulty}.
    Focus Areas: {', '.join(focus_topics)}.
    Resume Context: {resume_text[:1500]}

    Instructions:
    1. Listen to the candidate's audio answer and accurately transcribe what they said in 'user_transcript'.
    2. In 'feedback_and_score', give crisp, constructive spoken feedback (1-2 sentences) and a score out of 10.
    3. In 'next_question', ask ONE clear follow-up question matching the {difficulty} level.
    4. Keep 'feedback_and_score' and 'next_question' natural and concise for text-to-speech playback.
    """

    history_summary = "\n".join(
        [f"{'Interviewer' if m['role'] == 'assistant' else 'Candidate'}: {m['content']}" for m in chat_history[-6:]]
    )

    contents = [
        f"Recent Interview Context:\n{history_summary}\n\nEvaluate the candidate's spoken answer attached below and ask the next question.",
        types.Part.from_bytes(data=audio_bytes, mime_type="audio/wav"),
    ]

    config = types.GenerateContentConfig(
        system_instruction=system_instruction,
        response_mime_type="application/json",
        response_schema=InterviewTurnResponse,
        temperature=0.5,
    )
    response = generate_with_fallback(client, contents, config)
    return json.loads(response.text)


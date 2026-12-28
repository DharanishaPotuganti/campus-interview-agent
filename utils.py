import io
from datetime import datetime

from pypdf import PdfReader
from gtts import gTTS


def extract_text_from_pdf(uploaded_file) -> str:
    try:
        uploaded_file.seek(0)
        reader = PdfReader(uploaded_file)
        if reader.is_encrypted:
            raise ValueError(
                "This PDF is password protected. Please upload an unlocked PDF."
            )
        text_parts = []
        for page in reader.pages:
            extracted = page.extract_text()
            if extracted:
                text_parts.append(extracted)
        text = "\n".join(text_parts).strip()
        if not text:
            raise ValueError(
                "No readable text found in the PDF. "
                "Please upload a text-based PDF instead of a scanned image."
            )
        return text
    except ValueError:
        raise
    except Exception as error:
        raise ValueError(f"Unable to read the uploaded PDF: {error}") from error


def text_to_speech_bytes(text: str) -> bytes | None:
    try:
        if not text or not text.strip():
            return None
        clean_text = (
            text.replace("*", "").replace("#", "").replace("`", "")
        )
        tts = gTTS(text=clean_text, lang="en", slow=False)
        mp3_fp = io.BytesIO()
        tts.write_to_fp(mp3_fp)
        mp3_fp.seek(0)
        return mp3_fp.read()
    except Exception:
        return None


def generate_markdown_report(
    review: dict,
    messages: list,
    difficulty: str,
    interview_results: list | None = None,
    final_report: dict | None = None,
) -> str:
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    lines = [
        "# Campus AI Career & Mock Interview Report",
        "",
        f"**Generated:** {timestamp}",
        f"**Interview Difficulty:** {difficulty}",
        f"**ATS Alignment Score:** {review.get('match_score', 0)}%",
        "",
        "## Resume Strengths",
    ]
    lines.extend(f"- {item}" for item in review.get("strengths", []))
    lines.extend(["", "## Missing Resume Keywords"])
    lines.extend(f"- `{item}`" for item in review.get("missing_keywords", []))

    if interview_results:
        lines.extend(["", "## Question-wise Interview Evaluation"])
        for index, item in enumerate(interview_results, 1):
            lines.extend([
                f"### Question {index}",
                f"**Question:** {item.get('question', '')}",
                f"**Candidate answer:** {item.get('answer', '')}",
                f"**Score:** {item.get('score', 0)}/10",
                "**Strengths:**",
            ])
            lines.extend(f"- {x}" for x in item.get("strengths", []))
            lines.append("**Mistakes:**")
            lines.extend(f"- {x}" for x in item.get("mistakes", []))
            lines.append("**Missing concepts:**")
            lines.extend(f"- {x}" for x in item.get("missing_concepts", []))
            lines.extend([
                "",
                f"**Suggested answer:** {item.get('sample_answer', '')}",
                "",
            ])

    if final_report:
        lines.extend([
            "",
            "## Final Interview Assessment",
            "",
            f"**Overall score:** {final_report.get('overall_score', 0)}/100",
            f"**Communication:** {final_report.get('communication_assessment', '')}",
            f"**Confidence:** {final_report.get('confidence_assessment', '')}",
            "",
        ])
        sections = [
            ("Overall strengths", "overall_strengths"),
            ("Recurring mistakes", "recurring_mistakes"),
            ("Missing technical concepts", "missing_technical_concepts"),
            ("STAR method tips", "star_method_tips"),
            ("Improvement roadmap", "improvement_roadmap"),
            ("Common mistakes to avoid", "common_mistakes_to_avoid"),
            ("Technical interview tips", "technical_interview_tips"),
            ("HR interview tips", "hr_interview_tips"),
            ("Confidence tips", "confidence_tips"),
        ]
        for heading, key in sections:
            lines.extend([f"## {heading}"])
            lines.extend(f"- {x}" for x in final_report.get(key, []))
            lines.append("")
        lines.extend([
            "## Final Advice",
            final_report.get("final_advice", ""),
            "",
        ])

    lines.extend(["## Interview Transcript", ""])
    if not messages:
        lines.append("_No interview questions completed yet._")
    else:
        for message in messages:
            speaker = (
                "AI Interviewer"
                if message.get("role") == "assistant"
                else "Candidate"
            )
            lines.extend([f"**{speaker}:**", message.get("content", ""), ""])
    return "\n".join(lines)

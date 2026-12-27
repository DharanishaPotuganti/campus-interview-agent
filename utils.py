import io
from datetime import datetime
from pypdf import PdfReader
from gtts import gTTS

def extract_text_from_pdf(uploaded_file) -> str:
    reader = PdfReader(uploaded_file)
    text = ""
    for page in reader.pages:
        extracted = page.extract_text()
        if extracted:
            text += extracted + "\n"
    return text.strip()

def text_to_speech_bytes(text: str) -> bytes:
    clean_text = text.replace("*", "").replace("#", "").replace("`", "")
    tts = gTTS(text=clean_text, lang="en", slow=False)
    mp3_fp = io.BytesIO()
    tts.write_to_fp(mp3_fp)
    mp3_fp.seek(0)
    return mp3_fp.read()

def generate_markdown_report(review: dict, messages: list, difficulty: str) -> str:
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    lines = [
        "# 🎯 Campus AI Career & Mock Interview Report",
        f"**Generated:** {timestamp} | **Interview Difficulty:** {difficulty}",
        f"**ATS Alignment Score:** {review['match_score']}%",
        "",
        "## ✅ Key Strengths",
    ]
    for s in review["strengths"]:
        lines.append(f"- {s}")

    lines.append("\n## ⚠️ Missing Keywords")
    for kw in review["missing_keywords"]:
        lines.append(f"- `{kw}`")

    lines.append("\n## ✍️ Side-by-Side Resume Improvements")
    for idx, item in enumerate(review["bullet_diffs"], 1):
        lines.append(f"### Bullet #{idx}")
        lines.append(f"- **Original:** {item['original']}")
        lines.append(f"- **Improved:** {item['improved']}")
        lines.append(f"- **Why:** {item['reason']}")

    lines.append("\n## 📚 Skills to Learn & Real Interview Prep Roadmap")
    for skill in review["prep_roadmap"]:
        lines.append(f"- **[{skill['priority']}] {skill['skill']}**: {skill['why_it_matters']} -> *Action:* {skill['prep_action']}")

    lines.append("\n## 🎙️ Voice Mock Interview Transcript")
    if not messages:
        lines.append("_No interview questions completed yet._")
    else:
        for msg in messages:
            speaker = "🤖 AI Interviewer" if msg["role"] == "assistant" else "🧑‍🎓 Candidate (Voice)"
            lines.append(f"**{speaker}:** {msg['content']}\n")

    return "\n".join(lines)


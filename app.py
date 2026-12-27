import hashlib
import streamlit as st
from utils import extract_text_from_pdf, text_to_speech_bytes, generate_markdown_report
from agents import analyze_resume, start_voice_interview, process_voice_turn

st.set_page_config(page_title="Campus AI Career Agent", page_icon="🎯", layout="wide")

st.markdown("""
<style>
    .diff-box-old {
        background-color: rgba(255, 75, 75, 0.1);
        border-left: 4px solid #ff4b4b;
        padding: 12px 16px;
        border-radius: 6px;
        margin-bottom: 8px;
    }
    .diff-box-new {
        background-color: rgba(0, 200, 83, 0.1);
        border-left: 4px solid #00c853;
        padding: 12px 16px;
        border-radius: 6px;
        margin-bottom: 8px;
    }
    .prep-card {
        background-color: rgba(120, 120, 120, 0.08);
        border-radius: 8px;
        padding: 14px 18px;
        margin-bottom: 10px;
    }
</style>
""", unsafe_allow_html=True)

st.title("🎯 Campus Resume & Voice Mock Interview Agent")
st.caption("ATS Resume Auditor • Side-by-Side Bullet Rewriter • Real-Time Voice-to-Voice Interviewer")

with st.sidebar:
    st.header("⚙️ Interview Setup")
    uploaded_resume = st.file_uploader("1. Upload Resume (PDF)", type=["pdf"])
    jd_input = st.text_area("2. Paste Target Job Description", height=150, placeholder="e.g., Full Stack Developer / AI Intern...")
    difficulty = st.selectbox(
        "3. Select Interview Difficulty",
        [
            "Easy — HR & Behavioral",
            "Medium — Core CS & Projects",
            "Hard — System Design & Deep Tech",
        ],
        index=1,
    )
    analyze_btn = st.button("🚀 Analyze & Start Voice Session", type="primary", use_container_width=True)

    if st.session_state.get("review"):
        st.divider()
        report_md = generate_markdown_report(
            st.session_state.review,
            st.session_state.messages,
            st.session_state.difficulty,
        )
        st.download_button(
            label="📥 Download Full Report (.md)",
            data=report_md,
            file_name="campus_interview_report.md",
            mime="text/markdown",
            use_container_width=True,
        )

if "review" not in st.session_state:
    st.session_state.review = None
if "messages" not in st.session_state:
    st.session_state.messages = []
if "resume_text" not in st.session_state:
    st.session_state.resume_text = ""
if "latest_audio" not in st.session_state:
    st.session_state.latest_audio = None
if "processed_audio_hashes" not in st.session_state:
    st.session_state.processed_audio_hashes = set()
if "difficulty" not in st.session_state:
    st.session_state.difficulty = difficulty

if analyze_btn:
    if not uploaded_resume or not jd_input:
        st.error("Please upload your resume PDF and paste a target job description.")
    else:
        with st.spinner("Auditing resume, building prep roadmap & initializing voice interviewer..."):
            st.session_state.difficulty = difficulty
            st.session_state.resume_text = extract_text_from_pdf(uploaded_resume)
            st.session_state.review = analyze_resume(st.session_state.resume_text, jd_input)
            st.session_state.messages = []
            st.session_state.processed_audio_hashes = set()

            first_q = start_voice_interview(
                st.session_state.resume_text,
                st.session_state.review["focus_topics_for_interview"],
                difficulty,
            )
            st.session_state.messages.append({"role": "assistant", "content": first_q})
            st.session_state.latest_audio = text_to_speech_bytes(first_q)

if st.session_state.review:
    rev = st.session_state.review

    tab1, tab2, tab3 = st.tabs([
        "📊 ATS Audit & Side-by-Side Diff",
        "📚 Skills & Real Interview Prep",
        "🎙️ Voice-to-Voice Mock Interview",
    ])

    with tab1:
        m1, m2, m3 = st.columns(3)
        m1.metric("ATS Alignment Score", f"{rev['match_score']}%")
        m2.metric("Missing Keywords", len(rev["missing_keywords"]))
        m3.metric("Interview Mode", st.session_state.difficulty.split("—")[0].strip())
        st.progress(min(max(rev["match_score"], 0), 100) / 100)

        col1, col2 = st.columns(2)
        with col1:
            st.subheader("✅ Key Strengths")
            for s in rev["strengths"]:
                st.write(f"- {s}")
        with col2:
            st.subheader("⚠️ Missing Keywords")
            if rev["missing_keywords"]:
                st.write(" ".join([f"`{kw}`" for kw in rev["missing_keywords"]]))
            else:
                st.success("Great keyword coverage!")

        st.divider()
        st.subheader("🔄 Side-by-Side Resume Bullet Improvements")
        for idx, diff in enumerate(rev["bullet_diffs"], 1):
            st.markdown(f"**Improvement #{idx}** — *{diff['reason']}*")
            c_old, c_new = st.columns(2)
            with c_old:
                st.markdown(f"<div class='diff-box-old'><b>❌ Original Resume Bullet</b><br>{diff['original']}</div>", unsafe_allow_html=True)
            with c_new:
                st.markdown(f"<div class='diff-box-new'><b>✅ ATS-Optimized Rewrite</b><br>{diff['improved']}</div>", unsafe_allow_html=True)

    with tab2:
        st.subheader("🎯 Skills to Learn & Prepare Before Your Real Interview")
        st.write("Focus on these high-impact areas tailored to your resume gaps and target role:")
        for item in rev["prep_roadmap"]:
            badge = "🔴 High Priority" if "high" in item["priority"].lower() else "🟡 Medium Priority"
            st.markdown(
                f"""
                <div class="prep-card">
                    <b>{badge} | {item['skill']}</b><br>
                    <span><b>Why it matters:</b> {item['why_it_matters']}</span><br>
                    <span><b>Action Plan:</b> {item['prep_action']}</span>
                </div>
                """,
                unsafe_allow_html=True,
            )

    with tab3:
        st.subheader(f"🎙️ Live Voice Interview ({st.session_state.difficulty})")
        st.info("Listen to the AI interviewer's question below, then click the microphone button to record your spoken answer.")

        if st.session_state.latest_audio:
            st.audio(st.session_state.latest_audio, format="audio/mp3", autoplay=True)

        audio_recording = st.audio_input("🎤 Record your spoken answer (click mic to start/stop)")

        if audio_recording is not None:
            audio_bytes = audio_recording.read()
            audio_hash = hashlib.md5(audio_bytes).hexdigest()

            if audio_hash not in st.session_state.processed_audio_hashes:
                st.session_state.processed_audio_hashes.add(audio_hash)
                with st.spinner("Listening to your answer, evaluating & generating voice response..."):
                    turn_result = process_voice_turn(
                        audio_bytes=audio_bytes,
                        chat_history=st.session_state.messages,
                        resume_text=st.session_state.resume_text,
                        focus_topics=rev["focus_topics_for_interview"],
                        difficulty=st.session_state.difficulty,
                    )

                    st.session_state.messages.append({
                        "role": "user",
                        "content": turn_result["user_transcript"],
                    })

                    spoken_reply = f"{turn_result['feedback_and_score']} Next question: {turn_result['next_question']}"
                    st.session_state.messages.append({
                        "role": "assistant",
                        "content": spoken_reply,
                    })
                    st.session_state.latest_audio = text_to_speech_bytes(spoken_reply)
                    st.rerun()

        st.divider()
        st.subheader("📝 Live Voice Transcript")
        for msg in st.session_state.messages:
            with st.chat_message(msg["role"]):
                st.markdown(msg["content"])
else:
    st.info("👈 Upload your resume PDF, paste a target job description, choose a difficulty level, and click **Analyze & Start Voice Session** in the sidebar.")



import hashlib
import html
import copy
import streamlit as st

from utils import (
    extract_text_from_pdf,
    text_to_speech_bytes,
    generate_markdown_report,
)

from agents import (
    analyze_resume,
    start_voice_interview,
    process_voice_turn,
    generate_final_report,
)


# ==========================================
# PAGE CONFIGURATION
# ==========================================

st.set_page_config(
    page_title="Campus AI Career Agent",
    page_icon="🎯",
    layout="wide",
)


# ==========================================
# SESSION STATE
# ==========================================

DEFAULTS = {
    "review": None,
    "resume_text": "",
    "job_description": "",
    "difficulty": "Medium — Core CS & Projects",
    "preparation_open": False,
    "interview_started": False,
    "interview_finished": False,
    "messages": [],
    "latest_audio": None,
    "show_audio_player": False,
    "processed_audio_hashes": set(),
    "interview_results": [],
    "question_number": 0,
    "audio_widget_version": 0,
    "final_report": None,
}

for key, value in DEFAULTS.items():
    if key not in st.session_state:
        st.session_state[key] = copy.deepcopy(value)


# ==========================================
# CUSTOM CSS
# ==========================================

st.markdown("""
<style>
    .main-title {
        font-size: 32px;
        font-weight: 700;
    }

    .diff-box-old {
        background-color: rgba(255, 75, 75, 0.1);
        border-left: 4px solid #ff4b4b;
        padding: 14px;
        border-radius: 7px;
        margin-bottom: 10px;
        overflow-wrap: anywhere;
    }

    .diff-box-new {
        background-color: rgba(0, 200, 83, 0.1);
        border-left: 4px solid #00c853;
        padding: 14px;
        border-radius: 7px;
        margin-bottom: 10px;
        overflow-wrap: anywhere;
    }

    .prep-card {
        background-color: rgba(120, 120, 120, 0.08);
        border-radius: 10px;
        padding: 16px;
        margin-bottom: 12px;
    }
</style>
""", unsafe_allow_html=True)


# ==========================================
# HEADER
# ==========================================

st.title("🎯 Campus AI Career Agent")

st.caption(
    "AI Resume Analyzer | Interview Preparation | "
    "Voice-to-Voice Mock Interview"
)


# ==========================================
# SIDEBAR
# ==========================================

with st.sidebar:

    st.header("⚙️ Candidate Setup")

    uploaded_resume = st.file_uploader(
        "Upload Your Resume",
        type=["pdf"],
    )

    jd_input = st.text_area(
        "Target Job Description",
        height=180,
        placeholder="Paste your target job description here...",
    )

    difficulty = st.selectbox(
        "Interview Difficulty",
        [
            "Easy — HR & Behavioral",
            "Medium — Core CS & Projects",
            "Hard — System Design & Deep Tech",
        ],
        index=1,
    )

    st.divider()

    if st.button("🔄 Reset Application", use_container_width=True):

        for key, value in DEFAULTS.items():
            st.session_state[key] = copy.deepcopy(value)

        st.rerun()

    if st.session_state.review:

        report = generate_markdown_report(
            st.session_state.review,
            st.session_state.messages,
            st.session_state.difficulty,
            st.session_state.interview_results,
            st.session_state.final_report,
        )

        st.download_button(
            "📥 Download Interview Report",
            data=report,
            file_name="campus_interview_report.md",
            mime="text/markdown",
            use_container_width=True,
        )


# ==========================================
# THREE MAIN STAGES
# ==========================================

st.divider()

stage1, stage2, stage3 = st.tabs([
    "📊 1. Resume Analysis",
    "📚 2. Interview Preparation",
    "🎙️ 3. Voice Mock Interview",
])


# ==========================================
# STAGE 1: RESUME ANALYSIS
# ==========================================

with stage1:

    st.header("📊 AI Resume Analysis")

    st.write(
        "Analyze your resume against a job description "
        "and identify how well your profile matches the role."
    )

    st.info(
        "This stage only analyzes your resume. "
        "It will NOT start the voice interview or play audio."
    )

    analyze_button = st.button(
        "🔍 Analyze My Resume",
        type="primary",
        use_container_width=True,
        disabled=not uploaded_resume or not jd_input.strip(),
        key="analyze_resume_button",
    )

    if analyze_button:

        try:

            with st.spinner("AI is analyzing your resume..."):

                resume_text = extract_text_from_pdf(uploaded_resume)

                review = analyze_resume(
                    resume_text,
                    jd_input,
                )

                st.session_state.review = review
                st.session_state.resume_text = resume_text
                st.session_state.job_description = jd_input
                st.session_state.difficulty = difficulty

                # Reset dependent stages when a new resume is analyzed.
                st.session_state.preparation_open = False
                st.session_state.interview_started = False
                st.session_state.interview_finished = False
                st.session_state.messages = []
                st.session_state.latest_audio = None
                st.session_state.show_audio_player = False
                st.session_state.processed_audio_hashes = set()
                st.session_state.interview_results = []
                st.session_state.question_number = 0
                st.session_state.audio_widget_version = 0
                st.session_state.final_report = None

            st.success("Resume analysis completed!")

        except Exception as error:
            st.error(f"Resume analysis failed: {error}")

    if st.session_state.review:

        rev = st.session_state.review

        st.divider()

        st.subheader("📈 Resume Analysis Results")

        col1, col2, col3 = st.columns(3)

        col1.metric(
            "ATS Match Score",
            f"{rev['match_score']}%",
        )

        col2.metric(
            "Missing Keywords",
            len(rev["missing_keywords"]),
        )

        col3.metric(
            "Bullet Improvements",
            len(rev["bullet_diffs"]),
        )

        st.progress(
            min(max(rev["match_score"], 0), 100) / 100
        )

        left, right = st.columns(2)

        with left:

            st.subheader("✅ Your Strengths")

            for strength in rev["strengths"]:
                st.write(f"✓ {strength}")

        with right:

            st.subheader("⚠️ Missing Keywords")

            if rev["missing_keywords"]:

                for keyword in rev["missing_keywords"]:
                    st.write(f"• {keyword}")

            else:
                st.success("Excellent keyword coverage!")

        st.divider()

        st.subheader("🔄 Resume Bullet Improvements")

        for index, item in enumerate(rev["bullet_diffs"], 1):

            st.markdown(f"### Improvement {index}")

            st.caption(item["reason"])

            old, new = st.columns(2)

            with old:

                st.markdown(
                    f"""
                    <div class="diff-box-old">
                        <b>❌ Original Bullet</b>
                        <br><br>
                        {html.escape(item['original'])}
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

            with new:

                st.markdown(
                    f"""
                    <div class="diff-box-new">
                        <b>✅ Improved Bullet</b>
                        <br><br>
                        {html.escape(item['improved'])}
                    </div>
                    """,
                    unsafe_allow_html=True,
                )


# ==========================================
# STAGE 2: INTERVIEW PREPARATION
# ==========================================

with stage2:

    st.header("📚 AI Interview Preparation")

    st.write(
        "Prepare for your target job with a personalized "
        "learning roadmap based on your resume."
    )

    if not st.session_state.review:

        st.warning(
            "First complete Resume Analysis in Stage 1."
        )

    else:

        st.info(
            "Click the button below to view your personalized "
            "preparation roadmap. No voice interview will start."
        )

        if st.button(
            "🚀 Generate My Interview Preparation",
            type="primary",
            use_container_width=True,
        ):

            st.session_state.preparation_open = True

        if st.session_state.preparation_open:

            rev = st.session_state.review

            st.divider()

            st.subheader("🎯 Your Personalized Preparation Roadmap")

            for index, item in enumerate(rev["prep_roadmap"], 1):

                priority = item["priority"].lower()

                priority_label = (
                    "🔴 HIGH PRIORITY"
                    if "high" in priority
                    else "🟡 MEDIUM PRIORITY"
                )

                st.markdown(
                    f"""
                    <div class="prep-card">
                        <h4>{index}. {priority_label}</h4>
                        <h3>{html.escape(item['skill'])}</h3>
                        <b>Why should you learn this?</b>
                        <p>{html.escape(item['why_it_matters'])}</p>
                        <b>What should you do?</b>
                        <p>{html.escape(item['prep_action'])}</p>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

            st.divider()

            st.subheader("🎯 Important Interview Focus Topics")

            for topic in rev["focus_topics_for_interview"]:
                st.write(f"• {topic}")

            st.success(
                "Your interview preparation roadmap is ready!"
            )


# ==========================================
# STAGE 3: AUTOMATIC VOICE MOCK INTERVIEW
# ==========================================

with stage3:
    st.header("🎙️ AI Voice-to-Voice Mock Interview")
    st.write(
        "Start once. The interviewer speaks each question, evaluates each "
        "completed recording automatically, and continues with the next question."
    )

    if not st.session_state.review:
        st.warning("Please complete Resume Analysis before starting the interview.")
    else:
        st.info(
            "After you stop recording, the app automatically evaluates that "
            "recording. Question audio includes pause, resume and stop controls. "
            "If autoplay is blocked, press Play in the audio player."
        )

        if not st.session_state.interview_started:
            st.markdown("### Ready to begin?")
            st.write(f"Difficulty: **{st.session_state.difficulty}**")
            if st.button(
                "🎙️ Start Mock Interview",
                type="primary",
                use_container_width=True,
            ):
                try:
                    with st.spinner("Preparing your first interview question..."):
                        first_question = start_voice_interview(
                            st.session_state.resume_text,
                            st.session_state.review["focus_topics_for_interview"],
                            st.session_state.difficulty,
                        )
                        st.session_state.messages = [{
                            "role": "assistant",
                            "content": first_question,
                        }]
                        st.session_state.question_number = 1
                        st.session_state.interview_results = []
                        st.session_state.final_report = None
                        st.session_state.latest_audio = text_to_speech_bytes(
                            first_question
                        )
                        st.session_state.show_audio_player = True
                        st.session_state.interview_started = True
                        st.session_state.interview_finished = False
                        st.session_state.processed_audio_hashes = set()
                        st.session_state.audio_widget_version = 0
                    st.rerun()
                except Exception as error:
                    st.error(f"Could not start interview: {error}")

        if st.session_state.interview_started:
            if st.session_state.interview_finished:
                st.success("Your mock interview has ended.")
            else:
                st.success(
                    f"Interview in progress · Question {st.session_state.question_number}"
                )
                st.divider()

                # Current AI question and its persistent, controllable audio player.
                current_question = ""
                for item in reversed(st.session_state.messages):
                    if item.get("role") == "assistant":
                        current_question = item.get("content", "")
                        break

                st.subheader("🤖 AI Interviewer's Question")
                st.write(current_question or "Your next question is being prepared.")

                if st.session_state.latest_audio:
                    st.audio(
                        st.session_state.latest_audio,
                        format="audio/mp3",
                        autoplay=True,
                    )
                    st.caption(
                        "Use the player controls to pause, resume, replay or stop the question."
                    )
                elif current_question:
                    st.warning(
                        "Question audio could not be generated. You can still read "
                        "the question and record your answer."
                    )

                st.divider()
                st.subheader("🎤 Record Your Answer")
                audio_recording = st.audio_input(
                    "Record your answer. Processing starts automatically when you stop recording.",
                    key=f"candidate_audio_{st.session_state.audio_widget_version}",
                )

                # A completed audio_input value triggers a Streamlit rerun.
                # Hashing prevents the same recording from being evaluated twice.
                if audio_recording is not None:
                    audio_bytes = audio_recording.getvalue()
                    audio_hash = hashlib.sha256(audio_bytes).hexdigest()

                    if (
                        audio_bytes
                        and audio_hash not in st.session_state.processed_audio_hashes
                    ):
                        try:
                            with st.spinner(
                                "AI is transcribing and evaluating your answer..."
                            ):
                                mime_type = (
                                    getattr(audio_recording, "type", None)
                                    or "audio/wav"
                                )
                                result = process_voice_turn(
                                    audio_bytes=audio_bytes,
                                    chat_history=st.session_state.messages,
                                    resume_text=st.session_state.resume_text,
                                    focus_topics=st.session_state.review[
                                        "focus_topics_for_interview"
                                    ],
                                    difficulty=st.session_state.difficulty,
                                    mime_type=mime_type,
                                )

                                question = current_question
                                answer = result["user_transcript"]
                                score = result["score"]

                                st.session_state.interview_results.append({
                                    "question_number": len(
                                        st.session_state.interview_results
                                    ) + 1,
                                    "question": question,
                                    "answer": answer,
                                    "score": score,
                                    "strengths": result["strengths"],
                                    "mistakes": result["mistakes"],
                                    "missing_concepts": result["missing_concepts"],
                                    "sample_answer": result["sample_answer"],
                                    "star_tips": result["star_tips"],
                                    "feedback_summary": result["feedback_summary"],
                                })

                                st.session_state.messages.append({
                                    "role": "user",
                                    "content": answer,
                                })
                                feedback_text = (
                                    f"Feedback: {result['feedback_summary']} "
                                    f"Score: {score} out of 10. "
                                    f"Strengths: {'; '.join(result['strengths'])}. "
                                    f"Areas to improve: {'; '.join(result['mistakes'])}. "
                                    f"Suggested answer: {result['sample_answer']}"
                                )
                                st.session_state.messages.append({
                                    "role": "assistant",
                                    "content": (
                                        feedback_text
                                        + " Next question: "
                                        + result["next_question"]
                                    ),
                                })
                                st.session_state.processed_audio_hashes.add(
                                    audio_hash
                                )
                                st.session_state.question_number += 1

                                next_question = result["next_question"]
                                st.session_state.messages.append({
                                    "role": "assistant",
                                    "content": next_question,
                                })
                                st.session_state.latest_audio = (
                                    text_to_speech_bytes(next_question)
                                )
                                st.session_state.show_audio_player = True
                                st.session_state.audio_widget_version += 1

                            st.rerun()
                        except Exception as error:
                            st.error(f"Answer evaluation failed: {error}")

                # Show the latest evaluation in a readable format.
                if st.session_state.interview_results:
                    latest = st.session_state.interview_results[-1]
                    st.divider()
                    st.subheader(
                        f"📋 Feedback for Answer {latest['question_number']}"
                    )
                    st.metric("Answer Score", f"{latest['score']}/10")
                    st.markdown("**What you did well**")
                    for point in latest["strengths"]:
                        st.write(f"✓ {point}")
                    st.markdown("**Mistakes / improvements**")
                    for point in latest["mistakes"]:
                        st.write(f"• {point}")
                    st.markdown("**Missing concepts and keywords**")
                    if latest["missing_concepts"]:
                        for point in latest["missing_concepts"]:
                            st.write(f"• {point}")
                    else:
                        st.write("No major missing concepts were identified.")
                    st.markdown("**Interview-ready sample answer**")
                    st.info(latest["sample_answer"])
                    if latest["star_tips"]:
                        st.markdown("**STAR method / answer structure tips**")
                        for point in latest["star_tips"]:
                            st.write(f"• {point}")

                st.divider()
                if st.button(
                    "⏹️ End Mock Interview and Generate Final Report",
                    type="secondary",
                    use_container_width=True,
                ):
                    if not st.session_state.interview_results:
                        st.warning("Record at least one answer before ending.")
                    else:
                        try:
                            with st.spinner(
                                "Preparing your complete interview assessment..."
                            ):
                                st.session_state.final_report = generate_final_report(
                                    st.session_state.interview_results,
                                    st.session_state.difficulty,
                                    st.session_state.review,
                                )
                            st.session_state.interview_finished = True
                            st.session_state.latest_audio = None
                            st.session_state.show_audio_player = False
                            st.rerun()
                        except Exception as error:
                            st.error(f"Could not generate the final report: {error}")

            # Full transcript remains available during and after the interview.
            st.divider()
            st.subheader("📝 Interview Transcript")
            for message in st.session_state.messages:
                with st.chat_message(message["role"]):
                    st.markdown(
                        "**AI Interviewer**"
                        if message["role"] == "assistant"
                        else "**Your Answer**"
                    )
                    st.write(message["content"])

            # Final assessment and report download.
            if st.session_state.interview_finished and st.session_state.final_report:
                report = st.session_state.final_report
                st.divider()
                st.header("🏆 Final Interview Report")
                st.metric("Overall Interview Score", f"{report['overall_score']}/100")
                st.subheader("Communication Assessment")
                st.write(report["communication_assessment"])
                st.subheader("Confidence Assessment")
                st.write(report["confidence_assessment"])

                report_sections = [
                    ("Overall strengths", "overall_strengths"),
                    ("Recurring mistakes", "recurring_mistakes"),
                    ("Missing technical concepts", "missing_technical_concepts"),
                    ("STAR method tips", "star_method_tips"),
                    ("Personalized improvement roadmap", "improvement_roadmap"),
                    ("Common mistakes to avoid", "common_mistakes_to_avoid"),
                    ("Technical interview tips", "technical_interview_tips"),
                    ("HR interview tips", "hr_interview_tips"),
                    ("Confidence tips", "confidence_tips"),
                ]
                for heading, key in report_sections:
                    with st.expander(heading, expanded=True):
                        for item in report.get(key, []):
                            st.write(f"• {item}")

                st.subheader("Final Advice")
                st.success(report["final_advice"])

                st.subheader("Question-wise scores")
                for item in st.session_state.interview_results:
                    st.write(
                        f"Question {item['question_number']}: "
                        f"**{item['score']}/10** — {item['question']}"
                    )

                full_report = generate_markdown_report(
                    st.session_state.review,
                    st.session_state.messages,
                    st.session_state.difficulty,
                    st.session_state.interview_results,
                    report,
                )
                st.download_button(
                    "📥 Download Complete Interview Report",
                    data=full_report,
                    file_name="campus_ai_final_interview_report.md",
                    mime="text/markdown",
                    use_container_width=True,
                )

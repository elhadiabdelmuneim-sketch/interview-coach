import base64
import io
import re
import time
import urllib.request
import wave
import zipfile

import streamlit as st
from sarvamai import SarvamAI

QUESTION_PROMPT = (
    "You are an interview coach. Write exactly five interview questions for this job ad"
    " (and CV, if given), mixing skills and behaviour. Use plain English without jargon"
    " (say 'serious customer complaint', not 'escalation'). Start each with 'Please describe'"
    " or 'How would you'. Return only a numbered list, one question per line."
)
GUIDE = (
    "A good answer says what the situation was, what you did and what changed."
    " Speak for 30 to 60 seconds."
)
COACH_PROMPT = (
    "You are an interview coach. Give three short, numbered tips to improve this answer."
    " Do not invent facts about the candidate. Use plain English."
)
LANGUAGES = {
    "English": None, "Hindi": "hi-IN", "Bengali": "bn-IN", "Tamil": "ta-IN",
    "Telugu": "te-IN", "Marathi": "mr-IN", "Gujarati": "gu-IN", "Kannada": "kn-IN",
    "Malayalam": "ml-IN", "Punjabi": "pa-IN", "Odia": "od-IN",
}
RUBRIC = {
    "Relevance": ["Does not answer the question", "General or only partly answers",
                  "Answers with a related example", "Links the example to this job"],
    "Structure": ["No clear order", "Action or result missing",
                  "Situation, action and result", "Brief, clear, own role obvious"],
    "Evidence": ["Claims only", "Example with little detail",
                 "Specific actions and outcome", "Specific actions and measured result"],
}


def chat(client, system, user):
    response = client.chat.completions(
        model="sarvam-105b",
        messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
        reasoning_effort=None,
        max_tokens=2000,
    )
    content = response.choices[0].message.content
    if not content:
        raise RuntimeError("Sarvam 105B returned an empty reply")
    return content


def to_lines(client, text, language):
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    code = LANGUAGES[language]
    if not code:
        return lines
    return [
        client.text.translate(
            input=line, source_language_code="en-IN",
            target_language_code=code, model="sarvam-translate:v1",
        ).translated_text
        for line in lines
    ]


def split_questions(text):
    parts = re.split(r"(?m)^[\s*#]*\d+[.)][\s*]*", text)
    parts = parts[1:] if len(parts) > 1 else parts
    return [" ".join(part.split()) for part in parts if len(part.strip()) > 20][:5]


def speak(client, text, code):
    response = client.text_to_speech.convert(
        text=text[:2000], language_code=code, model="bulbul:v3", speaker="priya"
    )
    return base64.b64decode(response.audios[0])


def transcribe(client, data, code):
    # The quick speech-to-text call takes short clips, so send 25-second pieces.
    parts = []
    with wave.open(io.BytesIO(data)) as source:
        params = source.getparams()
        while frames := source.readframes(params.framerate * 25):
            piece = io.BytesIO()
            with wave.open(piece, "wb") as out:
                out.setparams(params)
                out.writeframes(frames)
            result = client.speech_to_text.transcribe(
                file=("answer.wav", piece.getvalue(), "audio/wav"),
                model="saaras:v3", mode="transcribe", language_code=code,
            )
            parts.append(result.transcript)
    return " ".join(parts)


def read_cv(client, data):
    job = client.doc_ai.parse(
        file=[("cv.pdf", data, "application/pdf")], language="en-IN", output_format="md"
    )
    for _ in range(40):
        status = client.doc_ai.get_status(job_id=job.job_id).status
        if status in ("completed", "partially_completed", "failed", "rejected"):
            break
        time.sleep(3)
    if status not in ("completed", "partially_completed"):
        raise RuntimeError("CV could not be read")
    url = client.doc_ai.get_download_url(job_id=job.job_id).url
    with urllib.request.urlopen(url, timeout=60) as reply:
        archive = zipfile.ZipFile(io.BytesIO(reply.read()))
    return "\n".join(archive.read(n).decode("utf-8") for n in archive.namelist() if n.endswith(".md"))


def score(client, job_ad, question, answer):
    response = client.decisions.create(
        model="sarvam-prism",
        state={"job_ad": job_ad, "question": question, "answer": answer},
        questions={
            name: {"type": "score", "instructions": f"Rate the {name.lower()} of the answer.",
                   "criteria": levels}
            for name, levels in RUBRIC.items()
        },
    )
    return {name: round(response.answers[name].score + 1, 1) for name in RUBRIC}


st.set_page_config(page_title="Interview Practice Coach", page_icon="🎤")
st.title("Interview Practice Coach")
st.write("Practise for a real job, get scored, then try again and improve.")
state = st.session_state

job_ad = st.text_area("Job ad", height=200, max_chars=4000)
cv = st.file_uploader("Your CV (PDF, optional)", type="pdf")
st.caption("Your CV is sent to Sarvam to be read. Use a test CV if you prefer.")
language = st.selectbox("Language", list(LANGUAGES))

if st.button("Get my questions", type="primary"):
    if not job_ad.strip():
        st.warning("Paste a job ad first.")
    else:
        try:
            client = SarvamAI(api_subscription_key=st.secrets["SARVAM_API_KEY"])
            with st.spinner("Writing your questions..."):
                material = f"Job ad:\n{job_ad}"
                if cv:
                    material += f"\n\nCV:\n{read_cv(client, cv.getvalue())[:6000]}"
                for _ in range(2):
                    english = split_questions(chat(client, QUESTION_PROMPT, material))
                    if len(english) == 5:
                        break
                if not english:
                    raise RuntimeError("No questions came back")
                translated = to_lines(client, "\n".join(english), language)
                shown = [f"Q{i + 1}. {q}" for i, q in enumerate(translated)]
            state.english, state.shown = english, shown
            state.code = LANGUAGES[language] or "en-IN"
            state.guide = " ".join(to_lines(client, GUIDE, language))
            state.scores, state.result = {}, None
        except Exception as error:
            st.error(f"Something went wrong ({type(error).__name__}: {str(error)[:150]}). Please try again.")

if state.get("shown"):
    number = st.radio("Choose a question", range(len(state.shown)),
                      format_func=lambda i: state.shown[i])
    code = state.get("code", "en-IN")
    if st.button("🔊 Hear the question"):
        try:
            client = SarvamAI(api_subscription_key=st.secrets["SARVAM_API_KEY"])
            spoken = state.shown[number].split(". ", 1)[-1]
            st.audio(speak(client, spoken, code), format="audio/wav", autoplay=True)
        except Exception as error:
            st.error(f"Could not play it ({type(error).__name__}: {str(error)[:150]}).")

    st.info(state.get("guide", GUIDE))
    voice = st.audio_input("Speak your answer (or type it below)", key=f"voice{number}")
    if voice and state.get(f"heard{number}") != hash(voice.getvalue()):
        try:
            client = SarvamAI(api_subscription_key=st.secrets["SARVAM_API_KEY"])
            with st.spinner("Listening..."):
                state[f"answer{number}"] = transcribe(client, voice.getvalue(), code)[:3000]
            state[f"heard{number}"] = hash(voice.getvalue())
        except Exception as error:
            st.error(f"Could not transcribe ({type(error).__name__}: {str(error)[:150]}).")

    answer = st.text_area("Your answer", height=180, max_chars=3000, key=f"answer{number}")
    if st.button("Score my answer"):
        if not answer.strip():
            st.warning("Write an answer first.")
        else:
            try:
                client = SarvamAI(api_subscription_key=st.secrets["SARVAM_API_KEY"])
                with st.spinner("Scoring..."):
                    question = state.english[number]
                    marks = score(client, job_ad, question, answer)
                    tips = chat(client, COACH_PROMPT,
                                f"Question: {question}\nAnswer: {answer}\nScores out of 4: {marks}")
                    tips = to_lines(client, tips, language)
                state.result = (number, marks, state.scores.get(number), tips)
                state.scores[number] = marks
            except Exception as error:
                st.error(f"Something went wrong ({type(error).__name__}: {str(error)[:150]}). Please try again.")

    if state.get("result") and state.result[0] == number:
        _, marks, before, tips = state.result
        for name, value in marks.items():
            filled = int(round(value))
            line = f"**{name}: {value}/4**  {'🟦' * filled}{'⬜' * (4 - filled)}"
            if before:
                line += f"  ({value - before[name]:+.1f})"
            st.markdown(line)
        st.markdown("\n".join(tips))
        st.info("Improve your answer above and score it again.")

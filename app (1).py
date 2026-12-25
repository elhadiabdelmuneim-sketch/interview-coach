import streamlit as st
from sarvamai import SarvamAI

PROMPT = (
    "You are an interview coach. Write exactly five interview questions for this "
    "job ad, mixing skills and behaviour. Return only a numbered list in plain English."
)
LANGUAGES = {
    "English": None, "Hindi": "hi-IN", "Bengali": "bn-IN", "Tamil": "ta-IN",
    "Telugu": "te-IN", "Marathi": "mr-IN", "Gujarati": "gu-IN", "Kannada": "kn-IN",
    "Malayalam": "ml-IN", "Punjabi": "pa-IN", "Odia": "od-IN",
}


def translate(client, text, code):
    lines = []
    for line in text.splitlines():
        if line.strip():
            result = client.text.translate(
                input=line.strip(),
                source_language_code="en-IN",
                target_language_code=code,
                model="sarvam-translate:v1",
            )
            lines.append(result.translated_text)
    return "\n".join(lines)


st.set_page_config(page_title="Interview Practice Coach", page_icon="🎤")
st.title("Interview Practice Coach")
st.write("Paste a job ad and get five interview questions in your language.")

job_ad = st.text_area("Job ad", height=220, max_chars=4000)
language = st.selectbox("Question language", list(LANGUAGES))

if st.button("Get my questions", type="primary"):
    st.session_state.pop("questions", None)
    if not job_ad.strip():
        st.warning("Paste a job ad first.")
    else:
        try:
            client = SarvamAI(api_subscription_key=st.secrets["SARVAM_API_KEY"])
            with st.spinner("Writing your questions..."):
                response = client.chat.completions(
                    model="sarvam-105b",
                    messages=[
                        {"role": "system", "content": PROMPT},
                        {"role": "user", "content": job_ad},
                    ],
                )
                questions = response.choices[0].message.content
                if LANGUAGES[language]:
                    questions = translate(client, questions, LANGUAGES[language])
            st.session_state.questions = questions
        except Exception as error:
            st.error(f"Something went wrong ({type(error).__name__}). Please try again.")

if st.session_state.get("questions"):
    st.markdown(st.session_state.questions)

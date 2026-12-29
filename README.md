# Interview Practice Coach

Live app: https://interview-coach-589k5h9ig7civcuqkkprab.streamlit.app

Demo video: https://drive.google.com/file/d/1FZSMmXI3rIiQk1h_LAstY2y0y72rS7Nw/view?usp=drivesdk

Practise for a real job: paste a job ad (and optionally upload your CV), answer tailored questions by voice or text, get scored on relevance, structure and evidence, then retry and see your score change. Works in English and 10 Indian languages: Hindi, Bengali, Tamil, Telugu, Marathi, Gujarati, Kannada, Malayalam, Punjabi and Odia.

Built for the Sarvam Year-End Hackathon (Learn a New Skill track).

## Sarvam products
- **Sarvam 105B** writes questions and coaching tips.
- **Sarvam Prism** scores each answer.
- **Sarvam Translate** translates questions and tips.
- **Document AI** reads the CV.
- **Bulbul** reads each question aloud.
- **Saaras** turns your spoken answer into text.

## Setup
1. `pip install -r requirements.txt`
2. Add `SARVAM_API_KEY = "your-key"` to `.streamlit/secrets.toml` (never commit this file).
3. `streamlit run app.py`

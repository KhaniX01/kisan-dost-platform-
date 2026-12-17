import io, json
import streamlit as st
from groq import Groq
from gtts import gTTS

STT_MODEL = "whisper-large-v3"
LLM_MODEL = "openai/gpt-oss-120b"

PROMPT = """You extract crop listings from Urdu, Sindhi or Roman Urdu speech of Pakistani farmers.
Return only JSON: {"crop": English crop name or null, "quantity_maund": number or null,
"price_per_maund": number in PKR or null}. Never guess a missing value.
Convert spoken number words to digits. 1 ton = 25 maunds; 1 maund = 40 kg."""

def client():
    return Groq(api_key=st.secrets["GROQ_API_KEY"])

def transcribe(audio, lang):
    result = client().audio.transcriptions.create(
        file=("speech.wav", audio.getvalue()), model=STT_MODEL,
        language="sd" if lang == "Sindhi" else "ur")
    return result.text.strip()

def extract(text):
    reply = client().chat.completions.create(
        model=LLM_MODEL, temperature=0, reasoning_effort="low",
        response_format={"type": "json_object"},
        messages=[{"role": "system", "content": PROMPT}, {"role": "user", "content": text}])
    data = json.loads(reply.choices[0].message.content)

    def number(value):
        try:
            return max(float(value), 0.0)
        except (TypeError, ValueError):
            return 0.0

    return {"crop": str(data.get("crop") or ""), "qty": number(data.get("quantity_maund")),
            "price": number(data.get("price_per_maund"))}

def speak(text):
    """Urdu audio. gTTS has no Sindhi voice."""
    out = io.BytesIO()
    gTTS(text, lang="ur").write_to_fp(out)
    return out.getvalue()

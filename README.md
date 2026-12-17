# 🌾 Kisan Dost
Voice-first crop marketplace for small farmers in Sindh.

**Stack:** Streamlit, Python, SQLite, Groq (Whisper large v3 + GPT-OSS 120B), gTTS.

## Run locally
    pip install -r requirements.txt
    cp .streamlit/secrets.toml.example .streamlit/secrets.toml   # add your key
    streamlit run app.py

## Deploy
1. Push this folder to GitHub (never push `secrets.toml`).
2. On share.streamlit.io create an app from the repo with main file `app.py`.
3. Paste the two lines of your secrets into the app's Secrets settings.

## Demo flow
Register a Farmer and a Buyer, approve the Buyer in Admin, speak a crop as the farmer,
send an offer as the buyer, then accept it as the farmer.

## Known limits
- SQLite on Streamlit Cloud is temporary: data can be lost on restart.
- Phone numbers are not OTP verified; there is no login attempt limit.
- Sindhi speech recognition needs testing. Voice replies are Urdu only.
- No offline drafts, maps, or SMS/WhatsApp yet.
- Market prices are sample data.

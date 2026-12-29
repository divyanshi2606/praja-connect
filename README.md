# Praja Connect (ప్రజా కనెక్ట్) — Telugu Voice AI Consumer Protection Web App

**Languages:** Website UI (`English` · `తెలుగు`) | Voice AI (`English` · `తెలుగు` · `Tenglish`)  
**Stack:** Python (FastAPI + SQLite + ReportLab + QRCode + Pillow + httpx) + Vanilla JavaScript (WebRTC Camera + BarcodeDetector QR/Barcode + MediaRecorder + Web Audio Waveform + Web Speech API)

## Key Features
1. **Bill Forensic Guard** — Camera/photo capture, voice explanation, deterministic math/over-MRP/extra-fee/duplicate audit, spoken explanation.
2. **Food & Health Safety Guard** — Device-only `localStorage` profile (Name, Age, Gender, Phone, Height, Weight, Blood Group, Auto BMI, Ration Card No., Aadhaar No., District, Mandal/Village, FPS No., Allergies, Diseases), **top-right AI Mic Assistant** with separate English & Telugu recordings, **product photo + QR/Barcode scanner** (OpenFoodFacts live lookup when online), personalized risks, and **final verdict AI Voice Note player**.
3. **Ration Guard & Lookup (AP PDS)** — Card format validator, clearly labeled sample test registry (`WAP1234567890`, `281104567890123`, `PHH5556667778`, `ANN1122334455`), quota/shortfall calculator, and **step-by-step Ration Complaint Side Guide**.
4. **Fair-Price / Market Variation Check** — English/Telugu/Tenglish alias matching across AP essentials with visual variation meter.
5. **Universal Complaint Center** — Voice-assisted drafting, auto-synced profile fields, PDF + scannable QR packet, and **step-by-step Official Website Filing Side Guide**.
6. **Aha AI Voice Chat Box** — Dedicated floating robot voice assistant (`Aha`) at the bottom-right for voice/text Q&A in English, Telugu, or Tenglish.
7. **Live AI Keys Setup** — Click **AI Keys** in the top bar to save your real `SARVAM_API_KEY` (and optional `GEMINI_API_KEY`) directly into `.env` without restarting.

## Quick Start
```powershell
python run.py
```
- App: `http://127.0.0.1:8000`
- Swagger API Docs: `http://127.0.0.1:8000/docs`

## Transparency & Privacy Notes
- Health profiles and Aadhaar numbers stay strictly inside browser `localStorage` (never sent to external APIs).
- Sample AP ration cards and benchmark prices are clearly labeled demonstration datasets. Official AP PDS portals (`epds1.ap.gov.in`, `aepos.ap.gov.in`) require citizen OTP/CAPTCHA; this app never bypasses security checks.

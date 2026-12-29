import re
from typing import Any, Dict, List, Optional
import httpx
from backend.config import get_sarvam_key

SARVAM_STT_URL = "https://api.sarvam.ai/speech-to-text"
SARVAM_TTS_URL = "https://api.sarvam.ai/text-to-speech"


def normalize_voice_lang(language_code: str) -> str:
    """Map UI language choice (en-IN, te-IN, tenglish) to canonical mode."""
    low = (language_code or "te-IN").strip().lower()
    if low.startswith("teng") or low == "te-en":
        return "tenglish"
    if low.startswith("te"):
        return "te-IN"
    return "en-IN"


async def transcribe_audio(
    audio_bytes: bytes, filename: str = "recording.webm", language_code: str = "te-IN"
) -> Dict[str, Any]:
    """Transcribe audio with Sarvam AI Saaras (v4 with fallback to saarika:v2.5) when API key is configured."""
    api_key = get_sarvam_key()
    mode = normalize_voice_lang(language_code)
    if not api_key:
        return {
            "ok": False,
            "engine": "browser_fallback",
            "transcript": "",
            "message": "SARVAM_API_KEY not configured. Using browser Speech Recognition fallback.",
        }

    # For Tenglish code-mixing, use "unknown" + mode="codemix" so Saaras v4 handles Telugu + English naturally
    sarvam_lang = "unknown" if mode == "tenglish" else ("te-IN" if mode == "te-IN" else "en-IN")
    sarvam_mode = "codemix" if mode == "tenglish" else "transcribe"
    content_type = "audio/wav" if filename.endswith(".wav") else "audio/webm"
    headers = {"api-subscription-key": api_key}
    errors: List[str] = []

    for model_name in ("saaras:v4", "saarika:v2.5"):
        try:
            async with httpx.AsyncClient(timeout=28.0) as client:
                files = {"file": (filename, audio_bytes, content_type)}
                data = {"model": model_name, "language_code": sarvam_lang}
                if model_name.startswith("saaras"):
                    data["mode"] = sarvam_mode
                resp = await client.post(SARVAM_STT_URL, headers=headers, files=files, data=data)
                if resp.status_code == 200:
                    payload = resp.json()
                    tx = (payload.get("transcript") or "").strip()
                    return {
                        "ok": bool(tx),
                        "engine": f"sarvam_{model_name.replace(':', '_')}",
                        "transcript": tx,
                        "language_code": payload.get("language_code", sarvam_lang),
                        "message": "" if tx else "No speech detected in recording.",
                    }
                errors.append(f"{model_name}: HTTP {resp.status_code} {resp.text[:160]}")
                if resp.status_code in (401, 403):
                    break
        except Exception as exc:
            errors.append(f"{model_name}: {exc}")

    return {
        "ok": False,
        "engine": "sarvam_error",
        "transcript": "",
        "message": " | ".join(errors) or "Sarvam STT failed.",
    }


async def synthesize_speech(text: str, language_code: str = "te-IN") -> Dict[str, Any]:
    """Synthesize speech with Sarvam AI Bulbul (v3 with fallback to v2) when API key is configured."""
    clean_text = (text or "").strip()[:1200]
    mode = normalize_voice_lang(language_code)
    if not clean_text:
        return {"ok": False, "engine": "none", "audio_base64": None}

    api_key = get_sarvam_key()
    # For Tenglish text (Latin script Telugu), en-IN reads Latin syllables better unless Telugu script is present
    has_telugu_script = bool(re.search(r"[\u0C00-\u0C7F]", clean_text))
    if mode == "te-IN":
        target_lang = "te-IN"
    elif mode == "tenglish":
        target_lang = "te-IN" if has_telugu_script else "en-IN"
    else:
        target_lang = "en-IN"

    if not api_key:
        return {
            "ok": False,
            "engine": "browser_tts",
            "audio_base64": None,
            "text": clean_text,
            "language_code": target_lang,
            "message": "SARVAM_API_KEY not configured — using browser speech synthesis.",
        }

    headers = {
        "api-subscription-key": api_key,
        "Content-Type": "application/json",
    }
    attempts = [
        {
            "model": "bulbul:v3",
            "body": {
                "text": clean_text,
                "language_code": target_lang,
                "model": "bulbul:v3",
                "speaker": "shubh",
                "pace": 1.0,
            },
        },
        {
            "model": "bulbul:v2",
            "body": {
                "inputs": [clean_text],
                "target_language_code": target_lang,
                "speaker": "anushka",
                "model": "bulbul:v2",
                "enable_preprocessing": True,
            },
        },
    ]

    errors: List[str] = []
    for attempt in attempts:
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                resp = await client.post(SARVAM_TTS_URL, headers=headers, json=attempt["body"])
                if resp.status_code == 200:
                    data = resp.json()
                    audios = data.get("audios") or []
                    if audios:
                        return {
                            "ok": True,
                            "engine": f"sarvam_{attempt['model'].replace(':', '_')}",
                            "audio_base64": audios[0],
                            "mime": "audio/wav",
                            "text": clean_text,
                            "language_code": target_lang,
                        }
                errors.append(f"{attempt['model']}: HTTP {resp.status_code} {resp.text[:160]}")
                if resp.status_code in (401, 403):
                    break
        except Exception as exc:
            errors.append(f"{attempt['model']}: {exc}")

    return {
        "ok": False,
        "engine": "browser_tts",
        "audio_base64": None,
        "text": clean_text,
        "language_code": target_lang,
        "message": " | ".join(errors) or "Sarvam TTS unavailable.",
    }


def _extract_first_number(text: str, patterns: List[str]) -> Optional[float]:
    for pat in patterns:
        m = re.search(pat, text, re.IGNORECASE)
        if m:
            try:
                return float(m.group(1))
            except ValueError:
                pass
    return None


def route_intent(text: str, preferred_lang: str = "te-IN") -> Dict[str, Any]:
    """Classify citizen's spoken Telugu/Tenglish/English request into one of the 5 modules."""
    raw = (text or "").strip()
    lower = raw.lower()
    mode = normalize_voice_lang(preferred_lang)
    trace: List[Dict[str, str]] = [
        {"step": "Voice Input Received", "detail": f"[{mode}] {raw[:120] or '(empty)'}", "status": "done"}
    ]

    ration_kw = ["ration", "pds", "rice card", "card", "biyyam", "dealer", "bpl", "aay", "phh", "fps", "రేషన్", "బియ్యం", "కార్డ్"]
    price_kw = ["price", "rate", "cost", "expensive", "tomato", "tamata", "onion", "ullipaya", "potato", "milk", "paalu", "oil", "nune", "dal", "pappu", "sugar", "panchadara", "egg", "lpg", "gas", "rs", "rupee", "entha", "ధర", "టమాట", "ఉల్లిపాయ", "పాలు", "రూపాయలు", "రేటు"]
    bill_kw = ["bill", "receipt", "overcharge", "extra charge", "wrong charge", "service charge", "gst", "total", "mrp", "packing", "carry bag", "బిల్లు", "ఎక్కువ ఛార్జ్", "తప్పు బిల్లు"]
    food_kw = ["allerg", "diabetes", "sugar patient", "bp", "hypertension", "heart", "kidney", "ingredient", "junk", "safe to eat", "healthy", "noodles", "chips", "cola", "biscuit", "cookies", "drink", "label", "packet", "qr", "barcode", "అలర్జీ", "షుగర్", "బీపీ", "తిండి", "జంక్"]
    complaint_kw = ["complaint", "complain", "report", "cheat", "fraud", "scam", "file", "expired", "spoiled", "dirty", "worst", "shop owner", "restaurant", "hotel", "refund", "warranty", "ఫిర్యాదు", "కంప్లైంట్", "మోసం", "పాడై"]

    scores = {
        "ration": sum(1 for k in ration_kw if k in lower),
        "price": sum(1 for k in price_kw if k in lower),
        "bill": sum(1 for k in bill_kw if k in lower),
        "food": sum(1 for k in food_kw if k in lower),
        "complaint": sum(1 for k in complaint_kw if k in lower),
    }

    best_module = max(scores, key=lambda k: scores[k])
    if scores[best_module] == 0:
        best_module = "complaint" if len(raw.split()) >= 5 else "bill"

    slots: Dict[str, Any] = {}
    if best_module == "ration":
        members = _extract_first_number(
            lower,
            [r"(\d+)\s*(?:member|members|people|persons|mandi|మంది)", r"(?:card lo|family of)\s*(\d+)"],
        )
        received = _extract_first_number(
            lower,
            [r"(\d+(?:\.\d+)?)\s*(?:kg|kilo|kilos|కేజీ)"],
        )
        if members:
            slots["members"] = int(members)
        if received is not None:
            slots["received_rice_kg"] = received
        if "aay" in lower or "antyodaya" in lower:
            slots["card_type"] = "aay"
        elif "phh" in lower:
            slots["card_type"] = "phh"
        elif "annapurna" in lower:
            slots["card_type"] = "annapurna"
        else:
            slots["card_type"] = "rice_bpl"
        reply_en = "Opening Ration Guard. I will verify your exact monthly allocation and any grain shortfall."
        reply_te = "రేషన్ గార్డ్ ఓపెన్ చేస్తున్నాను. మీ నెలవారీ కోటా మరియు తక్కువ వచ్చిన బియ్యం వివరాలు ఇప్పుడే లెక్కిస్తాను."
        reply_teng = "Ration Guard open chestunnanu. Mee nelavari quota mariyu takkuva vachina biyyam vivaralu ippude calculate chestanu."

    elif best_module == "price":
        price_val = _extract_first_number(
            lower,
            [r"(?:rs\.?|₹|rupees?)\s*(\d+(?:\.\d+)?)", r"(\d+(?:\.\d+)?)\s*(?:rs|rupees?|రూపాయలు|/-)"],
        )
        if price_val is None:
            nums = re.findall(r"\b(\d+(?:\.\d+)?)\b", lower)
            if nums:
                price_val = float(nums[-1])
        if price_val is not None:
            slots["quoted_price"] = price_val
        product_guess = re.sub(
            r"(?:₹|rs\.?|rupees?|రూపాయలు|\d+|per|kg|litre|liter|dozen|pack|is|for|to|cost|price|rate|entha|undi)",
            " ",
            raw,
            flags=re.IGNORECASE,
        )
        product_guess = re.sub(r"\s+", " ", product_guess).strip()
        if product_guess:
            slots["product_query"] = product_guess
        reply_en = "Opening Fair-Price Check to compare that price against local AP market benchmarks."
        reply_te = "ఫెయిర్ ప్రైస్ చెక్ ఓపెన్ చేస్తున్నాను. ఈ ధరను స్థానిక మార్కెట్ ధరలతో పోల్చి చూస్తాను."
        reply_teng = "Fair-Price Check open chestunnanu. Ee dharani local AP market rates tho compare chestanu."

    elif best_module == "bill":
        slots["voice_note"] = raw
        reply_en = "Opening Bill Forensic Guard. Please snap or upload the bill photo so I can check for extra or wrong charges."
        reply_te = "బిల్ గార్డ్ ఓపెన్ చేస్తున్నాను. దయచేసి బిల్లు ఫోటో తీయండి లేదా అప్‌లోడ్ చేయండి, అదనపు లేదా తప్పు ఛార్జీలు ఉన్నాయో తనిఖీ చేస్తాను."
        reply_teng = "Bill Guard open chestunnanu. Dayachesi bill photo teeyandi leda upload cheyandi, extra charges unnayo check chestanu."

    elif best_module == "food":
        slots["product_query"] = raw
        reply_en = "Opening Food & Health Safety Guard. Scan the product label or QR/barcode to check allergens and risks against your health profile."
        reply_te = "ఫుడ్ అండ్ హెల్త్ గార్డ్ ఓపెన్ చేస్తున్నాను. మీ ఆరోగ్య ప్రొఫైల్ ప్రకారం అలర్జీలు మరియు హానికర పదార్థాలు ఉన్నాయో తనిఖీ చేస్తాను."
        reply_teng = "Food & Health Guard open chestunnanu. Product label leda QR/barcode scan cheyandi, mee health profile tho check chestanu."

    else:
        slots["description"] = raw
        reply_en = "Opening the Complaint Assistant. Tell me the shop or product details and I will draft a formal complaint with a step-by-step official portal guide."
        reply_te = "కంప్లైంట్ అసిస్టెంట్ ఓపెన్ చేస్తున్నాను. షాప్ లేదా ప్రొడక్ట్ వివరాలు చెప్పండి, అధికారిక ఫిర్యాదు డ్రాఫ్ట్, గైడ్ మరియు QR రసీదు తయారు చేస్తాను."
        reply_teng = "Complaint Assistant open chestunnanu. Shop leda product vivaralu cheppandi, official portal guide tho formal draft ready chestanu."

    trace.append({
        "step": "Intent Classified",
        "detail": f"Routed to '{best_module}' (scores: {scores})",
        "status": "done",
    })
    if slots:
        trace.append({"step": "Slots Extracted", "detail": str(slots), "status": "done"})

    selected = reply_te if mode == "te-IN" else (reply_teng if mode == "tenglish" else reply_en)

    return {
        "module": best_module,
        "slots": slots,
        "scores": scores,
        "transcript": raw,
        "reply_en": reply_en,
        "reply_te": reply_te,
        "reply_tenglish": reply_teng,
        "reply": selected,
        "trace": trace,
    }

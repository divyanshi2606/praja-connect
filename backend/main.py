import json
from typing import Any, Dict, List, Optional
from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from backend.config import (
    FRONTEND_DIR,
    SAMPLE_DIR,
    get_gemini_key,
    get_gemini_model,
    get_sarvam_key,
    save_api_keys,
)
from backend.db import get_complaint, get_recent_audits, init_db, list_complaints, log_audit
from backend.services.aha_service import chat_with_aha, parse_profile_voice_text
from backend.services.bill_service import SAMPLE_BILLS, analyze_bill
from backend.services.complaint_service import build_complaint_pdf_bytes, create_complaint_draft, get_portals
from backend.services.food_service import FOOD_RULES, analyze_food
from backend.services.price_service import check_market_price, get_catalog
from backend.services.ration_service import (
    check_ration_allocation,
    get_card_types,
    get_sample_ration_cards,
    lookup_ration_card,
)
from backend.services.voice_service import route_intent, synthesize_speech, transcribe_audio

app = FastAPI(
    title="Praja Connect — Telugu Voice AI Consumer Protection API",
    description="Telugu / English / Tenglish Voice AI backend for Bill Audit, Food & QR Health Safety, Ration Guard & Lookup, Fair-Price Check, Aha AI Chat, and Complaint Filing.",
    version="2.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def _startup() -> None:
    init_db()


# ---------- Health & Config ----------
@app.get("/api/health")
def api_health() -> Dict[str, Any]:
    sarvam_ok = bool(get_sarvam_key())
    gemini_ok = bool(get_gemini_key())
    return {
        "status": "ok",
        "app": "Praja Connect",
        "sarvam_configured": sarvam_ok,
        "gemini_vision_configured": gemini_ok,
        "gemini_model": get_gemini_model(),
        "voice_engine": "sarvam_saaras_bulbul" if sarvam_ok else "browser_web_speech_fallback",
        "ocr_engine": "gemini_vision" if gemini_ok else "sample_and_barcode_fallback",
        "recent_audits": get_recent_audits(8),
    }


class ApiKeysRequest(BaseModel):
    sarvam_api_key: Optional[str] = None
    gemini_api_key: Optional[str] = None
    gemini_model: Optional[str] = None


@app.post("/api/config/keys")
def api_save_keys(req: ApiKeysRequest, request: Request) -> Dict[str, Any]:
    """Localhost-only helper to persist Sarvam/Gemini keys in .env without restarting."""
    client_host = request.client.host if request.client else ""
    if client_host not in ("127.0.0.1", "::1", "localhost", "testclient"):
        raise HTTPException(status_code=403, detail="API keys can only be updated locally.")
    status = save_api_keys(
        sarvam_key=req.sarvam_api_key,
        gemini_key=req.gemini_api_key,
        gemini_model=req.gemini_model,
    )
    log_audit("config", "keys_updated", status)
    return {"ok": True, **status}


# ---------- Voice Agent ----------
class IntentRequest(BaseModel):
    text: str
    language: str = "te-IN"


class SpeakRequest(BaseModel):
    text: str
    language: str = "te-IN"


@app.post("/api/voice/transcribe")
async def api_voice_transcribe(
    audio: UploadFile = File(...),
    language: str = Form("te-IN"),
) -> Dict[str, Any]:
    content = await audio.read()
    result = await transcribe_audio(content, audio.filename or "recording.webm", language)
    log_audit("voice", "transcribe", {"engine": result.get("engine"), "ok": result.get("ok")})
    return result


@app.post("/api/voice/intent")
def api_voice_intent(req: IntentRequest) -> Dict[str, Any]:
    result = route_intent(req.text, req.language)
    log_audit("voice", f"intent->{result['module']}", {"text": req.text[:100]})
    return result


@app.post("/api/voice/speak")
async def api_voice_speak(req: SpeakRequest) -> Dict[str, Any]:
    return await synthesize_speech(req.text, req.language)


# ---------- Aha AI Voice Chat & Profile Voice Parser ----------
class AhaChatRequest(BaseModel):
    message: str
    language: str = "te-IN"
    profile: Optional[Dict[str, Any]] = None


class ProfileVoiceParseRequest(BaseModel):
    text: str


@app.post("/api/aha/chat")
async def api_aha_chat(req: AhaChatRequest) -> Dict[str, Any]:
    result = await chat_with_aha(req.message, req.language, req.profile)
    log_audit("aha", "chat", {"lang": req.language, "engine": result.get("engine")})
    return result


@app.post("/api/profile/parse-voice")
def api_profile_parse_voice(req: ProfileVoiceParseRequest) -> Dict[str, Any]:
    result = parse_profile_voice_text(req.text)
    log_audit("profile", "voice_parse", {"fields": list(result.get("extracted", {}).keys())})
    return result


# ---------- Module 1: Bill Guard ----------
@app.get("/api/bill/samples")
def api_bill_samples() -> Dict[str, Any]:
    return {
        "samples": [
            {
                "id": k,
                "shop_name": v["shop_name"],
                "printed_total": v["printed_total"],
                "image_url": f"/samples/{k}",
            }
            for k, v in SAMPLE_BILLS.items()
        ]
    }


@app.post("/api/bill/analyze")
async def api_bill_analyze(
    image: Optional[UploadFile] = File(None),
    sample_id: str = Form(""),
    bill_text: str = Form(""),
    voice_note: str = Form(""),
) -> Dict[str, Any]:
    img_bytes: Optional[bytes] = None
    filename = ""
    mime = "image/jpeg"
    if image is not None:
        img_bytes = await image.read()
        filename = image.filename or ""
        mime = image.content_type or "image/jpeg"
    result = await analyze_bill(
        image_bytes=img_bytes,
        filename=filename,
        mime_type=mime,
        sample_id=sample_id,
        bill_text=bill_text,
        voice_note=voice_note,
    )
    log_audit("bill", result["status"], {"shop": result["shop_name"], "issues": len(result["findings"])})
    return result


# ---------- Module 2: Food & Health Safety Guard ----------
@app.get("/api/food/products")
def api_food_products() -> Dict[str, Any]:
    return {
        "products": FOOD_RULES["sample_products"],
        "allergens": list(FOOD_RULES["allergens"].keys()),
        "diseases": list(FOOD_RULES["diseases"].keys()),
        "disclaimer": FOOD_RULES["disclaimer"],
    }


@app.post("/api/food/analyze")
async def api_food_analyze(
    profile_json: str = Form("{}"),
    product_name: str = Form(""),
    ingredients_text: str = Form(""),
    qr_data: str = Form(""),
    barcode: str = Form(""),
    image: Optional[UploadFile] = File(None),
) -> Dict[str, Any]:
    try:
        profile = json.loads(profile_json or "{}")
    except json.JSONDecodeError:
        profile = {}
    img_bytes: Optional[bytes] = None
    mime = "image/jpeg"
    if image is not None:
        img_bytes = await image.read()
        mime = image.content_type or "image/jpeg"
    result = await analyze_food(
        profile=profile,
        product_name=product_name,
        ingredients_text=ingredients_text,
        image_bytes=img_bytes,
        mime_type=mime,
        qr_data=qr_data,
        barcode=barcode,
    )
    log_audit("food", result["verdict"], {"product": result["product_name"], "score": result["safety_score"]})
    return result


# ---------- Module 3: Ration Guard & Lookup ----------
class RationRequest(BaseModel):
    card_type: str = "rice_bpl"
    members: int = 4
    received_rice_kg: Optional[float] = None
    received_sugar_kg: Optional[float] = None
    received_dal_kg: Optional[float] = None
    extra_cash_demanded: float = 0.0


class RationLookupRequest(BaseModel):
    card_number: str


@app.get("/api/ration/rules")
def api_ration_rules() -> Dict[str, Any]:
    return get_card_types()


@app.get("/api/ration/sample-cards")
def api_ration_sample_cards() -> Dict[str, Any]:
    return get_sample_ration_cards()


@app.post("/api/ration/lookup")
def api_ration_lookup(req: RationLookupRequest) -> Dict[str, Any]:
    result = lookup_ration_card(req.card_number)
    log_audit("ration", "lookup", {"found": result.get("found"), "valid_format": result.get("valid_format")})
    return result


@app.post("/api/ration/check")
def api_ration_check(req: RationRequest) -> Dict[str, Any]:
    result = check_ration_allocation(
        card_type=req.card_type,
        members=req.members,
        received_rice_kg=req.received_rice_kg,
        received_sugar_kg=req.received_sugar_kg,
        received_dal_kg=req.received_dal_kg,
        extra_cash_demanded=req.extra_cash_demanded,
    )
    log_audit("ration", result["status"], {"card": req.card_type, "members": req.members})
    return result


# ---------- Module 4: Fair-Price / Market Variation ----------
class PriceRequest(BaseModel):
    product_query: str
    quoted_price: Optional[float] = None
    district: str = "Small Town (AP Avg)"


@app.get("/api/price/catalog")
def api_price_catalog() -> Dict[str, Any]:
    return get_catalog()


@app.post("/api/price/check")
def api_price_check(req: PriceRequest) -> Dict[str, Any]:
    result = check_market_price(
        product_query=req.product_query,
        quoted_price=req.quoted_price,
        district=req.district,
    )
    log_audit("price", result.get("status", "NOT_FOUND"), {"query": req.product_query})
    return result


# ---------- Module 5: Universal Complaint Assistant ----------
class ComplaintRequest(BaseModel):
    category: str = "bill"
    subject_name: str
    location: str = "Small Town, Andhra Pradesh"
    description: str
    complainant_name: str = ""
    complainant_phone: str = ""
    evidence_summary: str = ""
    ration_card_no: str = ""
    fps_number: str = ""
    district: str = ""
    mandal_village: str = ""


@app.get("/api/complaint/portals")
def api_complaint_portals() -> Dict[str, Any]:
    return get_portals()


@app.post("/api/complaint/draft")
def api_complaint_draft(req: ComplaintRequest) -> Dict[str, Any]:
    if not req.description.strip():
        raise HTTPException(status_code=400, detail="Please describe the complaint issue.")
    result = create_complaint_draft(
        category=req.category,
        subject_name=req.subject_name,
        location=req.location,
        description=req.description,
        complainant_name=req.complainant_name,
        complainant_phone=req.complainant_phone,
        evidence_summary=req.evidence_summary,
        ration_card_no=req.ration_card_no,
        fps_number=req.fps_number,
        district=req.district,
        mandal_village=req.mandal_village,
    )
    log_audit("complaint", f"draft:{result['id']}", {"authority": result["authority_key"]})
    return result


@app.get("/api/complaint/list")
def api_complaint_list() -> Dict[str, Any]:
    return {"complaints": list_complaints(25)}


@app.get("/api/complaint/{complaint_id}/pdf")
def api_complaint_pdf(complaint_id: str) -> Response:
    rec = get_complaint(complaint_id)
    if not rec:
        raise HTTPException(status_code=404, detail="Complaint draft not found.")
    pdf_bytes = build_complaint_pdf_bytes(rec)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{complaint_id}.pdf"'},
    )


# ---------- Static Files & SPA ----------
app.mount("/samples", StaticFiles(directory=str(SAMPLE_DIR)), name="samples")
app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")


@app.get("/")
def serve_home() -> FileResponse:
    return FileResponse(str(FRONTEND_DIR / "index.html"))

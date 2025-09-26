import os, io, tempfile, json
from typing import Tuple, Dict, Any, Optional, List
import pdfplumber
from pdf2image import convert_from_bytes
from PIL import Image
import pytesseract

from app.core.config import get_settings
try:
    from openai import OpenAI
    HAVE_OPENAI = True
except Exception:
    HAVE_OPENAI = False

UPLOAD_DIR = os.getenv("UPLOAD_DIR", os.path.abspath("./uploads"))
os.makedirs(UPLOAD_DIR, exist_ok=True)

def _is_pdf(filename: str, content_type: str) -> bool:
    return filename.lower().endswith(".pdf") or "pdf" in (content_type or "").lower()

def extract_text_from_pdf_bytes(pdf_bytes: bytes) -> Tuple[str, bool]:
    """
    Try digital text via pdfplumber first. If mostly empty → OCR via pdf2image+pytesseract.
    Returns: (text, ocr_used)
    """
    text_chunks: List[str] = []
    ocr_used = False

    # 1) pdfplumber attempt
    try:
        with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
            for page in pdf.pages:
                t = page.extract_text() or ""
                if t: text_chunks.append(t)
    except Exception:
        pass

    combined = "\n".join(text_chunks).strip()
    if len(combined) >= 200:  # heuristic: enough text found
        return combined, ocr_used

    # 2) OCR fallback
    try:
        images = convert_from_bytes(pdf_bytes, fmt="png")
        ocr_texts = []
        for im in images:
            ocr_texts.append(pytesseract.image_to_string(im))
        ocr_used = True
        return "\n".join(ocr_texts).strip(), ocr_used
    except Exception:
        # final fallback—return whatever we had
        return combined, ocr_used

def extract_text_from_image_bytes(image_bytes: bytes) -> Tuple[str, bool]:
    try:
        im = Image.open(io.BytesIO(image_bytes))
        text = pytesseract.image_to_string(im)
        return text.strip(), True
    except Exception:
        return "", True

def save_uploaded_file(filename: str, content_type: str, data: bytes) -> str:
    safe_name = filename.replace("/", "_").replace("\\", "_")
    out_path = os.path.join(UPLOAD_DIR, safe_name)
    # ensure unique if clash
    base, ext = os.path.splitext(out_path)
    i = 1
    while os.path.exists(out_path):
        out_path = f"{base}_{i}{ext}"
        i += 1
    with open(out_path, "wb") as f:
        f.write(data)
    return out_path

def _get_ollama_client():
    s = get_settings()
    if not HAVE_OPENAI:
        raise RuntimeError("OpenAI client not available")
    return OpenAI(base_url=f"{s.OLLAMA_HOST.rstrip('/')}/v1", api_key=s.OPENAI_API_KEY), s.OLLAMA_MODEL

def map_text_to_applicant_fields(raw_text: str) -> Dict[str, Any]:
    """
    Use your local LLM to normalize raw_text into the Applicant schema + extra_data.
    """
    client, model = _get_ollama_client()
    system = (
        "You are an information extraction engine. Extract applicant details as JSON.\n"
        "Output ONLY valid JSON with keys:\n"
        "{"
        "\"name\": str, \"emirates_id\": str, \"age\": int, \"family_size\": int,\n"
        "\"job_role\": str, \"skills\": [str,...], \"monthly_income_aed\": float,\n"
        "\"liabilities_aed\": float, \"assets_aed\": float, \"employment_history_months\": int,\n"
        "\"region\": str, \"extra_data\": { ... any other relevant fields from document ... }\n"
        "}\n"
        "If a field is missing, fill a sensible default (age>=1, family_size>=1, income>=0)."
    )
    user = f"Document text:\n```\n{raw_text[:4000]}\n```"  # truncate to keep request small
    resp = client.chat.completions.create(
        model=model,
        messages=[{"role":"system","content":system},{"role":"user","content":user}],
        temperature=0.2,
        max_tokens=128000,
    )
    txt = resp.choices[0].message.content.strip()
    # Robust JSON extraction
    if "```json" in txt:
        txt = txt.split("```json",1)[1].split("```",1)[0]
    elif "```" in txt:
        txt = txt.split("```",1)[1].split("```",1)[0]
    data = json.loads(txt)

    # normalize types a bit
    data.setdefault("skills", [])
    if isinstance(data.get("skills"), str):
        data["skills"] = [s.strip() for s in data["skills"].split(",") if s.strip()]
    data.setdefault("extra_data", {})
    return data

from typing import List, Dict, Any
from app.core.config import get_settings

try:
    from openai import OpenAI
    HAVE_OPENAI = True
except Exception:
    HAVE_OPENAI = False

def _compose_context_from_applicant(applicant_row: dict) -> str:
    parts = [
        f"Name: {applicant_row.get('name')}",
        f"Emirates ID: {applicant_row.get('emirates_id')}",
        f"Age: {applicant_row.get('age')}",
        f"Family Size: {applicant_row.get('family_size')}",
        f"Job Role: {applicant_row.get('job_role')}",
        f"Skills: {', '.join(applicant_row.get('skills') or [])}",
        f"Monthly Income (AED): {applicant_row.get('monthly_income_aed')}",
        f"Liabilities (AED): {applicant_row.get('liabilities_aed')}",
        f"Assets (AED): {applicant_row.get('assets_aed')}",
        f"Employment History (months): {applicant_row.get('employment_history_months')}",
        f"Region: {applicant_row.get('region')}",
    ]
    return "\n".join(parts)

def _compose_context_from_decision(decision_row: dict) -> str:
    parts = [
        f"Decision: {decision_row.get('decision')}",
        f"Score: {decision_row.get('score')}",
        f"Issues: {', '.join(decision_row.get('issues') or [])}",
        "Recommendations:",
    ]
    recos = decision_row.get("recommendations") or []
    for r in recos:
        parts.append(f" - {r}")
    parts.append(f"Rationale: {decision_row.get('rationale')}")
    return "\n".join(parts)

def chat_over_records(applicant_row: dict, decision_row: dict, history: List[Dict[str,str]], question: str) -> str:
    """
    Lightweight RAG: use stored decision text as 'document' context.
    """
    if not HAVE_OPENAI:
        return "LLM client not available."
    s = get_settings()
    client = OpenAI(base_url=f"{s.OLLAMA_HOST.rstrip('/')}/v1", api_key=s.OPENAI_API_KEY)
    context_decision = _compose_context_from_decision(decision_row)
    context_applicant = _compose_context_from_applicant(applicant_row)
    msgs = [{"role":"system","content": f"You answer strictly using this enablement record:\n\n{context_applicant}\n\n{context_decision}\n\nIf unknown, say so."}]
    msgs += [{"role":h["role"], "content":h["content"]} for h in history]
    msgs.append({"role":"user","content":question})
    resp = client.chat.completions.create(model=s.OLLAMA_MODEL, messages=msgs, temperature=0.2)
    return resp.choices[0].message.content.strip()

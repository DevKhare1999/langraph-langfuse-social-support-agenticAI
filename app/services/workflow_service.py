import os
import joblib
import pandas as pd
import json, uuid
from app.schemas.applicant import Applicant
from app.schemas.decision import SystemContext
from app.schemas.agent import AgentState
from typing import Dict, Any, List, Optional
import ollama
from app.core.config import get_settings

# Lazy-loaded globals for the model
_PROVIDER_MODEL = None
_PROVIDER_LABELS = None  # this is a MultiLabelBinarizer instance

from langfuse import observe as _observe_root  # safe if missing
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import MemorySaver

# Optional Langfuse observe

from langfuse.openai import OpenAI as LFOpenAI
from langfuse import observe

s = get_settings()
    
_openai = LFOpenAI(
    base_url=f"{s.OLLAMA_HOST.rstrip('/')}/v1",
    api_key=s.OPENAI_API_KEY,
)

TOOLS: Dict[str, Dict[str, Any]] = {}

def tool(name: str, description: str):
    def register(fn):
        TOOLS[name] = {"fn": fn, "description": description}
        return fn
    return register

# === domain tools ===

@tool("validate_data", "Validate applicant data for missing/invalid fields; return JSON report.")
@observe(name="tool:validate_data")
def validate_data(payload: str) -> str:
    try:
        data = json.loads(payload)
        applicant = Applicant(**data["applicant"])  # will raise if invalid
        ctx = SystemContext(**data["system_ctx"])   # validate system settings
        issues = []
        if applicant.monthly_income_aed < 0:
            issues.append("income_negative")
        if applicant.age <= 0:
            issues.append("age_invalid")
        if applicant.family_size <= 0:
            issues.append("family_size_invalid")
        return json.dumps({"ok": len(issues) == 0, "issues": issues})
    except Exception as e:
        return json.dumps({"ok": False, "issues": [f"validation_exception: {e}"]})

@tool("eligibility_score", "Compute eligibility score 0-100 based on income, family size, liabilities, assets, employment history.")
@observe(name="tool:eligibility_score")
def eligibility_score(payload: str) -> str:
    data = json.loads(payload)
    a = Applicant(**data["applicant"]).dict()
    ctx = SystemContext(**data["system_ctx"]).dict()

    income = a["monthly_income_aed"]
    family = a["family_size"]
    liabilities = a["liabilities_aed"]
    assets = a["assets_aed"]
    months = a["employment_history_months"]

    # Simple scoring: lower income vs poverty line → higher score
    base = max(0.0, 1.2 - (income / max(1.0, ctx["poverty_line_aed"])) ) * 60.0
    # Family size bonus
    base += min(40.0, (family - 1) * 5.0)
    # Liability ratio penalty
    liab_ratio = liabilities / max(1.0, income)
    base -= max(0.0, (liab_ratio - ctx["high_liability_ratio_threshold"]) * 20.0)
    # Asset cap penalty
    if assets > ctx["asset_cap_aed"]:
        base -= 15.0
    # Employment stability bonus
    base += min(10.0, months * 0.2)

    score = max(0.0, min(100.0, base))
    decision = "approve" if score >= 60 else "soft_decline"
    return json.dumps({"score": round(score,2), "decision": decision})

def _load_provider_model_once():
    """Load sklearn pipeline + label binarizer once (lazy)."""
    global _PROVIDER_MODEL, _PROVIDER_LABELS
    if _PROVIDER_MODEL is not None and _PROVIDER_LABELS is not None:
        return
    model_path = os.path.join("app", "models", "provider_reco.joblib")
    labels_path = os.path.join("app", "models", "provider_reco_labels.joblib")
    if os.path.exists(model_path) and os.path.exists(labels_path):
        try:
            _PROVIDER_MODEL = joblib.load(model_path)
            _PROVIDER_LABELS = joblib.load(labels_path)
        except Exception:
            _PROVIDER_MODEL, _PROVIDER_LABELS = None, None
    else:
        _PROVIDER_MODEL, _PROVIDER_LABELS = None, None

@observe(name="sub_tool:enablement_recos")
def _rule_based_enablement_recos(applicant: dict, ctx: dict, top_k: int = 4) -> dict:
    """Your original heuristic as a fallback path."""
    role = str(applicant.get("job_role","")).lower()
    skills = [str(s).lower() for s in applicant.get("skills", [])]

    recos = []
    if role in [r.lower() for r in ctx.get("shortage_roles", [])]:
        recos.append({"type":"job_match","note": f"Priority matching for shortage role: {role}"})

    if any(s in skills for s in ["python","excel","sql","pandas","etl"]):
        recos.append({"type":"course","provider":"Coursera","title":"Data Analytics Professional"})
    if any(s in skills for s in ["hvac","autocad","revit","mech","site"]):
        recos.append({"type":"course","provider":"Udacity","title":"Intro to Building Systems & BIM"})

    recos.append({"type":"counseling","provider":"Career Center","note":"1:1 CV and interview prep"})
    provs = ctx.get("enablement_providers") or []
    if provs:
        recos.append({"type":"platform","provider": provs[0], "note":"Register for national programs"})
    return {"recommendations": recos[:top_k]}


@tool("enablement_recos", "Recommend upskilling, job matching and counseling based on skills and job role (ML-backed).")
@observe(name="tool:enablement_recos")
def enablement_recos(payload: str) -> str:
    """
    INPUT:  payload = json.dumps({"applicant": {...}, "system_ctx": {...}})
    OUTPUT: json.dumps({"recommendations": [...]})
    - Uses sklearn model if available; otherwise falls back to rule-based logic.
    - Keeps EXACT same I/O contract as before.
    """
    try:
        data = json.loads(payload)
        a = Applicant(**data["applicant"]).dict()
        ctx = SystemContext(**data["system_ctx"]).dict()
    except Exception as e:
        return json.dumps({"recommendations": [], "error": f"validation_exception: {e}"})

    # Ensure model is loaded (lazy)
    _load_provider_model_once()

    # If model missing, fallback to rules
    if _PROVIDER_MODEL is None or _PROVIDER_LABELS is None:
        return json.dumps(_rule_based_enablement_recos(a, ctx, top_k=4))

    # Build a single-row DataFrame consistent with training features
    row = {
        "job_role": str(a.get("job_role","")).lower(),
        "region": a.get("region", "UAE"),
        "age": int(a.get("age", 0)),
        "family_size": int(a.get("family_size", 1)),
        "monthly_income_aed": float(a.get("monthly_income_aed", 0.0)),
        "liabilities_aed": float(a.get("liabilities_aed", 0.0)),
        "assets_aed": float(a.get("assets_aed", 0.0)),
        "employment_history_months": int(a.get("employment_history_months", 0)),
        "skills": [str(s).lower() for s in (a.get("skills") or [])],
    }
    X = pd.DataFrame([row])

    # Predict probabilities and rank providers
    try:
        proba = _PROVIDER_MODEL.predict_proba(X)
        if isinstance(proba, list):  # OneVsRest sometimes returns list of arrays
            # Convert list of (n_samples, 1) into (n_samples, n_classes)
            proba = np.hstack(proba)
        proba = proba[0]  # shape: (n_labels,)
        classes = list(_PROVIDER_LABELS.classes_)
        scored = sorted(zip(classes, proba), key=lambda t: t[1], reverse=True)

        # Optional: filter against ctx.enablement_providers to keep system-consistent
        allowed = [p.lower() for p in (ctx.get("enablement_providers") or [])]
        recs = []
        for provider, p in scored:
            if allowed and provider.lower() not in allowed:
                continue
            # Map provider to a friendly type/title (customize as needed)
            if provider in ("Coursera","Udacity"):
                typ = "course"
                title = "Data Analytics Professional" if provider == "Coursera" else "Intro to Building Systems & BIM"
            elif provider in ("Nafis","Dubai Careers","Abu Dhabi HR"):
                typ, title = "platform", provider
            elif provider in ("Local Job Fair",):
                typ, title = "job_fair", provider
            else:
                typ, title = "counseling", provider
            recs.append({"type": typ, "provider": provider, "title": title, "note": f"model_score={p:.2f}"})
            if len(recs) >= 4:
                break

        # Ensure at least a couple universal supports if filtering removed too much
        if len(recs) < 2:
            recs.append({"type":"counseling","provider":"Career Center","note":"1:1 CV and interview prep"})

        return json.dumps({"recommendations": recs[:4]})

    except Exception as e:
        # Any runtime ML error → safe fallback
        return json.dumps(_rule_based_enablement_recos(a, ctx, top_k=4) | {"warning": f"ml_fallback: {e}"})

# === LLM plumbing ===
def ollama_chat(system: str, messages: List[Dict[str, str]], model: Optional[str] = None, meta: Optional[dict] = None) -> str:
    s = get_settings()
    m = ([{"role": "system", "content": system}] if system else []) + messages
    resp = _openai.chat.completions.create(
        model=(model or s.OLLAMA_MODEL),
        messages=m,
        temperature=0.2,
        metadata=meta or {},
    )
    return resp.choices[0].message.content.strip()

# ==============================
# Nodes: Planner (PaS), ReAct, Critic (Reflexion)
# ==============================

@observe(name="node:planner")
def planner_node(state: AgentState) -> AgentState:
    q = state["question"]
    system = (
        "You are a precise planning assistant. Plan the solution for social support decisioning.\n"
        "Return only JSON: {\"plan\":[\"step1\", ...]} with 3-6 steps."
    )
    msg = [{"role":"user","content": f"Question: {q}\nTools available: {', '.join(TOOLS.keys()) or 'none'}"}]
    raw = ollama_chat(system, msg, meta={"graph_node":"planner"})
    try:
        plan = json.loads(raw.lstrip("```json").rstrip("```")).get("plan", [])
    except Exception:
        plan = [s.strip(" -") for s in raw.splitlines() if s.strip()][:5]
    state["plan"] = plan or [
        "Validate applicant data",
        "Compute eligibility score",
        "Generate enablement recommendations",
        "Summarize decision (approve or soft decline)"
    ]
    return state

@observe(name="node:react")
def react_node(state: AgentState) -> AgentState:
    q = state["question"]
    plan = state.get("plan", [])
    scratch: List[Dict[str,str]] = state.get("scratchpad", [])
    cfg = state.get("config", {})
    max_steps = int(cfg.get("max_steps", 5))

    SYSTEM = (
        "You are an AI case officer using ReAct: think, choose ACTION, see OBSERVATION, repeat.\n"
        "TOOLS: " + ", ".join([f"{k}: {TOOLS[k]['description']}" for k in TOOLS]) + "\n"
        "Return ONLY JSON per step: {\"thought\": str, \"action\": str, \"input\": {\"key1\": str, \"key2\": str, ...}}.\n"
        "Use action='finish' to produce the final JSON answer with keys: decision, score, issues, recommendations, rationale."
    )

    def one_turn(history: List[Dict[str,str]]) -> Dict[str, Any]:
        history_str = "\n".join([
            f"Thought: {h.get('thought','')}\nAction: {h.get('action','')}\nObservation: {h.get('observation','')}" for h in history
        ])
        packed = json.dumps({"applicant": state["applicant"], "system_ctx": state["system_ctx"]})
        user = (
            f"Question: {q}\nPlan: {plan}\nContext: {packed}\nSo far:\n{history_str}\nNext JSON?"
        )
        raw = ollama_chat(SYSTEM, [{"role":"user","content": user}])
        try:
            return json.loads(raw)
        except Exception:
            # tolerate minor formatting issues
            i, j = raw.find("{"), raw.rfind("}")
            if i != -1 and j != -1 and j > i:
                try:
                    return json.loads(raw[i:j+1])
                except Exception:
                    pass
            return {"thought": raw[:200], "action": "finish", "input": "{}"}

    for _ in range(max_steps):
        step = one_turn(scratch)
        thought = step.get("thought","")
        action = (step.get("action") or "").strip().lower()
        tool_input = step.get("input") or ""

        if action == "finish":
            # Final answer is the thought or tool_input JSON; normalize
            try:
                #ans_obj = json.loads(tool_input) if tool_input.strip().startswith("{") else {"rationale": thought}
                ans_obj = tool_input if isinstance(tool_input, dict) else {"rationale": thought}
            except Exception:
                ans_obj = {"rationale": thought}
            # Ensure required keys exist
            ans_obj.setdefault("decision", "soft_decline")
            ans_obj.setdefault("score", None)
            ans_obj.setdefault("issues", [])
            ans_obj.setdefault("recommendations", [])
            ans_obj.setdefault("rationale", thought)
            state["answer"] = json.dumps(ans_obj, indent=2)
            return state

        if action in TOOLS:
            # Always pass applicant+ctx so tools are stateless
            base_payload = json.dumps({"applicant": state["applicant"], "system_ctx": state["system_ctx"]})
            # If the LLM provided a specific input, merge it
            try:
                override = json.loads(tool_input) if tool_input.strip().startswith("{") else {}
            except Exception:
                override = {}
            merged = json.dumps({**json.loads(base_payload), **override})
            try:
                obs = TOOLS[action]["fn"](merged)
            except Exception as e:
                obs = json.dumps({"error": f"tool_error: {e}"})
        else:
            obs = json.dumps({"error": f"unknown_action: {action}", "available": list(TOOLS.keys()) + ["finish"]})

        scratch.append({"thought": thought, "action": action, "observation": obs})
        state["scratchpad"] = scratch

    # Fallback after max steps
    fallback = {
        "decision": "soft_decline",
        "score": None,
        "issues": ["max_steps_reached"],
        "recommendations": [],
        "rationale": "Exceeded reasoning steps; provide conservative outcome."
    }
    state["answer"] = json.dumps(fallback, indent=2)
    return state

@observe(name="node:critic")
def critic_node(state: AgentState) -> AgentState:
    system = (
        "Be a strict reviewer. If the answer has missing keys, logical errors, or contradictions, return JSON {\"verdict\":\"revise\", \"revised\":{...}, \"notes\":[...]}.\n"
        "Otherwise return {\"verdict\":\"approve\", \"notes\":[...]}."
    )
    ans = state.get("answer", "{}")
    raw = ollama_chat(system, [{"role":"user","content": ans}], meta={"graph_node":"critic"})
    try:
        data = json.loads(raw.lstrip("```json").rstrip("```"))
    except Exception:
        data = {"verdict":"approve","notes":["critic_parse_fail"]}

    if data.get("verdict") == "revise" and data.get("revised"):
        state["answer"] = json.dumps(data["revised"], indent=2)
    state["critiques"] = data.get("notes", [])
    return state


# ==============================
# Graph Assembly
# ==============================

def build_graph() -> Any:
    g = StateGraph(AgentState)
    g.add_node("planner", planner_node)
    g.add_node("react", react_node)
    g.add_node("critic", critic_node)

    def start_branch(s: AgentState) -> str:
        return "planner" if s.get("config", {}).get("use_planner", True) else "react"

    def end_branch(s: AgentState) -> str:
        return "critic" if s.get("config", {}).get("use_critic", True) else END

    g.add_conditional_edges(START, start_branch, {"planner":"planner","react":"react"})
    g.add_edge("planner","react")
    g.add_conditional_edges("react", end_branch, {"critic":"critic", END: END})
    g.add_edge("critic", END)

    memory = MemorySaver()
    return g.compile(checkpointer=memory)


@_observe_root(name="run")
def run_agentic_flow(applicant: Applicant, system_ctx: SystemContext, question: str = "Assess eligibility and give enablement recommendations.", use_planner=True, use_critic=True, max_steps=5) -> dict:
    init: AgentState = {
                "question": "Assess eligibility and give enablement recommendations.",
                "applicant": applicant.dict(),
                "system_ctx": system_ctx.dict(),
                "config": {"use_planner": True, "use_critic": True, "max_steps": 5},
                "scratchpad": [],
            }
    graph = build_graph()
    cfg = {"configurable": {"thread_id": f"cli-{uuid.uuid4()}"}}
    final = graph.invoke(init, config=cfg)
    return json.loads(final.get("answer", "{ }"))
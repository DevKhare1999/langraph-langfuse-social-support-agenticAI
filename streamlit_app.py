import os
import io
import json
import time
import requests
import streamlit as st
from typing import Dict, Any, List, Optional

# =========================
# Config
# =========================
API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8000")

# =========================
# Session init
# =========================
def init_session():
    defaults = {
        "token": None,
        "username": None,
        "page": "login",           # login -> main -> (applicants / records / chat)
        "selected_applicant_id": None,
        "chat_history": {},        # { applicant_id: [{"role","content"}, ...] }
        "last_upload_response": None,
        "edited_from_extract": {}, # temp holder for edited fields from extract
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v

init_session()

# =========================
# HTTP helpers
# =========================
def _auth_headers() -> Dict[str, str]:
    return {"Authorization": f"Bearer {st.session_state['token']}"} if st.session_state["token"] else {}

def api_post(path: str, payload: Dict[str, Any], auth: bool = True) -> requests.Response:
    url = f"{API_BASE_URL}{path}"
    headers = {"Content-Type": "application/json"}
    if auth:
        headers.update(_auth_headers())
    return requests.post(url, headers=headers, data=json.dumps(payload), timeout=60)

def api_get(path: str, auth: bool = True) -> requests.Response:
    url = f"{API_BASE_URL}{path}"
    headers = {}
    if auth:
        headers.update(_auth_headers())
    return requests.get(url, headers=headers, timeout=60)

def api_patch(path: str, payload: Dict[str, Any], auth: bool = True) -> requests.Response:
    url = f"{API_BASE_URL}{path}"
    headers = {"Content-Type": "application/json"}
    if auth:
        headers.update(_auth_headers())
    return requests.patch(url, headers=headers, data=json.dumps(payload), timeout=60)

def api_upload_ingest(file_bytes: bytes, filename: str, content_type: str, applicant_id: Optional[int], save: bool) -> requests.Response:
    url = f"{API_BASE_URL}/ingest/upload"
    params = {}
    if applicant_id:
        params["applicant_id"] = str(applicant_id)
    params["save"] = "true" if save else "false"
    headers = _auth_headers()
    files = {
        "file": (filename, file_bytes, content_type or "application/octet-stream")
    }
    return requests.post(url, headers=headers, params=params, files=files, timeout=120)

# =========================
# UI Helpers
# =========================
def require_auth() -> bool:
    if not st.session_state["token"]:
        st.warning("Please log in first.")
        st.session_state["page"] = "login"
        st.rerun()
        return False
    return True

def top_nav():
    col1, col2, col3, col4 = st.columns([3,2,2,2])
    with col1:
        st.markdown("### 🤝 Social Support – Frontend (Streamlit)")
    with col2:
        if st.button("🏠 Main Menu"):
            st.session_state["page"] = "main"
            st.rerun()
    with col3:
        st.markdown(f"**User:** {st.session_state.get('username') or '-'}")
    with col4:
        if st.button("🔒 Logout"):
            st.session_state["token"] = None
            st.session_state["username"] = None
            st.session_state["page"] = "login"
            st.rerun()

def main_menu_buttons():
    st.write("")
    c1, c2, c3 = st.columns(3)
    with c1:
        if st.button("🧑‍💼 User Data (Applicant Data)", use_container_width=True):
            st.session_state["page"] = "applicants"
            st.rerun()
    with c2:
        if st.button("✅ Eligibility & Enablement Records", use_container_width=True):
            st.session_state["page"] = "records"
            st.rerun()
    with c3:
        if st.button("💬 Chat with Enablement Records", use_container_width=True):
            st.session_state["page"] = "chat"
            st.rerun()

# =========================
# Pages
# =========================
def page_login():
    st.set_page_config(page_title="Login – Social Support", page_icon="🔐", layout="centered")
    st.title("🔐 Login")

    with st.form("login_form", clear_on_submit=False):
        username = st.text_input("Username")
        password = st.text_input("Password", type="password")
        c1, c2 = st.columns(2)
        with c1:
            submit = st.form_submit_button("Login")
        with c2:
            signup = st.form_submit_button("Create account")

    if submit:
        if not username or not password:
            st.error("Please enter username and password.")
            return
        try:
            r = api_post("/auth/login", {"username": username, "password": password}, auth=False)
            if r.status_code == 200:
                st.session_state["token"] = r.json()["token"]
                st.session_state["username"] = username
                st.session_state["page"] = "main"
                st.success("Logged in!")
                st.rerun()
            else:
                st.error(r.json().get("detail") or "Login failed.")
        except Exception as e:
            st.error(f"Network error: {e}")

    if signup:
        if not username or not password:
            st.error("Please enter username and password for signup.")
            return
        try:
            r = api_post("/auth/signup", {"username": username, "password": password}, auth=False)
            if r.status_code in (200, 201):
                st.success("Account created. Now click Login.")
            else:
                st.error(r.json().get("detail") or "Signup failed.")
        except Exception as e:
            st.error(f"Network error: {e}")

def page_main():
    st.set_page_config(page_title="Main – Social Support", page_icon="🤝", layout="wide")
    top_nav()
    st.markdown("#### Choose an option")
    main_menu_buttons()

def page_applicants():
    st.set_page_config(page_title="Applicants – Social Support", page_icon="🧑‍💼", layout="wide")
    if not require_auth(): return
    top_nav()
    st.subheader("🧑‍💼 Applicant Data")

    tab_manual, tab_edit, tab_upload, tab_docs = st.tabs(
        ["✍️ Manual Entry", "🛠️ Edit Existing", "📄 Upload Document", "🗂️ View Documents"]
    )

    # --------- Manual Entry ----------
    with tab_manual:
        st.markdown("#### Create a new applicant")
        with st.form("create_applicant"):
            payload = render_applicant_form()
            submitted = st.form_submit_button("Create Applicant")
            if submitted:
                try:
                    r = api_post("/applicants", payload)
                    if r.status_code in (200, 201):
                        st.success(f"Applicant created (ID: {r.json()['id']}).")
                        st.session_state["selected_applicant_id"] = r.json()["id"]
                        time.sleep(0.8)
                        st.rerun()
                    else:
                        st.error(r.json().get("detail") or "Failed to create applicant.")
                except Exception as e:
                    st.error(f"Network error: {e}")

    # --------- Edit Existing ----------
    with tab_edit:
        st.markdown("#### Edit an existing applicant")
        row, selected_id = select_applicant_with_preview(key = "edit_select_applicant" )
        if selected_id:
            with st.form("edit_applicant"):
                update_payload = render_applicant_update_form(row)
                submitted = st.form_submit_button("Save Changes")
                if submitted:
                    try:
                        r = api_patch(f"/applicants/{selected_id}", update_payload)
                        if r.status_code == 200:
                            st.success("Applicant updated.")
                            st.session_state["selected_applicant_id"] = selected_id
                            time.sleep(0.6)
                            st.rerun()
                        else:
                            st.error(r.json().get("detail") or "Update failed.")
                    except Exception as e:
                        st.error(f"Network error: {e}")

    # --------- Upload Document ----------
    with tab_upload:
        st.markdown("#### Upload a document to extract & map applicant data")
        st.caption("PDFs with digital text use pdfplumber; scanned PDFs/images use OCR; then LLM maps fields.")
        upload_col1, upload_col2 = st.columns([2, 1])
        with upload_col1:
            file = st.file_uploader("Choose PDF or image", type=["pdf","png","jpg","jpeg","tiff","tif"])
        with upload_col2:
            applicant_id_for_update = st.text_input("Existing Applicant ID (optional)", value=str(st.session_state.get("selected_applicant_id") or ""))
            applicant_id_for_update = int(applicant_id_for_update) if applicant_id_for_update.strip().isdigit() else None
            save_new = st.checkbox("Create new from extracted fields", value=False)

        if st.button("Process Document"):
            if not file:
                st.warning("Please choose a file to upload.")
            else:
                try:
                    bytes_data = file.read()
                    content_type = file.type or "application/octet-stream"
                    resp = api_upload_ingest(bytes_data, file.name, content_type, applicant_id_for_update, save_new)
                    if resp.status_code == 200:
                        out = resp.json()
                        st.session_state["last_upload_response"] = out
                        st.session_state["edited_from_extract"] = out.get("extracted_fields") or {}
                        st.success("Document processed.")
                    else:
                        st.error(resp.json().get("detail") or "Upload failed.")
                except Exception as e:
                    st.error(f"Network error: {e}")

        if st.session_state.get("last_upload_response"):
            st.markdown("---")
            st.markdown("#### Extracted fields (editable)")
            with st.form("edit_extracted"):
                edited = render_applicant_editable_from_extract(st.session_state["edited_from_extract"])
                colA, colB = st.columns(2)
                with colA:
                    apply_existing = st.form_submit_button("Apply to Selected Applicant (PATCH)")
                with colB:
                    create_new_from_edit = st.form_submit_button("Create New Applicant from Edited Fields")

                if apply_existing:
                    if not applicant_id_for_update:
                        st.warning("Provide an existing Applicant ID to apply updates.")
                    else:
                        try:
                            r = api_patch(f"/applicants/{int(applicant_id_for_update)}", edited)
                            if r.status_code == 200:
                                st.success("Applied to existing applicant.")
                                st.session_state["selected_applicant_id"] = int(applicant_id_for_update)
                            else:
                                st.error(r.json().get("detail") or "Patch failed.")
                        except Exception as e:
                            st.error(f"Network error: {e}")

                if create_new_from_edit:
                    try:
                        # Convert update payload to create payload (fill defaults)
                        new_payload = update_to_create_payload(edited)
                        r = api_post("/applicants", new_payload)
                        if r.status_code in (200, 201):
                            st.success(f"Applicant created (ID: {r.json()['id']}).")
                            st.session_state["selected_applicant_id"] = r.json()["id"]
                        else:
                            st.error(r.json().get("detail") or "Create failed.")
                    except Exception as e:
                        st.error(f"Network error: {e}")

            st.markdown("**Raw Upload Response**")
            st.code(json.dumps(st.session_state["last_upload_response"], indent=2), language="json")

    # --------- View Documents ----------
    with tab_docs:
        st.markdown("#### View uploaded documents (linked to an applicant)")
        row, selected_id = select_applicant_with_preview(key="docs_select_applicant")
        if not selected_id:
            st.info("Select an applicant to view documents.")
        else:
            st.info("Attempting to fetch documents via `/documents?applicant_id=...` (if not implemented, ask me to add it in backend).")
            try:
                resp = api_get(f"/documents?applicant_id={selected_id}")
                if resp.status_code == 200:
                    docs = resp.json().get("documents", [])
                    if not docs:
                        st.info("No documents found for this applicant.")
                    else:
                        for d in docs:
                            with st.expander(f"📄 {d.get('filename')} (#{d.get('id')})"):
                                st.write({
                                    "content_type": d.get("content_type"),
                                    "stored_path": d.get("stored_path"),
                                    "ocr_used": d.get("ocr_used"),
                                    "text_chars": d.get("text_chars"),
                                    "created_at": d.get("created_at"),
                                })
                                if st.button(f"Show Extracted Text #{d.get('id')}", key=f"showtxt_{d.get('id')}"):
                                    # (Assumes backend has /documents/{id})
                                    r2 = api_get(f"/documents/{d.get('id')}")
                                    if r2.status_code == 200:
                                        st.code(r2.json().get("extracted_text", ""), language="markdown")
                                    else:
                                        st.warning("Backend missing /documents/{id} endpoint.")
                else:
                    st.warning("No /documents endpoint in backend yet. I can add it on request.")
            except Exception as e:
                st.error(f"Network error: {e}")

def render_applicant_form() -> Dict[str, Any]:
    c1, c2, c3 = st.columns(3)
    with c1:
        name = st.text_input("Name", value="Dev Worker")
        emirates_id = st.text_input("Emirates ID", value="784-1987-1234567-1")
        age = st.number_input("Age", min_value=1, value=29)
        family_size = st.number_input("Family Size", min_value=1, value=3)
    with c2:
        job_role = st.text_input("Job Role", value="HVAC Technician")
        skills_txt = st.text_input("Skills (comma-sep)", value="HVAC, AutoCAD, Site, Excel")
        monthly_income_aed = st.number_input("Monthly Income (AED)", min_value=0.0, value=5200.0, step=100.0)
        liabilities_aed = st.number_input("Liabilities (AED)", min_value=0.0, value=1800.0, step=100.0)
    with c3:
        assets_aed = st.number_input("Assets (AED)", min_value=0.0, value=25000.0, step=500.0)
        employment_history_months = st.number_input("Employment History (months)", min_value=0, value=10)
        region = st.text_input("Region", value="UAE")
    with st.expander("Additional data (JSON)", expanded=False):
        extra_data_text = st.text_area("extra_data", value="{}", height=120)
        try:
            extra_data = json.loads(extra_data_text) if extra_data_text.strip() else {}
        except Exception:
            st.warning("Invalid JSON; extra_data ignored.")
            extra_data = {}

    return {
        "name": name,
        "emirates_id": emirates_id,
        "age": int(age),
        "family_size": int(family_size),
        "job_role": job_role,
        "skills": [s.strip() for s in skills_txt.split(",") if s.strip()],
        "monthly_income_aed": float(monthly_income_aed),
        "liabilities_aed": float(liabilities_aed),
        "assets_aed": float(assets_aed),
        "employment_history_months": int(employment_history_months),
        "region": region,
        "extra_data": extra_data,
    }

def render_applicant_update_form(existing_row: Dict[str, Any]) -> Dict[str, Any]:
    st.caption("Leave a field blank to keep as-is. Only provided fields are updated.")
    c1, c2, c3 = st.columns(3)
    with c1:
        name = st.text_input("Name", value=existing_row.get("name", ""))
        emirates_id = st.text_input("Emirates ID", value=existing_row.get("emirates_id", ""))
        age = st.text_input("Age", value=str(existing_row.get("age", "")))
        family_size = st.text_input("Family Size", value=str(existing_row.get("family_size", "")))
    with c2:
        job_role = st.text_input("Job Role", value=existing_row.get("job_role",""))
        skills_txt = st.text_input("Skills (comma-sep)", value=", ".join(existing_row.get("skills") or []))
        monthly_income_aed = st.text_input("Monthly Income (AED)", value=str(existing_row.get("monthly_income_aed","")))
        liabilities_aed = st.text_input("Liabilities (AED)", value=str(existing_row.get("liabilities_aed","")))
    with c3:
        assets_aed = st.text_input("Assets (AED)", value=str(existing_row.get("assets_aed","")))
        employment_history_months = st.text_input("Employment History (months)", value=str(existing_row.get("employment_history_months","")))
        region = st.text_input("Region", value=existing_row.get("region",""))

    with st.expander("extra_data (merge by default)", expanded=False):
        extra_data_text = st.text_area("extra_data JSON (merged)", value=json.dumps(existing_row.get("extra_data") or {}, indent=2), height=150)
        extra_strategy = st.selectbox("extra_data strategy", ["merge","replace"], index=0, key="extra_data strategy")

    def to_float(txt): 
        return float(txt) if txt.strip() not in ("", "None") else None
    def to_int(txt):
        return int(float(txt)) if txt.strip() not in ("", "None") else None

    # Build partial update payload
    payload = {
        "name": name or None,
        "emirates_id": emirates_id or None,
        "age": to_int(age),
        "family_size": to_int(family_size),
        "job_role": job_role or None,
        "skills": [s.strip() for s in skills_txt.split(",")] if skills_txt.strip() else None,
        "monthly_income_aed": to_float(monthly_income_aed),
        "liabilities_aed": to_float(liabilities_aed),
        "assets_aed": to_float(assets_aed),
        "employment_history_months": to_int(employment_history_months),
        "region": region or None,
        "extra_strategy": extra_strategy,
    }
    # extra_data
    try:
        if extra_data_text.strip():
            payload["extra_data"] = json.loads(extra_data_text)
    except Exception:
        st.warning("Invalid extra_data JSON; ignoring.")

    # Remove keys that are None to avoid needless writes
    return {k:v for k,v in payload.items() if v is not None and (k != "skills" or v is not None)}

def render_applicant_editable_from_extract(data: Dict[str, Any]) -> Dict[str, Any]:
    """Render an editable form for fields extracted from document. Returns PATCH payload."""
    c1, c2, c3 = st.columns(3)
    with c1:
        name = st.text_input("Name", value=str(data.get("name") or ""))
        emirates_id = st.text_input("Emirates ID", value=str(data.get("emirates_id") or ""))
        age = st.text_input("Age", value=str(data.get("age") or ""))
        family_size = st.text_input("Family Size", value=str(data.get("family_size") or ""))
    with c2:
        job_role = st.text_input("Job Role", value=str(data.get("job_role") or ""))
        skills_txt = st.text_input("Skills (comma-sep)", value=", ".join(data.get("skills") or []))
        monthly_income_aed = st.text_input("Monthly Income (AED)", value=str(data.get("monthly_income_aed") or ""))
        liabilities_aed = st.text_input("Liabilities (AED)", value=str(data.get("liabilities_aed") or ""))
    with c3:
        assets_aed = st.text_input("Assets (AED)", value=str(data.get("assets_aed") or ""))
        employment_history_months = st.text_input("Employment History (months)", value=str(data.get("employment_history_months") or ""))
        region = st.text_input("Region", value=str(data.get("region") or "UAE"))

    with st.expander("extra_data (JSON)", expanded=False):
        extra_data_text = st.text_area("extra_data", value=json.dumps(data.get("extra_data") or {}, indent=2), height=150)

    def to_float(txt): 
        return float(txt) if txt.strip() else None
    def to_int(txt):
        return int(float(txt)) if txt.strip() else None

    payload = {
        "name": name or None,
        "emirates_id": emirates_id or None,
        "age": to_int(age),
        "family_size": to_int(family_size),
        "job_role": job_role or None,
        "skills": [s.strip() for s in skills_txt.split(",")] if skills_txt.strip() else None,
        "monthly_income_aed": to_float(monthly_income_aed),
        "liabilities_aed": to_float(liabilities_aed),
        "assets_aed": to_float(assets_aed),
        "employment_history_months": to_int(employment_history_months),
        "region": region or None,
        "extra_strategy": "merge",
    }
    try:
        if extra_data_text.strip():
            payload["extra_data"] = json.loads(extra_data_text)
    except Exception:
        st.warning("Invalid extra_data JSON; ignoring.")

    # Save current edits into session (so user can also create-new from them)
    st.session_state["edited_from_extract"] = {
        "name": name, "emirates_id": emirates_id,
        "age": to_int(age), "family_size": to_int(family_size),
        "job_role": job_role, "skills": [s.strip() for s in skills_txt.split(",")] if skills_txt.strip() else [],
        "monthly_income_aed": to_float(monthly_income_aed) or 0.0,
        "liabilities_aed": to_float(liabilities_aed) or 0.0,
        "assets_aed": to_float(assets_aed) or 0.0,
        "employment_history_months": to_int(employment_history_months) or 0,
        "region": region or "UAE",
        "extra_data": json.loads(extra_data_text) if extra_data_text.strip() else {},
    }
    return {k:v for k,v in payload.items() if v is not None and (k != "skills" or v is not None)}

def update_to_create_payload(edited_update_payload: Dict[str, Any]) -> Dict[str, Any]:
    """Turn a PATCH-like payload into a POST payload with defaults."""
    def get(k, default):
        return edited_update_payload.get(k, default)
    return {
        "name": get("name", "Unknown") or "Unknown",
        "emirates_id": get("emirates_id", "N/A") or "N/A",
        "age": int(get("age", 18) or 18),
        "family_size": int(get("family_size", 1) or 1),
        "job_role": get("job_role", "Unknown") or "Unknown",
        "skills": get("skills", []) or [],
        "monthly_income_aed": float(get("monthly_income_aed", 0.0) or 0.0),
        "liabilities_aed": float(get("liabilities_aed", 0.0) or 0.0),
        "assets_aed": float(get("assets_aed", 0.0) or 0.0),
        "employment_history_months": int(get("employment_history_months", 0) or 0),
        "region": get("region", "UAE") or "UAE",
        "extra_data": get("extra_data", {}) or {},
    }

def select_applicant_with_preview(key: str):
    """Select applicant and show JSON preview; returns (row, id)."""
    try:
        r = api_get("/applicants")
        if r.status_code != 200 or not r.json().get("applicants"):
            st.info("No applicants yet. Use Manual Entry or Upload Document to create one.")
            return None, None
        data = r.json()["applicants"]
        id_to_row = {row["id"]: row for row in data}
        ids = [row["id"] for row in data]
        default_index = 0
        if st.session_state["selected_applicant_id"] in id_to_row:
            default_index = ids.index(st.session_state["selected_applicant_id"])
        selected_id = st.selectbox("Select Applicant", ids, index=default_index,key = key)
        st.session_state["selected_applicant_id"] = selected_id
        row = id_to_row[selected_id]
        with st.expander("Selected Applicant JSON", expanded=False):
            st.json(row)
        return row, selected_id
    except Exception as e:
        st.error(f"Network error: {e}")
        return None, None

def page_records():
    st.set_page_config(page_title="Records – Social Support", page_icon="✅", layout="wide")
    if not require_auth(): return
    top_nav()
    st.subheader("✅ Eligibility & Enablement Records")

    # pick applicant
    try:
        r = api_get("/applicants")
        if r.status_code != 200 or not r.json().get("applicants"):
            st.warning("Add an applicant first in the User Data page.")
            return
        options = r.json()["applicants"]
        id_to_row = {row["id"]: row for row in options}
        ids = [row["id"] for row in options]
        default_index = 0
        if st.session_state["selected_applicant_id"] in id_to_row:
            default_index = ids.index(st.session_state["selected_applicant_id"])
        selected_id = st.selectbox("Select Applicant", ids, index=default_index, key="records_select_applicant")
        st.session_state["selected_applicant_id"] = selected_id
    except Exception as e:
        st.error(f"Network error: {e}")
        return

    # Controls
    colA, colB, colC = st.columns([1,1,2])
    with colA:
        compute = st.button("▶️ Compute (if missing)")
    with colB:
        refresh = st.button("🔄 Force Recompute")

    # System context (optional override)
    with st.expander("⚙️ System Context (optional)"):
        default_ctx = {
            "median_income_aed": 8000.0,
            "poverty_line_aed": 4500.0,
            "min_employment_months_required": 3,
            "high_liability_ratio_threshold": 0.6,
            "asset_cap_aed": 150000.0,
            "shortage_roles": ["care worker","hvac technician","data analyst","nurse","electrician"],
            "enablement_providers": ["Nafis","Dubai Careers","Abu Dhabi HR","Coursera","Udacity","local job fairs"]
        }
        ctx_text = st.text_area("System Context JSON", value=json.dumps(default_ctx, indent=2), height=200)
        try:
            system_ctx = json.loads(ctx_text)
        except Exception:
            system_ctx = default_ctx
            st.warning("Invalid JSON; using defaults.")

    if compute or refresh:
        try:
            payload = {"applicant_id": int(selected_id), "force_recompute": bool(refresh), "system_ctx": system_ctx}
            r = api_post("/workflow/run", payload)
            if r.status_code == 200:
                st.success("Record ready.")
                record = r.json()
                _render_record(record)
            else:
                st.error(r.json().get("detail") or "Failed to compute records.")
        except Exception as e:
            st.error(f"Network error: {e}")
    else:
        # Try fetch existing
        try:
            r = api_get(f"/workflow/records/{selected_id}")
            if r.status_code == 200:
                record = r.json()
                _render_record(record)
            else:
                st.info("No computed record found. Click **Compute** to create it.")
        except Exception as e:
            st.error(f"Network error: {e}")

def _render_record(record: Dict[str, Any]):
    c1, c2 = st.columns(2)
    with c1:
        st.metric("Decision", record.get("decision", "-"))
        st.metric("Score", str(record.get("score")))
    with c2:
        st.markdown("**Issues**")
        st.write(record.get("issues") or [])
    st.markdown("**Recommendations**")
    st.write(record.get("recommendations") or [])
    st.markdown("**Rationale**")
    st.write(record.get("rationale") or "")
    with st.expander("Raw JSON"):
        st.code(json.dumps(record, indent=2), language="json")

def page_chat():
    st.set_page_config(page_title="Chat – Social Support", page_icon="💬", layout="wide")
    if not require_auth(): return
    top_nav()
    st.subheader("💬 Chat with Enablement Records")

    # Choose applicant
    try:
        r = api_get("/applicants")
        if r.status_code != 200 or not r.json().get("applicants"):
            st.warning("Add an applicant first in the User Data page.")
            return
        options = r.json()["applicants"]
        id_to_row = {row["id"]: row for row in options}
        ids = [row["id"] for row in options]
        default_index = 0
        if st.session_state["selected_applicant_id"] in id_to_row:
            default_index = ids.index(st.session_state["selected_applicant_id"])
        selected_id = st.selectbox("Select Applicant", ids, index=default_index, key="chat_select_applicant")
        st.session_state["selected_applicant_id"] = selected_id
    except Exception as e:
        st.error(f"Network error: {e}")
        return

    # Ensure records exist
    rec_resp = api_get(f"/workflow/records/{selected_id}")
    if rec_resp.status_code != 200:
        st.warning("No enablement records yet. Go to **Eligibility & Enablement Records** and compute first.")
        return

    # Init chat history for this applicant
    if str(selected_id) not in st.session_state["chat_history"]:
        st.session_state["chat_history"][str(selected_id)] = []

    # Render history
    history = st.session_state["chat_history"][str(selected_id)]
    for turn in history:
        with st.chat_message(turn["role"]):
            st.write(turn["content"])

    # Input box
    prompt = st.chat_input("Ask about this applicant's enablement records...")
    if prompt:
        history.append({"role":"user","content": prompt})
        with st.chat_message("user"):
            st.write(prompt)

        try:
            payload = {"applicant_id": int(selected_id), "history": history, "question": prompt}
            r = api_post("/chat/enablement", payload)
            if r.status_code == 200:
                answer = r.json().get("answer", "")
                history.append({"role":"assistant","content": answer})
                with st.chat_message("assistant"):
                    st.write(answer)
            else:
                err = r.json().get("detail") or "Chat error."
                history.append({"role":"assistant","content": f"Error: {err}"})
                with st.chat_message("assistant"):
                    st.error(err)
        except Exception as e:
            msg = f"Network error: {e}"
            history.append({"role":"assistant","content": msg})
            with st.chat_message("assistant"):
                st.error(msg)

    # Persist
    st.session_state["chat_history"][str(selected_id)] = history

# =========================
# Router
# =========================
if st.session_state["page"] == "login":
    page_login()
elif st.session_state["page"] == "main":
    page_main()
elif st.session_state["page"] == "applicants":
    page_applicants()
elif st.session_state["page"] == "records":
    page_records()
elif st.session_state["page"] == "chat":
    page_chat()
else:
    st.session_state["page"] = "login"
    st.rerun()

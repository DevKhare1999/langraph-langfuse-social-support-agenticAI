import os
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
    return requests.post(url, headers=headers, data=json.dumps(payload), timeout=30000)

def api_get(path: str, auth: bool = True) -> requests.Response:
    url = f"{API_BASE_URL}{path}"
    headers = {}
    if auth:
        headers.update(_auth_headers())
    return requests.get(url, headers=headers, timeout=30000)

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

    with st.expander("➕ Add Applicant", expanded=True):
        with st.form("create_applicant"):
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

            submitted = st.form_submit_button("Create Applicant")
            if submitted:
                payload = {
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
                }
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

    st.markdown("---")
    st.subheader("📋 Existing Applicants")
    try:
        r = api_get("/applicants")
        if r.status_code == 200:
            data = r.json()["applicants"]
            if not data:
                st.info("No applicants yet. Add one above.")
                return

            id_to_row = {row["id"]: row for row in data}
            ids = [row["id"] for row in data]
            default_index = 0
            if st.session_state["selected_applicant_id"] in id_to_row:
                default_index = ids.index(st.session_state["selected_applicant_id"])

            selected_id = st.selectbox("Select Applicant", ids, index=default_index)
            st.session_state["selected_applicant_id"] = selected_id

            row = id_to_row[selected_id]
            st.json(row)
        else:
            st.error(r.json().get("detail") or "Failed to fetch applicants.")
    except Exception as e:
        st.error(f"Network error: {e}")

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
        selected_id = st.selectbox("Select Applicant", ids, index=default_index)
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
            payload = {
                "applicant_id": int(selected_id),
                "force_recompute": bool(refresh),
                "system_ctx": system_ctx,
            }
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
        selected_id = st.selectbox("Select Applicant", ids, index=default_index)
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

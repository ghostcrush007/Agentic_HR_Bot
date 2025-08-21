# app.py
import streamlit as st
import sqlite3
from pathlib import Path
from langchain_groq import ChatGroq
from langchain.prompts import ChatPromptTemplate
from dotenv import load_dotenv
from hr_policy_search import search_hr_policy
from classify_employee_intent import classify_employee_intent
from employee_task_perform import (
    show_employee_details, 
    show_leave_balance, 
    show_wfh_balance, 
    apply_leave, 
    apply_wfh, 
    show_applied_leaves,
    show_applied_wfh)
from extract_dates_from_user_query import extract_leave_dates
from langfuse import get_client
from classify_user_query import classify_query
from responsible_ai import (
    guard_check_pre_query,
    rag_answer_guard,
    redact_pii_regex,
    redact_with_presidio
)
from llm_judges_for_evaluation import (
    llm_judge_employee_action,
    llm_judge_hr_answer
)


load_dotenv()
lf_client = get_client()

DB_PATH = "employee_data.db"

st.set_page_config(page_title="Agentic HR Login", page_icon="🔐", initial_sidebar_state="collapsed")

# ---- DB helpers ----
def get_conn():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn

def verify_user(emp_id: str, password: str):
    with get_conn() as conn:
        cur = conn.execute(
            "SELECT id, name, email, designation, manager_name FROM employees WHERE id=? AND password=?",
            (emp_id, password),
        )
        row = cur.fetchone()
        return dict(row) if row else None

# ---- State ----
if "logged_in" not in st.session_state:
    st.session_state.logged_in = False
if "user" not in st.session_state:
    st.session_state.user = None

# ---- UI ----
def login_view():
    st.title("🔐 Employee Login")
    if not Path(DB_PATH).exists():
        st.warning("Database not found. Run init_db.py once to create employee_data.db")

    with st.form("login_form", clear_on_submit=False):
        emp_id = st.text_input("Employee ID")
        password = st.text_input("Password", type="password")
        submitted = st.form_submit_button("Login")

    if submitted:
        user = verify_user(emp_id.strip(), password)
        if user:
            st.session_state.logged_in = True
            st.session_state.user = user
            st.rerun()
        else:
            st.error("❌ Invalid Employee ID or Password")


def main_view():
    st.title("🏢 Agentic HR Assistant")
    u = st.session_state.user
    st.caption(f"Logged in as: **{u['id']}** · {u['name']} · {u['designation']}")
    st.markdown("### ✍ Ask me anything")
    query = st.text_area("Write your query here", placeholder="e.g. Show my leave balance or What is the maternity leave policy?")
    
    if st.button("Submit"):
        st.success(f"✅ You asked: **{query}**")
        if query.strip():
            # --- Responsible AI Guard: Pre-query ---
            allowed, msg = guard_check_pre_query(query, st.session_state.user)
            if not allowed:
                st.error(msg)
                return
            with st.spinner("Classifying intent..."):
                intent = classify_query(query)
            st.info(f"🔍 Detected Intent: **{intent}**")

            if intent == "EMPLOYEE_DETAILS":
                st.success("➡ Routed to Employee Details handler.")
                emp_intent = classify_employee_intent(query)

                if emp_intent == "SHOW_EMPLOYEE_DETAILS":
                    details = show_employee_details(u['id'])
                    st.write(details)

                elif emp_intent == "SHOW_LEAVE_BALANCE":
                    details = show_leave_balance(u['id'])
                    st.write(details)

                elif emp_intent == "SHOW_WFH_BALANCE":
                    details = show_wfh_balance(u['id'])
                    st.write(details)
                elif emp_intent == "SHOW_APPLIED_LEAVES":
                     details = show_applied_leaves(u['id'])
                     st.write(details)

                elif emp_intent == "SHOW_APPLIED_WFH":
                    details = show_applied_wfh(u['id'])
                    st.write(details)

                elif emp_intent == "APPLY_LEAVE":
                    # --- Responsible AI Guard: Date check ---
                    #ok, msg, start_d, end_d = guard_check_dates_for_action(query, "leave")
                    #if not ok:
                     #   st.error(msg)
                      #  return
                    result = apply_leave(u['id'], *extract_leave_dates(query))
                     # 👉 Log employee action as an event
                    with lf_client.start_as_current_span(
                        name="apply_leave",
                        input={"user_id": u['id'], "query": query}
                    ) as span:
                        span.update(output={"result": result})
                        span.score(
                            name="apply_leave_success",
                            value=1 if "success" in result.lower() else 0,
                            data_type="BOOLEAN"
                        )
                         # 👉 LLM-as-Judge evaluation
                        judge_result = llm_judge_employee_action(query, "APPLY_LEAVE", result)
                        span.update(output={"judge_result": judge_result})
                        span.score(
                            name="apply_leave_quality",
                            value=1 if judge_result == "SUCCESS" else 0,
                            data_type="BOOLEAN"
                        )
                    st.success(result)

                elif emp_intent == "APPLY_WFH":
                    #ok, msg, start_d, end_d = guard_check_dates_for_action(query, "wfh")
                    #if not ok:
                     #   st.error(msg)
                      #  return
                    result = apply_wfh(u['id'], *extract_leave_dates(query))
                     # 👉 Log employee action as an event
                    with lf_client.start_as_current_span(
                        name="apply_wfh",
                        input={"user_id": u['id'], "query": query}
                    ) as span:
                        span.update(output={"result": result})
                        span.score(
                            name="apply_wfh_success",
                            value=1 if "success" in result.lower() else 0,
                            data_type="BOOLEAN"
                        )
                         # 👉 LLM-as-Judge evaluation
                        judge_result = llm_judge_employee_action(query, "APPLY_WFH", result)
                        span.update(output={"judge_result": judge_result})
                        span.score(
                            name="apply_wfh_quality",
                            value=1 if judge_result == "SUCCESS" else 0,
                            data_type="BOOLEAN"
                        )
                    st.success(result)

            elif intent == "HR_POLICY":
                st.success("➡ Routed to HR Policy Q&A handler.")
                answer, sources = search_hr_policy(query)
                 # --- Responsible AI Guard: Answer sanity ---
                ok, msg = rag_answer_guard(answer, sources)
                if not ok:
                    st.warning(msg)
                    return

                # --- Responsible AI: PII Redaction ---
                safe_answer = redact_with_presidio(redact_pii_regex(answer))
                 # 👉 Langfuse tracing for RAG answer
                with lf_client.start_as_current_span(
                    name="HR_POLICY_response",
                    input={"query": query, "retrieved_docs": sources}
                ) as span:
                    span.update(output={"answer": safe_answer})
                    span.score(name="retrieved_k", value=len(sources), data_type="NUMERIC")
                    span.score(
                        name="has_answer",
                        value=0 if "I could not find this" in safe_answer else 1,
                        data_type="BOOLEAN"
                    )
                     # 👉 Judge answer quality
                    judge_result = llm_judge_hr_answer(query, safe_answer)
                    span.update(output={"judge_result": judge_result})
                    span.score(
                        name="hr_answer_quality",
                        value=1 if judge_result == "GOOD" else 0,
                        data_type="BOOLEAN"
                    )
                st.write("**Answer:**", safe_answer)

            else:
                st.error("⚠ Could not determine intent.")
        else:
            st.warning("Please enter a query before submitting.")

    if st.button("Logout"):
        st.session_state.logged_in = False
        st.session_state.user = None
        st.rerun()

# ---- Router ----
if st.session_state.logged_in:
    main_view()
else:
    login_view()

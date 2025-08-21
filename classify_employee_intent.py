from langchain_groq import ChatGroq
import streamlit as st
from dotenv import load_dotenv
load_dotenv()

def classify_employee_intent(query: str) -> str:
    """
    Classify employee-related queries into one of 5 categories:
    - SHOW_EMPLOYEE_DETAILS
    - SHOW_LEAVE_BALANCE
    - SHOW_WFH_BALANCE
    - APPLY_LEAVE
    - APPLY_WFH
    - SHOW_APPLIED_LEAVES  
    - SHOW_APPLIED_WFH      
    """


    llm = ChatGroq(model="llama-3.3-70b-versatile", temperature=0)

    prompt = f"""
    You are an intent classifier for employee-related queries.
    Classify the user query into exactly one of the following categories:
    - SHOW_EMPLOYEE_DETAILS  (general details about employee profile, name, designation, department, etc.)
    - SHOW_LEAVE_BALANCE     (when user asks about remaining leaves, leave count, etc.)
    - SHOW_WFH_BALANCE       (when user asks about remaining work-from-home days/balance)
    - APPLY_LEAVE            (when user requests applying a leave for today, tomorrow, or any date)
    - APPLY_WFH              (when user requests applying work-from-home for today, tomorrow, or any date)
    - SHOW_APPLIED_LEAVES   (when user asks about previously applied leaves or leave history)
    - SHOW_APPLIED_WFH      (when user asks about previously applied WFHs or WFH history)

    Respond with ONLY one of the above categories.
    Query: "{query}"
    """

    resp = llm.invoke(prompt)
    st.code(resp.content.strip())
    return resp.content.strip()

from langfuse import get_client
from langchain_groq import ChatGroq
from llm_judges_for_evaluation import llm_judge_intent
from dotenv import load_dotenv
load_dotenv()
lf_client = get_client()


def classify_query(query: str) -> str:
    llm = ChatGroq(model="llama-3.3-70b-versatile", temperature=0)
    prompt = f"""
You are an intent classifier. Your job is to classify the user query into ONE of exactly two categories:
1. EMPLOYEE_DETAILS → if the query is about the logged-in employee’s own details, balances, or actions (profile, salary, leave, WFH, etc.).
   Examples:
   - "Show my employee details"
   - "Show my leave balance"
   - "Show my WFH balance"
   - "Apply leave for tomorrow"
   - "Apply WFH for Aug 20"
   - "Show my salary details"

2. HR_POLICY → if the query is about company-wide HR rules, leave policies, WFH policies, holidays, benefits, or general HR guidelines.
   Examples:
   - "What is the company's HR policy?"
   - "Explain the maternity leave rules."
   - "What is the WFH policy?"
   - "How many holidays are allowed in a year?"



RULES:
- Always respond with ONLY one label: HR_POLICY or EMPLOYEE_DETAILS.
- Do NOT explain. Do NOT add punctuation.
- If unsure, choose the closest category (never default to HR_POLICY).

User Query: "{query}"

Answer (one word only):
"""
    resp = llm.invoke(prompt)
    intent = resp.content.strip().upper()
    # 👉 Langfuse tracing
    with lf_client.start_as_current_span(
        name="intent_classification",
        input={"query": query, "prompt": prompt}
    ) as span:
        judge_result = llm_judge_intent(query, intent)
        span.update(output={"judge_result": judge_result})
        span.update(output={"response": resp.content, "detected_intent": intent})
     # 👉 ADD EVALUATION HERE
        span.score(
            name="valid_intent",
            value=1 if intent in ["EMPLOYEE_DETAILS", "HR_POLICY"] else 0,
            data_type="BOOLEAN"
        )
    # normalize
    if "HR_POLICY" in intent:
        return "HR_POLICY"
    elif "EMPLOYEE_DETAILS" in intent:
        return "EMPLOYEE_DETAILS"
    else:
        return "UNKNOWN"
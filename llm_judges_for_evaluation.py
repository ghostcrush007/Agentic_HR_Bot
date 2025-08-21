from langchain_groq import ChatGroq
from dotenv import load_dotenv
load_dotenv()

def llm_judge_employee_action(query: str, action: str, result: str) -> str:
    """Judge if the system action result correctly fulfills the user’s request."""
    llm = ChatGroq(model="deepseek-r1-distill-llama-70b", temperature=0)

    eval_prompt = f"""
    You are an evaluator. The system performed an employee task based on a query.
    Judge if the result matches the intent of the query.

    User query: "{query}"
    Action performed: "{action}"
    System result: "{result}"

    Evaluation Rules:
    1. If the result confirms that the same ACTION (e.g., leave or WFH) was applied,
       and the DATE(s) in the result match the query → SUCCESS.
    2. If the result shows an error message, rejection, or mismatch in dates/action → FAILURE.
    3. Ignore differences in wording ("applied successfully", "request approved", etc.).
    4. Output only one word: SUCCESS or FAILURE.

    Respond with exactly one label:
    - SUCCESS → if the result fulfills the query correctly.
    - FAILURE → if the result does not fulfill the query, is irrelevant, or incorrect.
    """

    resp = llm.invoke(eval_prompt)
    return resp.content.strip().upper()


def llm_judge_hr_answer(query: str, answer: str) -> str:
    """Judge if the HR policy answer is relevant and complete."""
    llm = ChatGroq(model="llama-3.3-70b-versatile", temperature=0)

    eval_prompt = f"""
    You are an evaluator. The system answered a HR policy-related query.
    Judge if the answer is relevant, correct, and sufficiently complete.

    User query: "{query}"
    System answer: "{answer}"

    Respond with exactly one label:
    - GOOD → if the answer is relevant, correct, and reasonably complete.
    - BAD → if the answer is irrelevant, incorrect, or incomplete.
    """

    resp = llm.invoke(eval_prompt)
    return resp.content.strip().upper()

def llm_judge_intent(query: str, detected_intent: str) -> str:
    """Use LLM as judge to validate if the detected intent matches query meaning."""
    llm = ChatGroq(model="gemma2-9b-it", temperature=0)

    eval_prompt = f"""
    You are an evaluator. The system classified a user query into an intent.
    Check if the detected intent is correct based on the query.

    User query: "{query}"
    Detected intent: "{detected_intent}"

    Valid labels: CORRECT or INCORRECT.
    Rules:
    - If the intent logically matches the query → CORRECT
    - If not → INCORRECT
    - Respond with ONLY one word.
    """

    resp = llm.invoke(eval_prompt)
    return resp.content.strip().upper()
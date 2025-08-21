import json
from datetime import datetime, timedelta
from groq import Groq  # or whichever LLM client you use
from dotenv import load_dotenv
load_dotenv()
import os
apikey = os.getenv("GROQ_API_KEY")
client = Groq(api_key=apikey)

# ✅ Helper function: Clean and parse JSON safely
def safe_parse_dates(response_text: str):
    cleaned = response_text.strip().replace("```json", "").replace("```", "")
    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError:
        data = {"start_date": None, "end_date": None}
    return data

# ✅ Extract leave dates with LLM
def extract_leave_dates(user_query: str):
    today = datetime.today().date()
    tomorrow = today + timedelta(days=1)

    system_prompt = f"""
    You are a date assistant.
    Extract start_date and end_date from the user request.
    Always return a strict JSON object in this format:
    {{
      "start_date": "YYYY-MM-DD",
      "end_date": "YYYY-MM-DD"
    }}

    Rules:
    - Use ISO format (YYYY-MM-DD).
    - If the user says "today", use today's date: {today}.
    - If the user says "tomorrow", use {tomorrow}.
    - If they mention only 1 day, set start_date = end_date.
    - If no valid date is found, return:
      {{ "start_date": null, "end_date": null }}
    """

    response = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_query},
        ],
        temperature=0
    )

    # ✅ Extract model output
    model_output = response.choices[0].message.content
    dates = safe_parse_dates(model_output)

    return dates.get("start_date"), dates.get("end_date")

# ✅ Example usage
if __name__ == "__main__":
    user_query = "Apply leave for me for 3 days from september 17, 2025"
    start_date, end_date = extract_leave_dates(user_query)
    print("Leave Start:", start_date)
    print("Leave End:", end_date)

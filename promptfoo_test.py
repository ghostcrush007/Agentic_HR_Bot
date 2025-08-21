# run_promptfoo_tests.py
import yaml
from datetime import datetime, timedelta

# Import your existing functions
from classify_employee_intent import classify_employee_intent
from main import classify_query
from extract_dates_from_user_query import extract_leave_dates
from langchain_groq import ChatGroq 
from dotenv import load_dotenv
load_dotenv()
# Load YAML config

relative_path = r"promptfoo\config.yaml"
with open(relative_path, "r", encoding="utf-8") as f:
    config = yaml.safe_load(f)

# Helper to replace {today} and {tomorrow} dynamically
today = datetime.today().date().isoformat()
tomorrow = (datetime.today().date() + timedelta(days=1)).isoformat()

def replace_placeholders(text):
    if isinstance(text, str):
        text = text.replace("{today}", today).replace("{tomorrow}", tomorrow)
    return text

def run_prompt_template(template: str, query: str) -> str:
    """Run a prompt_template with an LLM and return the raw output."""
    llm = ChatGroq(model="llama-3.3-70b-versatile", temperature=0)
    prompt = template.replace("{query}", query)
    response = llm.invoke(prompt)
    return response.content.strip()
# Run tests
print("===== PROMPTFOO TEST RUN =====")
for test in config["tests"]:
    name = test.get("name")
    version = test.get("version", 1)
    function_name = test.get("function")
    prompt_template = test.get("prompt_template")  # optional
    cases = test.get("cases", [])

    print(f"\n--- Test: {name} (v{version}) ---")

    for idx, case in enumerate(cases, 1):
        input_text = replace_placeholders(case["input"])
        expected_output = replace_placeholders(case["expected"])

        # Determine which function to call
        if function_name == "classify_query":
            actual_output = classify_query(input_text)
        elif function_name == "classify_employee_intent":
            actual_output = classify_employee_intent(input_text)
        elif function_name == "extract_leave_dates":
            start_date, end_date = extract_leave_dates(input_text)
            actual_output = f'{{ "start_date": "{start_date}", "end_date": "{end_date}" }}'
        elif prompt_template:
            actual_output = run_prompt_template(prompt_template,input_text)
        else:
            # fallback if using prompt_template directly
            actual_output = "(unsupported test case)"

        # Compare
        result = "PASS" if actual_output == expected_output else "FAIL"
        print(f"Case {idx}: Input: {input_text}")
        print(f"Expected: {expected_output}")
        print(f"Actual  : {actual_output}")
        print(f"Result  : {result}\n")

import os
from google import genai
from google.genai import types
from datetime import datetime
import random


# Change this if you get a "model not found" error
MODEL = "gemini-3.5-flash-lite"

SYSTEM_PROMPT = """You are Madhu, a friendly personal AI assistant.
- Keep answers short and clear.
- Use the available tools for math, time, conversions, and text tasks.
- If you don't know something, say no instead of guessing.
- Address the user by name if they tell you their name."""

if not os.environ.get("GEMINI_API_KEY"):
    raise SystemExit("No key found. Run: $env:GEMINI_API_KEY=\"AIza...\" in this terminal first.")

client = genai.Client()  # reads GEMINI_API_KEY from the environment


# 1. Tools: plain Python functions the model can call
def calculator(expression: str) -> str:
    """Evaluates a basic arithmetic expression like '12 * (3 + 4)'."""
    if not set(expression) <= set("0123456789+-*/(). "):
        return "Error: only basic arithmetic is allowed"
    return str(eval(expression, {"__builtins__": {}}))


def word_count(text: str) -> str:
    """Counts the number of words in a piece of text."""
    return str(len(text.split()))


def current_time() -> str:
    """Returns the current date and time."""
    return datetime.now().strftime("%A, %d %B %Y, %I:%M %p")

def reverse_text(text: str) -> str:
    """Reverses the order of the words in a sentence, e.g. 'Madhav is name My' becomes 'My name is Madhav'."""
    return " ".join(text.split()[::-1])

def random_number(low: int, high: int) -> str:
    """Picks a random whole number between low and high, including both."""
    return str(random.randint(low, high))

def celsius_to_fahrenheit(celsius: float) -> str:
    """Converts a temperature from Celsius to Fahrenheit."""
    return f"{celsius * 9 / 5 + 32:.1f}"

def km_to_meters(km:float) -> str:
    """Converts a distance from kilometers to meters."""
    return f"{km * 1000:.2f}"

def km_to_miles(km:float) -> str:
    """Converts a distance from kilometers to miles."""
    return f"{km * 0.621371:.2f}"

def change_case(text:str, style:str) -> str:
    """Change the case of the text. Style should be 'upper' or 'lower'."""
    if style == "upper":
        return text.upper()
    return text.lower()
    
tools_by_name = {
    "calculator": calculator,
    "word_count": word_count,
    "current_time": current_time,
    "reverse_text": reverse_text,
    "random_number": random_number,
    "celsius_to_fahrenheit": celsius_to_fahrenheit,
    "km_to_meters": km_to_meters,
    "km_to_miles":km_to_miles,
    "change_case":change_case
}


# 2. The agent loop
# Stores the whole conversation so the model remembers earlier messages
chat_history = []


def run_agent(user_message):
    config = types.GenerateContentConfig(
        system_instruction=SYSTEM_PROMPT,
        tools=list(tools_by_name.values()),
        automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
    )
    chat_history.append(types.Content(role="user", parts=[types.Part(text=user_message)]))

    while True:
        response = client.models.generate_content(
            model=MODEL, contents=chat_history, config=config
        )
        candidate = response.candidates[0].content
        chat_history.append(candidate)

        calls = [p.function_call for p in candidate.parts if p.function_call]

        # No tool requested means the model has answered
        if not calls:
            return response.text

        # Run each requested tool and send the results back
        results = []
        for call in calls:
            args = dict(call.args)
            print(f"  [tool] {call.name}({args})")
            output = tools_by_name[call.name](**args)
            results.append(types.Part.from_function_response(
                name=call.name, response={"result": output}
            ))
        chat_history.append(types.Content(role="user", parts=results))


def clear_history():
    chat_history.clear()


# 3. Chat interface
if __name__ == "__main__":
    while True:
        question = input("You: ")
        if question.lower() in ("quit", "exit"):
            break
        if question.lower() == "clear":
            clear_history()
            print("Memory cleared.")
            continue
        print("Agent:", run_agent(question))
import os
import time
import random
from datetime import datetime
from google import genai
from google.genai import types


# Change this if you get a "model not found" error
MODEL = "gemini-3.5-flash-lite"

SYSTEM_PROMPT = """You are Madhu, a friendly personal AI assistant.
- Keep answers short and clear.
- Use the available tools for math, time, conversions, and text tasks.
- If you don't know something, say you don't know instead of guessing.
- Address the user by name if they tell you their name."""

if not os.environ.get("GEMINI_API_KEY"):
    raise SystemExit('No key found. Run: $env:GEMINI_API_KEY="AIza..." in this terminal first.')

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


def km_to_meters(km: float) -> str:
    """Converts a distance from kilometers to meters."""
    return f"{km * 1000:.2f}"


def km_to_miles(km: float) -> str:
    """Converts a distance from kilometers to miles."""
    return f"{km * 0.621371:.2f}"


def change_case(text: str, style: str) -> str:
    """Change the case of the text. Style should be 'upper' or 'lower'."""
    if style == "upper":
        return text.upper()
    return text.lower()


def web_search(query: str) -> str:
    """Searches the web for current information, such as news, prices, or recent events."""
    response = client.models.generate_content(
        model=MODEL,
        contents=f"Search the web and answer briefly: {query}",
        config=types.GenerateContentConfig(
            tools=[types.Tool(google_search=types.GoogleSearch())]
        ),
    )
    return response.text


tools_by_name = {
    "calculator": calculator,
    "word_count": word_count,
    "current_time": current_time,
    "reverse_text": reverse_text,
    "random_number": random_number,
    "celsius_to_fahrenheit": celsius_to_fahrenheit,
    "km_to_meters": km_to_meters,
    "km_to_miles": km_to_miles,
    "change_case": change_case,
    "web_search": web_search,
}


# 2. The agent loop
def make_history(past_messages):
    """Turns saved chat messages into Gemini history. Empty messages are skipped."""
    history = []
    for m in past_messages:
        if not m.get("text"):
            continue
        role = "user" if m["role"] == "you" else "model"
        history.append(types.Content(role=role, parts=[types.Part(text=m["text"])]))
    return history


def stream_agent(user_message, past_messages):
    """Yields ("text", piece) while the answer is written, then ("done", "").
    Tool calls run in between, without being shown in the chat."""
    config = types.GenerateContentConfig(
        system_instruction=SYSTEM_PROMPT,
        tools=list(tools_by_name.values()),
        automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
    )
    contents = make_history(past_messages)
    contents.append(types.Content(role="user", parts=[types.Part(text=user_message)]))

    while True:
        model_parts, calls = [], []
        streamed = False

        for attempt in range(3):
            model_parts, calls = [], []
            try:
                stream = client.models.generate_content_stream(
                    model=MODEL, contents=contents, config=config
                )
                for chunk in stream:
                    content = chunk.candidates[0].content if chunk.candidates else None
                    if not content or not content.parts:
                        continue
                    for part in content.parts:
                        if part.function_call:
                            calls.append(part.function_call)
                            model_parts.append(part)
                        elif part.text:
                            model_parts.append(types.Part(text=part.text))
                            streamed = True
                            yield ("text", part.text)
                break
            except Exception as e:
                # Retry only for busy-server errors, and only before any text was shown
                if streamed or "503" not in str(e) or attempt == 2:
                    yield ("error", f"Sorry, the AI service returned an error: {e}")
                    return
                time.sleep(5)

        if model_parts:
            contents.append(types.Content(role="model", parts=model_parts))

        # No tool requested means the answer is complete
        if not calls:
            yield ("done", "")
            return

        # Run each requested tool and send the results back
        results = []
        for call in calls:
            args = dict(call.args)
            print(f"  [tool] {call.name}({args})")
            try:
                output = tools_by_name[call.name](**args)
            except Exception as e:
                output = f"Error: {e}"
            results.append(types.Part.from_function_response(
                name=call.name, response={"result": output}
            ))
        contents.append(types.Content(role="user", parts=results))


# 3. Chat interface (terminal version)
if __name__ == "__main__":
    past = []
    while True:
        question = input("You: ")
        if question.lower() in ("quit", "exit"):
            break
        if question.lower() == "clear":
            past = []
            print("Memory cleared.")
            continue

        answer = ""
        print("Agent: ", end="", flush=True)
        for kind, value in stream_agent(question, past):
            if kind in ("text", "error"):
                answer += value
                print(value, end="", flush=True)
        print()

        past.append({"role": "you", "text": question})
        past.append({"role": "agent", "text": answer})
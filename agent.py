import base64
import os
import time
import random
from datetime import datetime
from google import genai
from google.genai import types
from pymongo import MongoClient


# Change this if you get a "model not found" error
MODEL = "gemini-3.5-flash-lite"

SYSTEM_PROMPT = """You are Madhu, a friendly personal AI assistant.
- Keep answers short and clear.
- Use the available tools for math, time, conversions, and text tasks.
- Use the note and reminder tools when the user asks to save, list, or remember something.
- When the user attaches a file or image, answer questions about its content.
- If you don't know something, say you don't know instead of guessing.
- Address the user by name if they tell you their name."""

if not os.environ.get("GEMINI_API_KEY"):
    raise SystemExit('No key found. Run: $env:GEMINI_API_KEY="AIza..." in this terminal first.')

client = genai.Client()  # reads GEMINI_API_KEY from the environment

# Notes and reminders are stored in the same MongoDB database as the chats
MONGO_URI = os.environ.get("MONGODB_URI", "mongodb://localhost:27017")
db = MongoClient(MONGO_URI)["madhu_ai"]
notes_collection = db["notes"]
reminders_collection = db["reminders"]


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


def save_note(text: str) -> str:
    """Saves a note for the user so it can be found later. Use this when the user asks to save, note down, or remember something."""
    notes_collection.insert_one({"text": text, "created": datetime.now()})
    return f"Saved note: {text}"


def list_notes() -> str:
    """Lists the user's most recent saved notes, newest first."""
    notes = list(notes_collection.find().sort("created", -1).limit(10))
    if not notes:
        return "No notes saved yet."
    return "\n".join(
        f"{i}. {n['text']} ({n['created']:%d %b %Y, %I:%M %p})"
        for i, n in enumerate(notes, 1)
    )


def add_reminder(text: str, due: str) -> str:
    """Saves a reminder. The due value must be a date and time in the format YYYY-MM-DD HH:MM, like 2026-12-20 18:00."""
    try:
        due_time = datetime.strptime(due.strip(), "%Y-%m-%d %H:%M")
    except ValueError:
        return "Error: due must look like 2026-12-20 18:00"
    reminders_collection.insert_one({"text": text, "due": due_time, "done": False})
    return f"Reminder set for {due_time:%d %b %Y, %I:%M %p}: {text}"


def list_reminders() -> str:
    """Lists the user's saved reminders in time order, marking each as overdue or upcoming."""
    items = list(reminders_collection.find({"done": False}).sort("due", 1))
    if not items:
        return "No reminders saved."
    now = datetime.now()
    lines = []
    for r in items:
        status = "overdue" if r["due"] <= now else "upcoming"
        lines.append(f"- {r['text']} at {r['due']:%d %b %Y, %I:%M %p} ({status})")
    return "\n".join(lines)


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
    "save_note": save_note,
    "list_notes": list_notes,
    "add_reminder": add_reminder,
    "list_reminders": list_reminders,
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


def stream_agent(user_message, past_messages, files=None, images=None):
    """Yields ("text", piece) while the answer is written, then ("done", "").
    files: text files saved in this chat, so follow-up questions still see them.
    images: images attached to this message only, given as base64 data."""
    config = types.GenerateContentConfig(
        system_instruction=SYSTEM_PROMPT,
        tools=list(tools_by_name.values()),
        automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
    )
    contents = make_history(past_messages)

    parts = []
    if files:
        block = "\n\n".join(f"File '{f['name']}':\n{f['text']}" for f in files)
        parts.append(types.Part(text="The user attached these files earlier in this chat:\n\n" + block))
    for img in images or []:
        parts.append(types.Part.from_bytes(
            data=base64.b64decode(img["data"]), mime_type=img["mime"]
        ))
    parts.append(types.Part(text=user_message))
    contents.append(types.Content(role="user", parts=parts))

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
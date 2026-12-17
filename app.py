import os
from flask import Flask, request, jsonify
from agent import run_agent

app = Flask(__name__)

PAGE = """
<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>My AI Agent</title>
    <style>
    body {
      font-family: system-ui, -apple-system, "Segoe UI", sans-serif;
      background: #eef1f7;
      color: #1f2937;
      max-width: 640px;
      margin: 40px auto;
      padding: 0 16px;
    }
    h2 {
      background: linear-gradient(135deg, #6366f1, #8b5cf6);
      color: #fff;
      margin: 0;
      padding: 16px 20px;
      border-radius: 14px 14px 0 0;
    }
    #chat {
      background: #fff;
      min-height: 320px;
      max-height: 60vh;
      overflow-y: auto;
      padding: 16px;
      white-space: pre-wrap;
    }
    .you, .agent {
      width: fit-content;
      max-width: 80%;
      padding: 10px 14px;
      border-radius: 14px;
      margin: 8px 0;
      line-height: 1.4;
    }
    .you {
      background: #6366f1;
      color: #fff;
      margin-left: auto;
      border-bottom-right-radius: 4px;
    }
    .agent {
      background: #f1f3f8;
      color: #1f2937;
      border-bottom-left-radius: 4px;
    }
    form {
      display: flex;
      gap: 8px;
      padding: 12px;
      background: #fff;
      border-radius: 0 0 14px 14px;
      box-shadow: 0 10px 30px rgba(0, 0, 0, 0.08);
      border-top: 1px solid #e5e7eb;
    }
    input {
      flex: 1;
      padding: 10px 14px;
      font-size: 16px;
      border: 1px solid #d1d5db;
      border-radius: 10px;
      outline: none;
    }
    input:focus {
      border-color: #6366f1;
      box-shadow: 0 0 0 3px rgba(99, 102, 241, 0.2);
    }
    button {
      padding: 10px 18px;
      font-size: 16px;
      background: #6366f1;
      color: #fff;
      border: none;
      border-radius: 10px;
      cursor: pointer;
    }
    button:hover {
      background: #4f46e5;
    }
  </style>

</head>
<body>
  <h2>My Personal AI Agent</h2>
  <div id="chat"></div>
  <form id="form">
    <input id="question" placeholder="Ask something..." autocomplete="off" required>
    <button type="submit">Send</button>
  </form>
  <script>
    const chat = document.getElementById("chat");
    document.getElementById("form").addEventListener("submit", async (e) => {
      e.preventDefault();
      const input = document.getElementById("question");
      const question = input.value;
      input.value = "";
      chat.innerHTML += '<div class="you"><b>You:</b> ' + question + '</div>';
      chat.innerHTML += '<div class="agent" id="pending"><i>thinking...</i></div>';
      const res = await fetch("/ask", {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify({question})
      });
      const data = await res.json();
      document.getElementById("pending").innerHTML = "<b>Agent:</b> " + data.answer;
    });
  </script>
</body>
</html>
"""

@app.route("/")
def home():
    return PAGE

@app.route("/ask", methods=["POST"])
def ask():
    question = request.get_json().get("question", "")
    answer = run_agent(question)
    return jsonify({"answer": answer})

if __name__ == "__main__":
    app.run(debug=True)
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
    body { font-family: system-ui, sans-serif; max-width: 600px; margin: 40px auto; padding: 0 16px; }
    #chat { border: 1px solid #ccc; border-radius: 8px; padding: 12px; min-height: 300px; white-space: pre-wrap; }
    .you { color: #1a56db; margin: 8px 0; }
    .agent { color: #111; margin: 8px 0; }
    form { display: flex; gap: 8px; margin-top: 12px; }
    input { flex: 1; padding: 10px; font-size: 16px; }
    button { padding: 10px 16px; font-size: 16px; }
  </style>
</head>
<body>
  <h2>My AI Agent</h2>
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
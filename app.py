import os
from flask import Flask, request, jsonify
from agent import run_agent, clear_history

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
      font-family: system-ui, sans-serif;
      background: #0f172a;
      color: #e2e8f0;
      max-width: 640px;
      margin: 40px auto;
      padding: 0 16px;
    }
    h2 {
      color: #38bdf8;
      margin-bottom: 12px;
    }
    #chat {
      background: #1e293b;
      border: 1px solid #334155;
      border-radius: 16px;
      min-height: 320px;
      max-height: 60vh;
      overflow-y: auto;
      padding: 16px;
      box-shadow: inset 0 2px 8px rgba(0, 0, 0, 0.3);
    }
    #chat:empty::before {
      content: "Ask me to do some math, count words, or convert units...";
      display: block;
      text-align: center;
      color: #64748b;
      margin-top: 40%;
    }

    .you, .agent {
      width: fit-content;
      max-width: 80%;
      padding: 10px 14px;
      margin: 8px 0;
      border-radius: 14px;
      line-height: 1.5;
      white-space: pre-wrap;
    }
    .you {
      margin-left: auto;
      background: #0ea5e9;
      color: #fff;
      border-bottom-right-radius: 4px;
    }
    .agent {
      margin-right: auto;
      background: #334155;
      color: #e2e8f0;
      border-bottom-left-radius: 4px;
    }

    form { display: flex; gap: 8px; margin-top: 12px; }
    input {
      flex: 1;
      padding: 10px;
      font-size: 16px;
      background: #1e293b;
      color: #e2e8f0;
      border: 1px solid #334155;
      border-radius: 8px;
    }
    button {
      padding: 10px 18px;
      font-size: 16px;
      background: #0ea5e9;
      color: #fff;
      border: none;
      border-radius: 8px;
      cursor: pointer;
    }
    button:hover { background: #0284c7; }
    #clock {
      color: #94a3b8;
      font-size: 14px;
      margin: 6px 0 12px;
    }
  </style>

</head>
<body>
  <h2>My Personal AI Agent</h2>
  <div id="clock"></div>
  <div id="chat"></div>
    <form id="form">
    <input id="question" placeholder="Ask something..." autocomplete="off" required>
    <button type="submit">Send</button>
    <button type="button" id="reset">New chat</button>
  </form>

    <script>
    const chat = document.getElementById("chat");

        function updateClock() {
      const now = new Date();
      document.getElementById("clock").textContent =
        now.toLocaleString("en-IN", {
          weekday: "long", day: "numeric", month: "long", year: "numeric",
          hour: "2-digit", minute: "2-digit", second: "2-digit"
        });
    }
    updateClock();
    setInterval(updateClock, 1000);

    document.getElementById("form").addEventListener("submit", async (e) => {
      e.preventDefault();
      const input = document.getElementById("question");
      const question = input.value.trim();
      if (!question) return;
      input.value = "";

      // Show the user's question
      const you = document.createElement("div");
      you.className = "you";
      you.innerHTML = "<b>You:</b> ";
      you.append(question);
      chat.appendChild(you);

      // Show a placeholder for this question's answer
      const agent = document.createElement("div");
      agent.className = "agent";
      agent.innerHTML = "<i>thinking...</i>";
      chat.appendChild(agent);
      chat.scrollTop = chat.scrollHeight;

      try {
        const res = await fetch("/ask", {
          method: "POST",
          headers: {"Content-Type": "application/json"},
          body: JSON.stringify({question})
        });
        const data = await res.json();
        agent.innerHTML = "<b>Madhu:</b> ";
        agent.append(data.answer);
      } catch (err) {
        agent.textContent = "Error: could not get an answer. Check the terminal.";
      }
      chat.scrollTop = chat.scrollHeight;
    });

        document.getElementById("reset").addEventListener("click", async () => {
      await fetch("/reset", {method: "POST"});
      chat.innerHTML = "";
    });

        document.getElementById("reset").addEventListener("click", async () => {
      await fetch("/reset", {method: "POST"});
      chat.innerHTML = "";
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

@app.route("/reset", methods=["POST"])
def reset():
    clear_history()
    return jsonify({"ok": True})

if __name__ == "__main__":
    app.run(debug=True)
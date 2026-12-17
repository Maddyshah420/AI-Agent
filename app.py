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
  <title>Madhu AI</title>
  <style>
    * { box-sizing: border-box; }
    body {
      margin: 0;
      height: 100vh;
      display: flex;
      font-family: system-ui, -apple-system, "Segoe UI", sans-serif;
      background: #212121;
      color: #ececec;
    }
    /* Sidebar */
    #sidebar {
      width: 260px;
      background: #171717;
      padding: 12px;
      display: flex;
      flex-direction: column;
      gap: 8px;
    }
    #sidebar .brand { font-weight: 600; padding: 8px 10px; }
    #newChat {
      background: transparent;
      color: #ececec;
      border: 1px solid #3a3a3a;
      border-radius: 8px;
      padding: 10px;
      text-align: left;
      cursor: pointer;
      font-size: 14px;
    }
    #newChat:hover { background: #2a2a2a; }
    #sidebar .label { color: #8e8e8e; font-size: 12px; padding: 12px 10px 4px; }
    #clock { color: #8e8e8e; font-size: 12px; padding: 0 10px; }

    /* Main area */
    #main {
      flex: 1;
      display: flex;
      flex-direction: column;
      min-width: 0;
    }
    #chat {
      flex: 1;
      overflow-y: auto;
      padding: 24px 0;
    }
    #chat .inner {
      max-width: 768px;
      margin: 0 auto;
      padding: 0 16px;
    }
    #welcome {
      text-align: center;
      margin-top: 22vh;
      font-size: 28px;
      font-weight: 500;
    }
    .you, .agent {
      margin: 18px 0;
      line-height: 1.6;
      white-space: pre-wrap;
    }
    .you {
      background: #2f2f2f;
      border-radius: 18px;
      padding: 10px 16px;
      width: fit-content;
      max-width: 85%;
      margin-left: auto;
    }
    .agent { padding: 0 4px; }

    /* Input bar */
    #inputArea {
      padding: 12px 16px 20px;
    }
    #form {
      max-width: 768px;
      margin: 0 auto;
      display: flex;
      align-items: center;
      gap: 8px;
      background: #2f2f2f;
      border-radius: 28px;
      padding: 8px 8px 8px 18px;
    }
    #question {
      flex: 1;
      background: transparent;
      border: none;
      outline: none;
      color: #ececec;
      font-size: 16px;
      padding: 8px 0;
    }
    #question::placeholder { color: #8e8e8e; }
    #form button {
      border: none;
      border-radius: 20px;
      padding: 8px 16px;
      font-size: 14px;
      cursor: pointer;
      color: #212121;
      background: #ececec;
    }
    #form button:hover { background: #ffffff; }
    #reset {
      background: transparent !important;
      color: #ececec !important;
      border: 1px solid #555 !important;
    }
  </style>
</head>
<body>
  <div id="sidebar">
    <div class="brand">Madhu AI</div>
    <button id="newChat">+ New chat</button>
    <div class="label">Today</div>
    <div id="clock"></div>
  </div>

  <div id="main">
    <div id="chat">
      <div class="inner">
        <div id="welcome">What's on your mind today?</div>
      </div>
    </div>
    <div id="inputArea">
      <form id="form">
        <input id="question" placeholder="Ask Madhu..." autocomplete="off" required>
        <button type="submit">Send</button>
        <button type="button" id="reset">New chat</button>
      </form>
    </div>
  </div>

  <script>
    const chat = document.getElementById("chat");
    const inner = chat.querySelector(".inner");
    const welcome = document.getElementById("welcome");

    function updateClock() {
      const now = new Date();
      document.getElementById("clock").textContent =
        now.toLocaleString("en-IN", {
          weekday: "long", day: "numeric", month: "long", year: "numeric",
          hour: "2-digit", minute: "2-digit"
        });
    }
    updateClock();
    setInterval(updateClock, 1000);

    function startNewChat() {
      inner.innerHTML = "";
      inner.appendChild(welcome);
    }

    document.getElementById("form").addEventListener("submit", async (e) => {
      e.preventDefault();
      const input = document.getElementById("question");
      const question = input.value.trim();
      if (!question) return;
      input.value = "";

      if (welcome.parentNode) welcome.remove();

      const you = document.createElement("div");
      you.className = "you";
      you.append(question);
      inner.appendChild(you);

      const agent = document.createElement("div");
      agent.className = "agent";
      agent.innerHTML = "<i>Thinking...</i>";
      inner.appendChild(agent);
      chat.scrollTop = chat.scrollHeight;

      try {
        const res = await fetch("/ask", {
          method: "POST",
          headers: {"Content-Type": "application/json"},
          body: JSON.stringify({question})
        });
        const data = await res.json();
        agent.textContent = data.answer;
      } catch (err) {
        agent.textContent = "Error: could not get an answer. Check the terminal.";
      }
      chat.scrollTop = chat.scrollHeight;
    });

    async function resetChat() {
      await fetch("/reset", {method: "POST"});
      startNewChat();
    }
    document.getElementById("reset").addEventListener("click", resetChat);
    document.getElementById("newChat").addEventListener("click", resetChat);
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
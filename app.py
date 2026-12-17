import json
import os
import time
import uuid
from flask import Flask, request, jsonify
from agent import run_agent, clear_history

app = Flask(__name__)

CHATS_FILE = "chats.json"


def load_chats():
    if os.path.exists(CHATS_FILE):
        with open(CHATS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


def save_chats(data):
    with open(CHATS_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


# All saved conversations: {chat_id: {"title", "messages", "updated"}}
chats = load_chats()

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
    #recents {
      flex: 1;
      overflow-y: auto;
      display: flex;
      flex-direction: column;
      gap: 2px;
    }
    .recent {
      background: transparent;
      border: none;
      color: #ececec;
      text-align: left;
      padding: 8px 10px;
      border-radius: 8px;
      cursor: pointer;
      font-size: 14px;
      width: 100%;
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }
    .recent:hover { background: #2a2a2a; }
    .recent.active { background: #2f2f2f; }
    #clock { color: #8e8e8e; font-size: 12px; padding: 0 10px; }

    #main { flex: 1; display: flex; flex-direction: column; min-width: 0; }
    #chat { flex: 1; overflow-y: auto; padding: 24px 0; }
    #chat .inner { max-width: 768px; margin: 0 auto; padding: 0 16px; }
    #welcome { text-align: center; margin-top: 22vh; font-size: 28px; font-weight: 500; }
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

    #inputArea { padding: 12px 16px 20px; }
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
  </style>
</head>
<body>
  <div id="sidebar">
    <div class="brand">Madhu AI</div>
    <button id="newChat">+ New chat</button>
    <div class="label">Recents</div>
    <div id="recents"></div>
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
      </form>
    </div>
  </div>

  <script>
    const chatBox = document.getElementById("chat");
    const inner = chatBox.querySelector(".inner");
    let currentChatId = null;
    const WELCOME = `<div id="welcome">What's on your mind today?</div>`;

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

    function scrollDown() {
      chatBox.scrollTop = chatBox.scrollHeight;
    }

    function addMessage(role, text) {
      const div = document.createElement("div");
      div.className = role;
      div.textContent = text;
      inner.appendChild(div);
      return div;
    }

    function showWelcome() {
      inner.innerHTML = WELCOME;
    }

    async function loadChatList() {
      const res = await fetch("/chats");
      const list = await res.json();
      const box = document.getElementById("recents");
      box.innerHTML = "";
      list.forEach(c => {
        const btn = document.createElement("button");
        btn.className = "recent" + (c.id === currentChatId ? " active" : "");
        btn.textContent = c.title;
        btn.onclick = () => openChat(c.id);
        box.appendChild(btn);
      });
    }

    async function openChat(id) {
      const res = await fetch("/chats/" + id);
      const data = await res.json();
      currentChatId = id;
      inner.innerHTML = "";
      if (data.messages.length === 0) showWelcome();
      data.messages.forEach(m => addMessage(m.role, m.text));
      scrollDown();
      loadChatList();
    }

    async function newChat() {
      await fetch("/reset", {method: "POST"});
      currentChatId = null;
      showWelcome();
      loadChatList();
    }

    document.getElementById("newChat").addEventListener("click", newChat);

    document.getElementById("form").addEventListener("submit", async (e) => {
      e.preventDefault();
      const input = document.getElementById("question");
      const question = input.value.trim();
      if (!question) return;
      input.value = "";

      const welcome = document.getElementById("welcome");
      if (welcome) welcome.remove();

      addMessage("you", question);
      const agent = addMessage("agent", "Thinking...");
      scrollDown();

      try {
        const res = await fetch("/ask", {
          method: "POST",
          headers: {"Content-Type": "application/json"},
          body: JSON.stringify({question, chat_id: currentChatId})
        });
        const data = await res.json();
        agent.textContent = data.answer;
        currentChatId = data.chat_id;
      } catch (err) {
        agent.textContent = "Error: could not get an answer. Check the terminal.";
      }
      scrollDown();
      loadChatList();
    });

    loadChatList();
  </script>
</body>
</html>
"""


@app.route("/")
def home():
    return PAGE


@app.route("/chats")
def list_chats():
    items = sorted(chats.items(), key=lambda kv: kv[1]["updated"], reverse=True)
    return jsonify([{"id": cid, "title": c["title"]} for cid, c in items])


@app.route("/chats/<chat_id>")
def get_chat(chat_id):
    chat = chats.get(chat_id)
    return jsonify({"messages": chat["messages"] if chat else []})


@app.route("/ask", methods=["POST"])
def ask():
    data = request.get_json()
    question = data.get("question", "").strip()
    chat_id = data.get("chat_id")

    if not question:
        return jsonify({"answer": "Please type a question.", "chat_id": chat_id})

    if chat_id not in chats:
        chat_id = uuid.uuid4().hex
        chats[chat_id] = {"title": question[:40], "messages": [], "updated": time.time()}

    answer = run_agent(question)

    chats[chat_id]["messages"].append({"role": "you", "text": question})
    chats[chat_id]["messages"].append({"role": "agent", "text": answer})
    chats[chat_id]["updated"] = time.time()
    save_chats(chats)

    return jsonify({"answer": answer, "chat_id": chat_id})


@app.route("/reset", methods=["POST"])
def reset():
    clear_history()
    return jsonify({"ok": True})


if __name__ == "__main__":
    app.run(debug=True)
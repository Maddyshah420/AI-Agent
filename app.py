import os
import time
import uuid
from flask import Flask, request, jsonify
from pymongo import MongoClient
from agent import run_agent, clear_history

app = Flask(__name__)

MONGO_URI = os.environ.get("MONGODB_URI", "mongodb://localhost:27017")
mongo = MongoClient(MONGO_URI)
chat_collection = mongo["madhu_ai"]["chats"]

PAGE = """
<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Madhu AI</title>

    <style>
    :root {
      --bg: #0b0b10;
      --panel: #111118;
      --line: #1f1f2b;
      --text: #e5e5ea;
      --muted: #7c7c8c;
      --accent: #22d3ee;
      --accent-soft: rgba(139, 92, 246, 0.14);
      --hover: #1a1a24;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      height: 100vh;
      display: flex;
      font-family: "Inter", system-ui, -apple-system, "Segoe UI", sans-serif;
      background: var(--bg);
      color: var(--text);
    }

    /* Sidebar */
    #sidebar {
      width: 260px;
      background: var(--panel);
      border-right: 1px solid var(--line);
      padding: 14px 12px;
      display: flex;
      flex-direction: column;
      gap: 10px;
    }
    #sidebar.hidden { display: none; }
    #sidebar .brand {
      display: flex;
      align-items: center;
      gap: 8px;
      font-weight: 700;
      letter-spacing: 0.3px;
      padding: 6px 8px 10px;
    }
    #sidebar .brand::before {
      content: "";
      width: 10px;
      height: 10px;
      border-radius: 3px;
      background: var(--accent);
      box-shadow: 0 0 12px var(--accent);
    }
    #newChat {
      background: var(--accent-soft);
      color: var(--text);
      border: 1px solid rgba(139, 92, 246, 0.45);
      border-radius: 8px;
      padding: 10px;
      text-align: left;
      cursor: pointer;
      font-size: 14px;
      font-weight: 500;
    }
    #newChat:hover { background: rgba(139, 92, 246, 0.25); }
    #sidebar .label {
      color: var(--muted);
      font-size: 11px;
      text-transform: uppercase;
      letter-spacing: 1px;
      padding: 12px 8px 4px;
    }
    #recents {
      flex: 1;
      overflow-y: auto;
      display: flex;
      flex-direction: column;
      gap: 2px;
    }
    .recent-row {
      display: flex;
      align-items: center;
      border-radius: 8px;
      border-left: 2px solid transparent;
    }
    .recent-row:hover { background: var(--hover); }
    .recent-row.active {
      background: var(--accent-soft);
      border-left-color: var(--accent);
    }
    .recent {
      flex: 1;
      min-width: 0;
      background: transparent;
      border: none;
      color: var(--text);
      text-align: left;
      padding: 8px 10px;
      cursor: pointer;
      font-size: 14px;
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }
    .row-actions {
      display: none;
      gap: 2px;
      padding-right: 6px;
    }
    .recent-row:hover .row-actions { display: flex; }
    .row-actions button {
      background: transparent;
      border: none;
      color: var(--muted);
      cursor: pointer;
      padding: 4px 6px;
      border-radius: 6px;
      font-size: 13px;
    }
    .row-actions button:hover { color: var(--text); background: #262633; }
    .row-actions .del:hover { color: #f87171; }
    #clock {
      color: var(--muted);
      font-size: 11px;
      font-family: ui-monospace, Consolas, monospace;
      padding: 0 8px;
    }

    /* Main area */
    #main { flex: 1; display: flex; flex-direction: column; min-width: 0; }
    #topBar {
      padding: 10px 14px;
      border-bottom: 1px solid var(--line);
    }
    #toggleSidebar {
      background: transparent;
      border: 1px solid var(--line);
      color: var(--text);
      font-size: 16px;
      cursor: pointer;
      padding: 4px 10px;
      border-radius: 8px;
    }
    #toggleSidebar:hover { border-color: var(--accent); color: var(--accent); }
    #chat { flex: 1; overflow-y: auto; padding: 24px 0; }
    #chat .inner { max-width: 760px; margin: 0 auto; padding: 0 16px; }
    #welcome {
      text-align: center;
      margin-top: 20vh;
      font-size: 28px;
      font-weight: 600;
    }
    #welcome::before {
      content: "MADHU";
      display: block;
      color: var(--accent);
      font-size: 12px;
      letter-spacing: 4px;
      margin-bottom: 12px;
    }

    /* Messages */
    .you, .agent {
      margin: 18px 0;
      line-height: 1.65;
      white-space: pre-wrap;
    }
    .you {
      background: var(--accent-soft);
      border: 1px solid rgba(139, 92, 246, 0.35);
      border-radius: 14px;
      padding: 10px 16px;
      width: fit-content;
      max-width: 85%;
      margin-left: auto;
    }
    .agent {
      padding-left: 14px;
      border-left: 2px solid var(--accent);
    }

    /* Input bar */
    #inputArea { padding: 12px 16px 20px; }
    #form {
      max-width: 760px;
      margin: 0 auto;
      display: flex;
      align-items: center;
      gap: 8px;
      background: var(--panel);
      border: 1px solid var(--line);
      border-radius: 14px;
      padding: 6px 6px 6px 16px;
      transition: border-color 0.2s, box-shadow 0.2s;
    }
    #form:focus-within {
      border-color: var(--accent);
      box-shadow: 0 0 0 3px var(--accent-soft);
    }
    #question {
      flex: 1;
      background: transparent;
      border: none;
      outline: none;
      color: var(--text);
      font-size: 15px;
      padding: 8px 0;
    }
    #question::placeholder { color: var(--muted); }
    #form button {
      border: none;
      border-radius: 10px;
      padding: 9px 18px;
      font-size: 14px;
      font-weight: 600;
      cursor: pointer;
      color: #fff;
      background: var(--accent);
    }
    #form button:hover { filter: brightness(1.1); }
  </style>

</head>
<body>
  <div id="sidebar">
    <div class="brand">Madhu</div>
    <button id="newChat">+ New chat</button>
    <div class="label">Recents</div>
    <div id="recents"></div>
    <div id="clock"></div>
  </div>

  <div id="main">
      <div id="topBar">
      <button id="toggleSidebar" title="Show or hide sidebar">☰</button>
    </div>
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

        const sidebar = document.getElementById("sidebar");

    function applySidebar(hidden) {
      sidebar.classList.toggle("hidden", hidden);
      localStorage.setItem("sidebarHidden", hidden ? "1" : "0");
    }

    document.getElementById("toggleSidebar").addEventListener("click", () => {
      applySidebar(!sidebar.classList.contains("hidden"));
    });

    applySidebar(localStorage.getItem("sidebarHidden") === "1");

    async function loadChatList() {
      const res = await fetch("/chats");
      const list = await res.json();
      const box = document.getElementById("recents");
      box.innerHTML = "";
      list.forEach(c => {
        const row = document.createElement("div");
        row.className = "recent-row" + (c.id === currentChatId ? " active" : "");

        const btn = document.createElement("button");
        btn.className = "recent";
        btn.textContent = c.title;
        btn.onclick = () => openChat(c.id);

        const actions = document.createElement("div");
        actions.className = "row-actions";

        const ren = document.createElement("button");
        ren.textContent = "✎";
        ren.title = "Rename";
        ren.onclick = (e) => { e.stopPropagation(); renameChat(c.id, c.title); };

        const del = document.createElement("button");
        del.className = "del";
        del.textContent = "✕";
        del.title = "Delete";
        del.onclick = (e) => { e.stopPropagation(); deleteChat(c.id); };

        actions.append(ren, del);
        row.append(btn, actions);
        box.appendChild(row);
      });
    }

    async function renameChat(id, oldTitle) {
      const title = prompt("Rename chat:", oldTitle);
      if (!title || !title.trim()) return;
      await fetch("/chats/" + id + "/rename", {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify({title})
      });
      loadChatList();
    }

    async function deleteChat(id) {
      if (!confirm("Delete this chat? This can't be undone.")) return;
      await fetch("/chats/" + id, {method: "DELETE"});
      if (id === currentChatId) {
        currentChatId = null;
        await fetch("/reset", {method: "POST"});
        showWelcome();
      }
      loadChatList();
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
    docs = chat_collection.find({}, {"title": 1, "updated": 1}).sort("updated", -1)
    return jsonify([{"id": d["_id"], "title": d["title"]} for d in docs])


@app.route("/chats/<chat_id>", methods=["GET", "DELETE"])
def chat_detail(chat_id):
    if request.method == "DELETE":
        chat_collection.delete_one({"_id": chat_id})
        return jsonify({"ok": True})
    doc = chat_collection.find_one({"_id": chat_id})
    return jsonify({"messages": doc["messages"] if doc else []})


@app.route("/chats/<chat_id>/rename", methods=["POST"])
def rename_chat(chat_id):
    title = (request.get_json().get("title") or "").strip()[:60]
    if title:
        chat_collection.update_one({"_id": chat_id}, {"$set": {"title": title}})
    return jsonify({"ok": True})


@app.route("/ask", methods=["POST"])
def ask():
    data = request.get_json()
    question = data.get("question", "").strip()
    chat_id = data.get("chat_id")

    if not question:
        return jsonify({"answer": "Please type a question.", "chat_id": chat_id})

    if not chat_id or not chat_collection.find_one({"_id": chat_id}):
        chat_id = uuid.uuid4().hex
        chat_collection.insert_one({
            "_id": chat_id,
            "title": question[:40],
            "messages": [],
            "updated": time.time(),
        })

    answer = run_agent(question)

    chat_collection.update_one(
        {"_id": chat_id},
        {
            "$push": {"messages": {"$each": [
                {"role": "you", "text": question},
                {"role": "agent", "text": answer},
            ]}},
            "$set": {"updated": time.time()},
        },
    )
    return jsonify({"answer": answer, "chat_id": chat_id})


@app.route("/reset", methods=["POST"])
def reset():
    clear_history()
    return jsonify({"ok": True})


if __name__ == "__main__":
    app.run(debug=True)
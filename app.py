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
      --accent: #8b5cf6;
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
    #search {
      width: 100%;
      background: #161621;
      border: 1px solid var(--line);
      border-radius: 8px;
      color: var(--text);
      padding: 8px 10px;
      font-size: 13px;
      outline: none;
    }
    #search:focus { border-color: var(--accent); }
    #search::placeholder { color: var(--muted); }
    #sidebar .label {
      color: var(--muted);
      font-size: 11px;
      text-transform: uppercase;
      letter-spacing: 1px;
      padding: 8px 8px 0;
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
    .row-actions { display: none; gap: 2px; padding-right: 6px; }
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
    #topBar { padding: 10px 14px; border-bottom: 1px solid var(--line); }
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
    .you, .agent { margin: 18px 0; }
    .you {
      background: var(--accent-soft);
      border: 1px solid rgba(139, 92, 246, 0.35);
      border-radius: 14px;
      padding: 10px 16px;
      width: fit-content;
      max-width: 85%;
      margin-left: auto;
      line-height: 1.6;
      white-space: pre-wrap;
    }
    .agent {
      padding-left: 14px;
      border-left: 2px solid var(--accent);
    }
    .body { line-height: 1.65; white-space: pre-wrap; }
    .meta {
      display: flex;
      align-items: center;
      gap: 10px;
      margin-top: 6px;
      font-size: 11px;
      color: var(--muted);
    }
    .you .meta { justify-content: flex-end; }
    .copy {
      background: transparent;
      border: 1px solid var(--line);
      color: var(--muted);
      border-radius: 6px;
      padding: 2px 8px;
      font-size: 11px;
      cursor: pointer;
    }
    .copy:hover { color: var(--text); border-color: var(--accent); }

    /* Typing dots */
    .dots span {
      display: inline-block;
      width: 6px;
      height: 6px;
      margin: 0 3px;
      border-radius: 50%;
      background: var(--muted);
      animation: blink 1.2s infinite ease-in-out both;
    }
    .dots span:nth-child(2) { animation-delay: 0.2s; }
    .dots span:nth-child(3) { animation-delay: 0.4s; }
    @keyframes blink {
      0%, 80%, 100% { opacity: 0.2; transform: translateY(0); }
      40% { opacity: 1; transform: translateY(-3px); }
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
    <div class="brand">Madhu AI</div>
    <button id="newChat">+ New chat</button>
    <input id="search" type="text" placeholder="Search chats..." autocomplete="off">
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
    const sidebar = document.getElementById("sidebar");
    const WELCOME = `<div id="welcome">What's on your mind today?</div>`;
    let currentChatId = null;
    let allChats = [];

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

    function formatTime(epochSeconds) {
      if (!epochSeconds) return "";
      return new Date(epochSeconds * 1000).toLocaleTimeString("en-IN", {
        hour: "2-digit", minute: "2-digit"
      });
    }

    // Adds a message. If text is null, shows the typing dots instead.
    function addMessage(role, text, time) {
      const wrap = document.createElement("div");
      wrap.className = role;

      const body = document.createElement("div");
      body.className = "body";
      if (text === null) {
        body.innerHTML = '<span class="dots"><span></span><span></span><span></span></span>';
      } else {
        body.textContent = text;
      }
      wrap.appendChild(body);

      if (text !== null) {
        const meta = document.createElement("div");
        meta.className = "meta";
        if (time) {
          const t = document.createElement("span");
          t.textContent = formatTime(time);
          meta.appendChild(t);
        }
        if (role === "agent") {
          const copy = document.createElement("button");
          copy.className = "copy";
          copy.textContent = "Copy";
          copy.onclick = () => {
            navigator.clipboard.writeText(body.textContent);
            copy.textContent = "Copied";
            setTimeout(() => { copy.textContent = "Copy"; }, 1200);
          };
          meta.appendChild(copy);
        }
        wrap.appendChild(meta);
      }

      inner.appendChild(wrap);
      return wrap;
    }

    function showWelcome() {
      inner.innerHTML = WELCOME;
    }

    function renderChatList() {
      const q = document.getElementById("search").value.trim().toLowerCase();
      const box = document.getElementById("recents");
      box.innerHTML = "";
      allChats
        .filter(c => c.title.toLowerCase().includes(q))
        .forEach(c => {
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

    async function loadChatList() {
      const res = await fetch("/chats");
      allChats = await res.json();
      renderChatList();
    }

    document.getElementById("search").addEventListener("input", renderChatList);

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
      data.messages.forEach(m => addMessage(m.role, m.text, m.time));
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

      addMessage("you", question, Date.now() / 1000);
      const placeholder = addMessage("agent", null);
      scrollDown();

      try {
        const res = await fetch("/ask", {
          method: "POST",
          headers: {"Content-Type": "application/json"},
          body: JSON.stringify({question, chat_id: currentChatId})
        });
        const data = await res.json();
        placeholder.remove();
        addMessage("agent", data.answer, data.time);
        currentChatId = data.chat_id;
      } catch (err) {
        placeholder.remove();
        addMessage("agent", "Error: could not get an answer. Check the terminal.", null);
      }
      scrollDown();
      loadChatList();
    });

    document.getElementById("toggleSidebar").addEventListener("click", () => {
      const hidden = !sidebar.classList.contains("hidden");
      sidebar.classList.toggle("hidden", hidden);
      localStorage.setItem("sidebarHidden", hidden ? "1" : "0");
    });
    sidebar.classList.toggle("hidden", localStorage.getItem("sidebarHidden") === "1");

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
        return jsonify({"answer": "Please type a question.", "chat_id": chat_id, "time": None})

    if not chat_id or not chat_collection.find_one({"_id": chat_id}):
        chat_id = uuid.uuid4().hex
        chat_collection.insert_one({
            "_id": chat_id,
            "title": question[:40],
            "messages": [],
            "updated": time.time(),
        })

    answer = run_agent(question)
    now = time.time()

    chat_collection.update_one(
        {"_id": chat_id},
        {
            "$push": {"messages": {"$each": [
                {"role": "you", "text": question, "time": now},
                {"role": "agent", "text": answer, "time": now},
            ]}},
            "$set": {"updated": now},
        },
    )
    return jsonify({"answer": answer, "chat_id": chat_id, "time": now})


@app.route("/reset", methods=["POST"])
def reset():
    clear_history()
    return jsonify({"ok": True})


if __name__ == "__main__":
    app.run(debug=True)
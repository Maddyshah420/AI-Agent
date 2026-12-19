import json
import os
import time
import uuid
import hmac
from datetime import datetime
from html import escape
from flask import Flask, request, jsonify, Response, session, redirect, send_from_directory
from pymongo import MongoClient
from agent import stream_agent

app = Flask(__name__)

app.secret_key = os.environ.get("SECRET_KEY", "dev-only-change-me")
app.permanent_session_lifetime = 60 * 60 * 24 * 30  # stay logged in for 30 days
APP_PASSWORD = os.environ.get("APP_PASSWORD", "")

LOGIN_PAGE = """
<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Madhu AI - Login</title>
  <link rel="manifest" href="/manifest.json">
  <link rel="icon" href="/icon.png">
  <meta name="theme-color" content="#8b5cf6">
  <meta name="apple-mobile-web-app-capable" content="yes">
  <meta name="apple-mobile-web-app-title" content="Madhu AI">
  <link rel="apple-touch-icon" href="/icon.png">
  <style>
    body {
      margin: 0; height: 100vh; display: flex; align-items: center; justify-content: center;
      background: #0b0b10; color: #e5e5ea; font-family: system-ui, sans-serif;
    }
    form {
      background: #111118; border: 1px solid #1f1f2b; border-radius: 14px;
      padding: 28px; width: 300px; display: flex; flex-direction: column; gap: 12px;
    }
    h2 { margin: 0 0 4px; font-size: 20px; }
    input {
      background: #161621; border: 1px solid #1f1f2b; border-radius: 8px;
      color: #e5e5ea; padding: 10px; font-size: 15px; outline: none;
    }
    input:focus { border-color: #8b5cf6; }
    button {
      background: #8b5cf6; color: #fff; border: none; border-radius: 8px;
      padding: 10px; font-size: 15px; font-weight: 600; cursor: pointer;
    }
    .error { color: #f87171; font-size: 13px; margin: 0; }
  </style>
</head>
<body>
  <form method="post" action="/login">
    <h2>Madhu AI</h2>
    <input type="password" name="password" placeholder="Password" autofocus required>
    <button type="submit">Log in</button>
    <p class="error">{{error}}</p>
  </form>
</body>
</html>
"""


MONGO_URI = os.environ.get("MONGODB_URI", "mongodb://localhost:27017")
mongo = MongoClient(MONGO_URI)
chat_collection = mongo["madhu_ai"]["chats"]
shares_collection = mongo["madhu_ai"]["shares"]

PAGE = """
<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Madhu's Personal AI Agent</title>
  <link rel="manifest" href="/manifest.json">
  <link rel="icon" href="/icon.png">
  <link rel="apple-touch-icon" href="/icon.png">
  <meta name="theme-color" content="#8b5cf6">
  <meta name="apple-mobile-web-app-capable" content="yes">
  <meta name="apple-mobile-web-app-title" content="Madhu AI">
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
    .navlist { display: flex; flex-direction: column; gap: 1px; }
    .navItem {
      background: transparent;
      border: none;
      color: #ececec;
      text-align: left;
      padding: 9px 10px;
      border-radius: 8px;
      cursor: pointer;
      font-size: 14px;
    }
    .navItem:hover { background: #2a2a2a; }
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
    .logout { color: var(--muted); font-size: 12px; padding: 0 8px; text-decoration: none; }
    .logout:hover { color: var(--text); }

    /* Top bar */
    #main { flex: 1; display: flex; flex-direction: column; min-width: 0; }
    #topBar {
      display: flex;
      align-items: center;
      gap: 12px;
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
    .navTitle { flex: 1; font-size: 14px; color: #8e8e8e; }
    .topActions { display: flex; gap: 6px; }
    .topBtn {
      background: transparent;
      border: none;
      color: #8e8e8e;
      font-size: 13px;
      padding: 6px 10px;
      border-radius: 8px;
      cursor: pointer;
      text-decoration: none;
    }
    .topBtn:hover { color: #ececec; background: #2f2f2f; }
    #topShare[hidden] { display: none; }

    /* Share panel (shown under the top bar after clicking Share) */
    #sharePanel {
      display: flex;
      align-items: center;
      gap: 8px;
      margin: 10px 14px 0;
      padding: 8px 12px;
      background: var(--accent-soft);
      border: 1px solid rgba(139, 92, 246, 0.35);
      border-radius: 10px;
      font-size: 13px;
    }
    #sharePanel[hidden] { display: none; }
    #shareUrl {
      flex: 1;
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
      color: var(--text);
    }

    #chat { flex: 1; overflow-y: auto; padding: 24px 0; }
    #chat .inner { max-width: 760px; margin: 0 auto; padding: 0 16px; }
    #welcome {
      text-align: center;
      margin-top: 20vh;
      font-size: 28px;
      font-weight: 600;
    }
    #welcome::before {
      content: "MADHU'S PERSONAL AI AGENT";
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
    .body { line-height: 1.65; }
    .agent .body p { margin: 0.5em 0; }
    .agent .body ul, .agent .body ol { padding-left: 22px; margin: 0.5em 0; }
    .agent .body h1, .agent .body h2, .agent .body h3 { font-size: 17px; margin: 0.8em 0 0.4em; }
    .agent .body pre {
      background: #0d0d14;
      border: 1px solid var(--line);
      border-radius: 10px;
      padding: 12px;
      overflow-x: auto;
    }
    .agent .body code { font-family: ui-monospace, Consolas, monospace; font-size: 13px; }
    .agent .body :not(pre) > code {
      background: #1a1a24;
      padding: 1px 5px;
      border-radius: 4px;
    }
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

    /* Attachment chip */
    #chip { max-width: 760px; margin: 0 auto 8px; }
    .chip {
      display: inline-flex;
      align-items: center;
      gap: 8px;
      background: var(--accent-soft);
      border: 1px solid rgba(139, 92, 246, 0.35);
      border-radius: 999px;
      padding: 4px 10px;
      font-size: 13px;
    }
    .chip button {
      background: transparent;
      border: none;
      color: var(--muted);
      cursor: pointer;
      font-size: 12px;
    }
    .chip button:hover { color: #f87171; }

    /* Input bar */
    #inputArea { padding: 12px 16px 20px; }
    #form {
      max-width: 760px;
      margin: 0 auto;
      display: flex;
      align-items: flex-end;
      gap: 8px;
      background: var(--panel);
      border: 1px solid var(--line);
      border-radius: 14px;
      padding: 6px 6px 6px 10px;
      transition: border-color 0.2s, box-shadow 0.2s;
    }
    #form:focus-within {
      border-color: var(--accent);
      box-shadow: 0 0 0 3px var(--accent-soft);
    }
    #form #attachBtn {
      background: transparent;
      color: var(--muted);
      border: 1px solid var(--line);
      padding: 8px 10px;
      font-size: 16px;
      border-radius: 10px;
    }
    #form #attachBtn:hover { color: var(--accent); border-color: var(--accent); filter: none; }
    #question {
      flex: 1;
      background: transparent;
      border: none;
      outline: none;
      color: var(--text);
      font-size: 15px;
      font-family: inherit;
      line-height: 1.5;
      padding: 8px 6px;
      resize: none;
      max-height: 200px;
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
    #form button.stop { background: #f87171; }

    /* Password box (shown when a request needs login) */
    #authOverlay {
      position: fixed; inset: 0; background: rgba(0, 0, 0, 0.6);
      display: flex; align-items: center; justify-content: center; z-index: 100;
    }
    #authOverlay[hidden] { display: none; }
    #authForm {
      background: #111118; border: 1px solid #1f1f2b; border-radius: 14px;
      padding: 24px; width: 300px; display: flex; flex-direction: column; gap: 12px;
    }
    #authForm h3 { margin: 0; font-size: 18px; color: #e5e5ea; }
    #authPass {
      background: #161621; border: 1px solid #1f1f2b; border-radius: 8px;
      color: #e5e5ea; padding: 10px; font-size: 15px; outline: none;
    }
    #authPass:focus { border-color: #8b5cf6; }
    .authBtns { display: flex; gap: 8px; justify-content: flex-end; }
    .authBtns button { border-radius: 8px; padding: 8px 14px; cursor: pointer; font-size: 14px; border: none; }
    #authCancel { background: transparent; color: #8e8e8e; border: 1px solid #1f1f2b; }
    .authBtns button[type="submit"] { background: #8b5cf6; color: #fff; }
    #authError { color: #f87171; font-size: 13px; margin: 0; min-height: 16px; }
  </style>
</head>
<body>
  <div id="sidebar">
    <div class="brand">Madhu's AI Agent</div>
    <nav class="navlist">
      <button class="navItem" id="navHome">🏠 Home</button>
      <button class="navItem" id="newChat">＋ New chat</button>
      <button class="navItem" id="navSearch">🔍 Search chats</button>
      <button class="navItem" id="navNotes">📝 My notes</button>
      <button class="navItem" id="navReminders">⏰ My reminders</button>
    </nav>
    <input id="search" type="text" placeholder="Search chats..." autocomplete="off" hidden>
    <div class="label">Recents</div>
    <div id="recents"></div>
    <div id="clock"></div>
    <a href="/logout" class="logout">Log out</a>
  </div>

  <div id="main">
    <div id="topBar">
      <button id="toggleSidebar" title="Show or hide sidebar">☰</button>
      <span class="navTitle">Madhu's AI Agent</span>
      <div class="topActions">
        <button class="topBtn" id="topShare" hidden>🔗 Share</button>
        <button class="topBtn" id="topHome">Home</button>
        <a href="/logout" class="topBtn">Log out</a>
      </div>
    </div>

    <div id="sharePanel" hidden>
      <span id="shareUrl"></span>
      <button class="topBtn" id="shareCopy">Copy</button>
      <button class="topBtn" id="shareClose">✕</button>
    </div>

    <div id="chat">
      <div class="inner">
        <div id="welcome">Hey There! How can I help you today?</div>
      </div>
    </div>
    <div id="inputArea">
      <div id="chip"></div>
      <form id="form">
        <button type="button" id="attachBtn" title="Attach a text file or image">📎</button>
        <textarea id="question" placeholder="Ask Madhu's AI Agent..." rows="1"></textarea>
        <button type="submit" id="sendBtn">Send</button>
      </form>
      <input type="file" id="fileInput" hidden
             accept="image/*,.pdf,.txt,.md,.py,.csv,.json,.log,.js,.html,.css">
    </div>
  </div>

  <div id="authOverlay" hidden>
    <form id="authForm">
      <h3>Enter password</h3>
      <input type="password" id="authPass" placeholder="Password" autocomplete="current-password">
      <div class="authBtns">
        <button type="button" id="authCancel">Cancel</button>
        <button type="submit">Unlock</button>
      </div>
      <p id="authError"></p>
    </form>
  </div>

  <script src="https://cdn.jsdelivr.net/npm/marked@12.0.2/marked.min.js"></script>
  <script src="https://cdn.jsdelivr.net/npm/dompurify@3.1.6/dist/purify.min.js"></script>
  <script>
    // If the server says "log in first", show the password box and retry the request
    const _fetch = window.fetch.bind(window);
    let authWaiter = null;

    function askPassword() {
      if (!authWaiter) {
        let resolveFn;
        const promise = new Promise(r => resolveFn = r);
        authWaiter = { promise, resolve: resolveFn };
        document.getElementById("authOverlay").hidden = false;
        document.getElementById("authPass").focus();
      }
      return authWaiter.promise;
    }

    function closePassword(ok) {
      document.getElementById("authOverlay").hidden = true;
      document.getElementById("authPass").value = "";
      document.getElementById("authError").textContent = "";
      const w = authWaiter;
      authWaiter = null;
      if (w) w.resolve(ok);
    }

    window.fetch = async (url, opts) => {
      let res = await _fetch(url, opts);
      // The chat list loads when the page opens, so stay quiet for it
      if (res.status === 401 && url !== "/chats") {
        const unlocked = await askPassword();
        if (unlocked) res = await _fetch(url, opts);
      }
      return res;
    };

    document.getElementById("authForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const password = document.getElementById("authPass").value;
      const res = await _fetch("/api/login", {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify({password})
      });
      if (res.ok) {
        closePassword(true);
        loadChatList();
      } else {
        document.getElementById("authError").textContent = "Wrong password. Try again.";
      }
    });
    document.getElementById("authCancel").addEventListener("click", () => closePassword(false));

    const chatBox = document.getElementById("chat");
    const inner = chatBox.querySelector(".inner");
    const sidebar = document.getElementById("sidebar");
    const questionBox = document.getElementById("question");
    const sendBtn = document.getElementById("sendBtn");
    const fileInput = document.getElementById("fileInput");
    const chip = document.getElementById("chip");
    const NL = String.fromCharCode(10);
    const WELCOME = `<div id="welcome">Hey There! How can I help you today?</div>`;
    const DOTS = '<span class="dots"><span></span><span></span><span></span></span>';
    let currentChatId = null;
    let allChats = [];
    let controller = null;
    let generating = false;
    let pending = null;  // file chosen but not sent yet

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

    // Puts text into a message. Agent text is rendered as Markdown and cleaned.
    function setBody(wrap, text) {
      wrap.dataset.raw = text;
      const body = wrap.querySelector(".body");
      if (wrap.classList.contains("agent")) {
        body.innerHTML = DOMPurify.sanitize(marked.parse(text));
      } else {
        body.textContent = text;
      }
    }

    function addMeta(wrap, role, time, label) {
      const meta = document.createElement("div");
      meta.className = "meta";
      if (label) {
        const l = document.createElement("span");
        l.textContent = label;
        meta.appendChild(l);
      }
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
          navigator.clipboard.writeText(wrap.dataset.raw || "");
          copy.textContent = "Copied";
          setTimeout(() => { copy.textContent = "Copy"; }, 1200);
        };
        meta.appendChild(copy);
      }
      wrap.appendChild(meta);
    }

    // Adds a message. If text is null, shows the typing dots instead.
    function addMessage(role, text, time) {
      const wrap = document.createElement("div");
      wrap.className = role;
      const body = document.createElement("div");
      body.className = "body";
      wrap.appendChild(body);
      inner.appendChild(wrap);
      if (text === null) {
        body.innerHTML = DOTS;
      } else {
        setBody(wrap, text);
        addMeta(wrap, role, time);
      }
      return wrap;
    }

    function showWelcome() {
      inner.innerHTML = WELCOME;
    }

    function setGenerating(on) {
      generating = on;
      sendBtn.textContent = on ? "Stop" : "Send";
      sendBtn.classList.toggle("stop", on);
    }

    // Shows the file waiting to be sent, with a button to remove it
    function showChip() {
      chip.innerHTML = "";
      if (!pending) return;
      const span = document.createElement("span");
      span.className = "chip";
      span.textContent = "📎 " + pending.name;
      const x = document.createElement("button");
      x.type = "button";
      x.textContent = "✕";
      x.title = "Remove file";
      x.onclick = () => { pending = null; showChip(); };
      span.appendChild(x);
      chip.appendChild(span);
    }

    document.getElementById("attachBtn").addEventListener("click", () => fileInput.click());

    fileInput.addEventListener("change", () => {
      const file = fileInput.files[0];
      fileInput.value = "";
      if (!file) return;

      const isImage = file.type.startsWith("image/");
      const isPdf = file.type === "application/pdf" || file.name.toLowerCase().endsWith(".pdf");
      const limit = isImage ? 4 * 1024 * 1024 : 5 * 1024 * 1024;
      if (file.size > limit) {
        alert(isImage ? "That image is over 4 MB. Please choose a smaller one." :
                        "That file is over 5 MB. Please choose a smaller one.");
        return;
      }

      const reader = new FileReader();
      reader.onload = () => {
        if (isImage) {
          // Remove the "data:image/...;base64," prefix, keep only the data
          pending = {name: file.name, kind: "image", mime: file.type,
                     data: reader.result.split(",")[1]};
        } else if (isPdf) {
          // The server reads the PDF text, so send the file as base64
          pending = {name: file.name, kind: "pdf", data: reader.result.split(",")[1]};
        } else {
          pending = {name: file.name, kind: "text", text: reader.result};
        }
        showChip();
      };
      if (isImage || isPdf) reader.readAsDataURL(file);
      else reader.readAsText(file);
    });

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

          const share = document.createElement("button");
          share.textContent = "🔗";
          share.title = "Share";
          share.onclick = async (e) => {
            e.stopPropagation();
            const res = await fetch("/chats/" + c.id + "/share", {method: "POST"});
            if (!res.ok) { alert("Could not create the share link."); return; }
            const data = await res.json();
            const url = window.location.origin + data.path;
            try {
              await navigator.clipboard.writeText(url);
              alert("Share link copied:\\n" + url);
            } catch (err) {
              prompt("Copy this share link:", url);
            }
          };

          const exp = document.createElement("button");
          exp.textContent = "⤓";
          exp.title = "Export";
          exp.onclick = (e) => { e.stopPropagation(); window.location.href = "/chats/" + c.id + "/export"; };

          actions.append(share, exp, ren, del);
          row.append(btn, actions);
          box.appendChild(row);
        });
    }

    async function loadChatList() {
      const res = await fetch("/chats");
      allChats = res.ok ? await res.json() : [];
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
        showWelcome();
      }
      updateShareButton();
      loadChatList();
    }

    async function openChat(id) {
      const res = await fetch("/chats/" + id);
      if (!res.ok) return;
      const data = await res.json();
      currentChatId = id;
      inner.innerHTML = "";
      if (data.messages.length === 0) showWelcome();
      data.messages.forEach(m => addMessage(m.role, m.text, m.time));
      scrollDown();
      updateShareButton();
      loadChatList();
    }

    function newChat() {
      currentChatId = null;
      pending = null;
      showChip();
      showWelcome();
      updateShareButton();
      loadChatList();
    }

    document.getElementById("newChat").addEventListener("click", newChat);

    document.getElementById("form").addEventListener("submit", async (e) => {
      e.preventDefault();

      // While an answer is being written, the button stops it
      if (generating) {
        controller.abort();
        return;
      }

      const question = questionBox.value.trim();
      if (!question) return;

      const attachment = pending;
      pending = null;
      showChip();
      questionBox.value = "";
      questionBox.style.height = "auto";

      const welcome = document.getElementById("welcome");
      if (welcome) welcome.remove();

      const shown = attachment ? question + NL + "📎 " + attachment.name : question;
      addMessage("you", shown, Date.now() / 1000);
      const agentDiv = addMessage("agent", null);
      scrollDown();

      let fullText = "";
      let aborted = false;
      controller = new AbortController();
      setGenerating(true);

      try {
        const res = await fetch("/ask", {
          method: "POST",
          headers: {"Content-Type": "application/json"},
          body: JSON.stringify({question, chat_id: currentChatId, attachment}),
          signal: controller.signal
        });
        const reader = res.body.getReader();
        const decoder = new TextDecoder();
        let buffer = "";

        while (true) {
          const { value, done } = await reader.read();
          if (done) break;
          buffer += decoder.decode(value, { stream: true });

          let end;
          while ((end = buffer.indexOf(NL)) >= 0) {
            const line = buffer.slice(0, end).trim();
            buffer = buffer.slice(end + 1);
            if (!line) continue;
            const evt = JSON.parse(line);
            if (evt.type === "meta") {
              currentChatId = evt.chat_id;
            } else if (evt.type === "text" || evt.type === "error") {
              fullText += evt.type === "text" ? evt.text : evt.message;
              setBody(agentDiv, fullText);
              scrollDown();
            }
          }
        }
      } catch (err) {
        if (err.name === "AbortError") {
          aborted = true;
        } else {
          fullText = "Error: could not get an answer. Check the terminal.";
        }
      }

      if (!aborted && !fullText) fullText = "(no response)";
      setBody(agentDiv, fullText);
      addMeta(agentDiv, "agent", Date.now() / 1000, aborted ? "Stopped" : "");
      controller = null;
      setGenerating(false);
      scrollDown();
      updateShareButton();
      loadChatList();
    });

    // Enter sends, Shift+Enter adds a new line
    questionBox.addEventListener("keydown", (e) => {
      if (e.key === "Enter" && !e.shiftKey) {
        e.preventDefault();
        if (!generating) document.getElementById("form").requestSubmit();
      }
    });

    // Grow the box as the text gets longer, up to the max height
    questionBox.addEventListener("input", () => {
      questionBox.style.height = "auto";
      questionBox.style.height = Math.min(questionBox.scrollHeight, 200) + "px";
    });

    document.getElementById("toggleSidebar").addEventListener("click", () => {
      const hidden = !sidebar.classList.contains("hidden");
      sidebar.classList.toggle("hidden", hidden);
      localStorage.setItem("sidebarHidden", hidden ? "1" : "0");
    });
    sidebar.classList.toggle("hidden", localStorage.getItem("sidebarHidden") === "1");

    // Sidebar and top bar shortcuts
    function sendPrompt(text) {
      newChat();
      questionBox.value = text;
      document.getElementById("form").requestSubmit();
    }
    function goHome() {
      currentChatId = null;
      showWelcome();
      updateShareButton();
      loadChatList();
    }
    document.getElementById("navHome").addEventListener("click", goHome);
    document.getElementById("topHome").addEventListener("click", goHome);
    document.getElementById("navNotes").addEventListener("click", () => sendPrompt("show my notes"));
    document.getElementById("navReminders").addEventListener("click", () => sendPrompt("what are my reminders?"));
    document.getElementById("navSearch").addEventListener("click", () => {
      const box = document.getElementById("search");
      box.hidden = !box.hidden;
      if (!box.hidden) box.focus();
    });

    // Share the open chat from the top bar
    const topShare = document.getElementById("topShare");
    const sharePanel = document.getElementById("sharePanel");
    const shareUrl = document.getElementById("shareUrl");
    const shareCopy = document.getElementById("shareCopy");

    function updateShareButton() {
      topShare.hidden = !currentChatId;
      sharePanel.hidden = true;
    }

    topShare.addEventListener("click", async () => {
      if (!currentChatId) return;
      const res = await fetch("/chats/" + currentChatId + "/share", {method: "POST"});
      if (!res.ok) { alert("Could not create the share link."); return; }
      const data = await res.json();
      shareUrl.textContent = window.location.origin + data.path;
      sharePanel.hidden = false;
    });

    shareCopy.addEventListener("click", async () => {
      try {
        await navigator.clipboard.writeText(shareUrl.textContent);
        shareCopy.textContent = "Copied";
        setTimeout(() => { shareCopy.textContent = "Copy"; }, 1200);
      } catch (err) {
        prompt("Copy this link:", shareUrl.textContent);
      }
    });

    document.getElementById("shareClose").addEventListener("click", () => {
      sharePanel.hidden = true;
    });

    // Lets the browser install the app (PWA). Caching is off, so chats stay live.
    if ("serviceWorker" in navigator) {
      navigator.serviceWorker.register("/sw.js");
    }

    updateShareButton();
    loadChatList();
  </script>
</body>
</html>
"""


SHARE_PAGE = """
<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>__TITLE__</title>
  <link rel="icon" href="/icon.png">
  <style>
    * { box-sizing: border-box; }
    body {
      margin: 0; background: #212121; color: #ececec;
      font-family: ui-sans-serif, system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
      font-size: 15px;
    }
    header {
      border-bottom: 1px solid #2f2f2f; padding: 16px 20px;
      position: sticky; top: 0; background: #212121; z-index: 1;
    }
    header h1 { margin: 0; font-size: 17px; font-weight: 600; }
    header p { margin: 4px 0 0; font-size: 12px; color: #8e8e8e; }
    #msgs { max-width: 768px; margin: 0 auto; padding: 16px 16px 40px; }
    .you, .agent { margin: 22px 0; }
    .you {
      background: #2f2f2f; border-radius: 22px; padding: 10px 18px;
      width: fit-content; max-width: 75%; margin-left: auto;
      line-height: 1.6; white-space: pre-wrap;
    }
    .agent { line-height: 1.7; }
    .agent p { margin: 0.6em 0; }
    .agent ul, .agent ol { padding-left: 24px; margin: 0.6em 0; }
    .agent pre {
      background: #171717; border: 1px solid #2f2f2f; border-radius: 10px;
      padding: 12px 14px; overflow-x: auto;
    }
    .agent code { font-family: ui-monospace, Consolas, monospace; font-size: 13px; }
    .agent :not(pre) > code { background: #2f2f2f; padding: 1px 5px; border-radius: 4px; }
    .time { margin-top: 6px; font-size: 12px; color: #8e8e8e; }
    .you .time { text-align: right; }
    footer { text-align: center; font-size: 12px; color: #8e8e8e; padding: 0 0 24px; }
  </style>
</head>
<body>
  <header>
    <h1>__TITLE__</h1>
    <p>Shared from Madhu's AI Agent. Read-only snapshot.</p>
  </header>
  <div id="msgs"></div>
  <footer>Created with Madhu's AI Agent</footer>

  <script src="https://cdn.jsdelivr.net/npm/marked@12.0.2/marked.min.js"></script>
  <script src="https://cdn.jsdelivr.net/npm/dompurify@3.1.6/dist/purify.min.js"></script>
  <script>
    const DATA = __DATA__;
    const box = document.getElementById("msgs");
    DATA.messages.forEach(m => {
      const isAgent = m.role !== "you";
      const wrap = document.createElement("div");
      wrap.className = isAgent ? "agent" : "you";
      const body = document.createElement("div");
      if (isAgent) {
        body.innerHTML = DOMPurify.sanitize(marked.parse(m.text || ""));
      } else {
        body.textContent = m.text || "";
      }
      wrap.appendChild(body);
      if (m.time) {
        const t = document.createElement("div");
        t.className = "time";
        t.textContent = new Date(m.time * 1000).toLocaleString("en-IN", {
          day: "numeric", month: "short", hour: "2-digit", minute: "2-digit"
        });
        wrap.appendChild(t);
      }
      box.appendChild(wrap);
    });
  </script>
</body>
</html>
"""


def ndjson(obj):
    """One JSON object per line, which the browser reads as the answer arrives."""
    return json.dumps(obj, ensure_ascii=False) + "\n"


def save_turn(chat_id, question, answer):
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


# Login guard: the home page, login pages, and app files are always open.
# Other requests need a logged-in session; otherwise they get a 401,
# which the page answers by showing the password box.
@app.before_request
def require_login():
    if not APP_PASSWORD:
        return None
    if request.endpoint in ("home", "login", "logout", "api_login", "view_share",
                            "manifest", "service_worker", "icon") or session.get("logged_in"):
        return None
    return jsonify({"error": "Please log in first."}), 401


@app.route("/manifest.json")
def manifest():
    return send_from_directory(".", "manifest.json", mimetype="application/manifest+json")


@app.route("/sw.js")
def service_worker():
    return send_from_directory(".", "sw.js", mimetype="application/javascript")


@app.route("/icon.png")
def icon():
    return send_from_directory(".", "icon.png", mimetype="image/png")


@app.route("/api/login", methods=["POST"])
def api_login():
    password = (request.get_json(silent=True) or {}).get("password", "")
    if APP_PASSWORD and hmac.compare_digest(password, APP_PASSWORD):
        session.permanent = True
        session["logged_in"] = True
        return jsonify({"ok": True})
    return jsonify({"ok": False, "error": "Wrong password."}), 401


@app.route("/login", methods=["GET", "POST"])
def login():
    if not APP_PASSWORD:
        return redirect("/")
    error = ""
    if request.method == "POST":
        if hmac.compare_digest(request.form.get("password", ""), APP_PASSWORD):
            session.permanent = True
            session["logged_in"] = True
            return redirect("/")
        error = "Wrong password. Try again."
    return Response(LOGIN_PAGE.replace("{{error}}", error), mimetype="text/html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect("/login")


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
    attachment = data.get("attachment") or {}
    att_kind = attachment.get("kind")
    att_name = attachment.get("name", "")

    if not question:
        return Response(
            ndjson({"type": "error", "message": "Please type a question."}),
            mimetype="application/x-ndjson",
        )

    # Load this chat's earlier messages and saved files so the agent remembers them
    doc = chat_collection.find_one({"_id": chat_id}) if chat_id else None
    if doc:
        past = doc["messages"]
        files = doc.get("files", [])
    else:
        chat_id = uuid.uuid4().hex
        past = []
        files = []
        chat_collection.insert_one({
            "_id": chat_id,
            "title": question[:40],
            "messages": [],
            "files": [],
            "updated": time.time(),
        })

    if att_kind == "pdf":
        # Turn the PDF into plain text on the server, then save it like a text file
        import base64, io
        from pypdf import PdfReader
        try:
            reader = PdfReader(io.BytesIO(base64.b64decode(attachment.get("data", ""))))
            text = "\n".join((page.extract_text() or "") for page in reader.pages)
        except Exception as e:
            text = f"(Could not read this PDF: {e})"
        attachment = {"kind": "text", "name": att_name, "text": text}
        att_kind = "text"

    images = []
    if att_kind == "text":
        # Text files are saved with the chat, so follow-up questions still see them
        new_file = {"name": att_name, "text": attachment.get("text", "")[:20000]}
        files = files + [new_file]
        chat_collection.update_one({"_id": chat_id}, {"$push": {"files": new_file}})
    elif att_kind == "image":
        # Images are used for this question only and are not stored
        images = [{"mime": attachment.get("mime", "image/png"),
                   "data": attachment.get("data", "")}]

    shown_question = question + (f"\n📎 {att_name}" if att_name else "")

    def generate():
        answer = ""
        completed = False
        stream = stream_agent(question, past, files, images)
        try:
            yield ndjson({"type": "meta", "chat_id": chat_id})
            for kind, value in stream:
                if kind == "text":
                    answer += value
                    yield ndjson({"type": "text", "text": value})
                elif kind == "error":
                    answer += value
                    completed = True
                    yield ndjson({"type": "error", "message": value})
                elif kind == "done":
                    completed = True
        finally:
            # Runs even when the user presses Stop, so partial answers are kept
            stream.close()
            if completed:
                final = answer or "(no response)"
            else:
                final = (answer + "\n\n" if answer else "") + "[stopped]"
            save_turn(chat_id, shown_question, final)

    return Response(generate(), mimetype="application/x-ndjson")


@app.route("/chats/<chat_id>/export")
def export_chat(chat_id):
    doc = chat_collection.find_one({"_id": chat_id})
    if not doc:
        return jsonify({"error": "Chat not found."}), 404

    lines = [f"# {doc['title']}", ""]
    for m in doc.get("messages", []):
        who = "You" if m["role"] == "you" else "Madhu"
        when = datetime.fromtimestamp(m["time"]).strftime("%d %b %Y, %I:%M %p") if m.get("time") else ""
        lines.append(f"**{who}** ({when}):")
        lines.append(m["text"])
        lines.append("")

    # Keep only letters, numbers, spaces, and dashes in the file name
    safe_name = "".join(c for c in doc["title"] if c.isalnum() or c in " -_").strip() or "chat"
    return Response(
        "\n".join(lines),
        mimetype="text/markdown",
        headers={"Content-Disposition": f'attachment; filename="{safe_name}.md"'},
    )


@app.route("/chats/<chat_id>/share", methods=["POST"])
def share_chat(chat_id):
    doc = chat_collection.find_one({"_id": chat_id})
    if not doc:
        return jsonify({"error": "Chat not found."}), 404
    share_id = uuid.uuid4().hex
    shares_collection.insert_one({
        "_id": share_id,
        "title": doc["title"],
        "messages": doc.get("messages", []),
        "created": time.time(),
    })
    return jsonify({"path": "/share/" + share_id})


@app.route("/share/<share_id>")
def view_share(share_id):
    doc = shares_collection.find_one({"_id": share_id})
    if not doc:
        return Response("This shared chat was not found.", status=404, mimetype="text/plain")
    # Escape "<" so the chat text can't close the script tag early
    data = json.dumps({"title": doc["title"], "messages": doc["messages"]}, ensure_ascii=False)
    data = data.replace("<", "\\u003c")
    html = SHARE_PAGE.replace("__TITLE__", escape(doc["title"])).replace("__DATA__", data)
    return Response(html, mimetype="text/html")


if __name__ == "__main__":
    app.run(debug=True)
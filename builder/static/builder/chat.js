// Baustein „KI-Chat“: Fragen an den Endpunkt des Bausteins schicken, Antworten anzeigen.
// Der Verlauf liegt nur im sessionStorage dieses Tabs; der Server speichert ihn nicht.
(function () {
  "use strict";

  var gettext = window.gettext || function (text) { return text; };

  function key(root) { return "bk-chat:" + root.dataset.actionUrl; }

  function load(root) {
    try { return JSON.parse(sessionStorage.getItem(key(root)) || "[]"); } catch (e) { return []; }
  }

  function save(root, messages) {
    try { sessionStorage.setItem(key(root), JSON.stringify(messages.slice(-40))); } catch (e) { /* voll */ }
  }

  function add(root, role, text, note) {
    var log = root.querySelector("[data-chat-log]");
    var item = document.createElement("li");
    item.className = "chat-msg chat-" + role;
    item.textContent = text;  // nie als HTML: Antworten des Modells sind fremder Text
    if (note) {
      var small = document.createElement("span");
      small.className = "chat-note muted small";
      small.textContent = note;
      item.appendChild(small);
    }
    log.appendChild(item);
    log.scrollTop = log.scrollHeight;
    return item;
  }

  function lookedUp(tables) {
    return tables && tables.length ? gettext("Nachgesehen in:") + " " + tables.join(", ") : "";
  }

  function setup(root) {
    if (root.dataset.chatReady) return;
    root.dataset.chatReady = "1";
    var form = root.querySelector("[data-chat-form]");
    var input = root.querySelector("[data-chat-input]");
    var log = root.querySelector("[data-chat-log]");
    var greeting = log.firstElementChild;
    var messages = load(root);
    messages.forEach(function (m) { add(root, m.role, m.content, m.note); });

    form.addEventListener("submit", function (e) {
      e.preventDefault();
      var text = input.value.trim();
      if (!text || root.dataset.busy) return;
      messages.push({role: "user", content: text});
      add(root, "user", text);
      input.value = "";
      root.dataset.busy = "1";
      form.querySelector("[type=submit]").disabled = true;
      var waiting = add(root, "assistant", gettext("Denkt nach …"));
      waiting.classList.add("chat-waiting");
      fetch(root.dataset.actionUrl, {
        method: "POST", credentials: "same-origin",
        headers: {"Content-Type": "application/json", "X-CSRFToken": root.dataset.csrf || ""},
        body: JSON.stringify({messages: messages.map(function (m) { return {role: m.role, content: m.content}; })})
      }).then(function (r) {
        return r.json().catch(function () { return {}; }).then(function (data) { return {ok: r.ok, data: data}; });
      }).then(function (res) {
        waiting.remove();
        if (!res.ok) {
          messages.pop();  // die Frage kann noch einmal gestellt werden
          add(root, "error", res.data.error || gettext("Das hat nicht geklappt."));
          input.value = text;
          return;
        }
        var note = lookedUp(res.data.looked_up);
        messages.push({role: "assistant", content: res.data.answer, note: note});
        add(root, "assistant", res.data.answer, note);
      }).catch(function () {
        waiting.remove();
        messages.pop();
        add(root, "error", gettext("Keine Verbindung zum Server."));
        input.value = text;
      }).then(function () {
        save(root, messages);
        delete root.dataset.busy;
        form.querySelector("[type=submit]").disabled = false;
        input.focus();
      });
    });

    input.addEventListener("keydown", function (e) {
      if (e.key === "Enter" && !e.shiftKey && !e.isComposing) {
        e.preventDefault();
        form.requestSubmit();
      }
    });

    root.querySelector("[data-chat-reset]").addEventListener("click", function () {
      messages = [];
      save(root, messages);
      while (log.lastElementChild && log.lastElementChild !== greeting) log.removeChild(log.lastElementChild);
      input.focus();
    });
  }

  function scan() { document.querySelectorAll("[data-widget='ki-chat']").forEach(setup); }
  scan();
  document.addEventListener("baukasten:block-updated", scan);
})();

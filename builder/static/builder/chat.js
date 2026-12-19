// Baustein „KI-Chat“: Fragen an den Endpunkt des Bausteins schicken, Antworten anzeigen.
// Der Verlauf liegt nur im sessionStorage dieses Tabs; der Server speichert ihn nicht.
// Vorschläge zum Anlegen oder Ändern (Einstellung „Einträge anlegen und ändern“) erscheinen als Karte;
// gespeichert wird erst, wenn die Person „Speichern“ drückt (op=confirm mit dem signierten Vorschlag).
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

  function post(root, body) {
    return fetch(root.dataset.actionUrl, {
      method: "POST", credentials: "same-origin",
      headers: {"Content-Type": "application/json", "X-CSRFToken": root.dataset.csrf || ""},
      body: JSON.stringify(body)
    }).then(function (r) {
      return r.json().catch(function () { return {}; }).then(function (data) { return {ok: r.ok, data: data}; });
    });
  }

  function el(tag, cls, text) {
    var node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text != null) node.textContent = text;  // nie als HTML: Werte stammen vom Modell
    return node;
  }

  function fieldErrors(fields) {
    var parts = [];
    Object.keys(fields || {}).forEach(function (key) {
      (fields[key] || []).forEach(function (item) { parts.push(item.message || item); });
    });
    return parts.join(" ");
  }

  // Karte eines Vorschlags. p.state: offen (undefined), "saved" oder "discarded"; onDone(text) meldet das Ergebnis.
  function proposalCard(root, p, onDone) {
    var log = root.querySelector("[data-chat-log]");
    var item = el("li", "chat-msg chat-proposal");
    item.appendChild(el("strong", "chat-proposal-title", p.title));
    var table = el("table", "chat-proposal-rows");
    var update = p.action === "update";
    (p.rows || []).forEach(function (row) {
      var tr = el("tr");
      tr.appendChild(el("th", "", row.label));
      if (update) {
        var old = el("td", "chat-old", row.old || "–");
        tr.appendChild(old);
        tr.appendChild(el("td", "chat-arrow", "→"));
      }
      tr.appendChild(el("td", "chat-new", row.new || "–"));
      table.appendChild(tr);
    });
    item.appendChild(table);
    var status = el("p", "chat-proposal-status small");
    var actions = el("div", "chat-actions");
    var discard = el("button", "btn btn-secondary", gettext("Verwerfen"));
    var confirm = el("button", "btn", gettext("Speichern"));
    discard.type = confirm.type = "button";
    actions.appendChild(discard);
    actions.appendChild(confirm);
    item.appendChild(status);
    item.appendChild(actions);

    function finish(state, text, url) {
      p.state = state;
      p.result = text;
      p.url = url || "";
      actions.remove();
      item.classList.add(state === "saved" ? "chat-proposal-saved" : "chat-proposal-discarded");
      status.textContent = text;
      if (url) {
        status.appendChild(document.createTextNode(" "));
        var link = el("a", "", gettext("Öffnen"));
        link.href = url;
        status.appendChild(link);
      }
    }

    if (p.state) {
      finish(p.state, p.result, p.url);
    } else {
      discard.addEventListener("click", function () {
        finish("discarded", gettext("Verworfen, nichts gespeichert."));
        onDone(gettext("Die Person hat den Vorschlag verworfen:") + " " + p.title);
      });
      confirm.addEventListener("click", function () {
        confirm.disabled = discard.disabled = true;
        status.textContent = gettext("Speichert …");
        status.classList.remove("chat-proposal-error");
        post(root, {op: "confirm", token: p.token}).then(function (res) {
          if (!res.ok) {
            status.textContent = [res.data.error || gettext("Das hat nicht geklappt."), fieldErrors(res.data.fields)].join(" ").trim();
            status.classList.add("chat-proposal-error");
            confirm.disabled = discard.disabled = false;
            return;
          }
          finish("saved", res.data.message, res.data.url);
          onDone(res.data.message);
        }).catch(function () {
          status.textContent = gettext("Keine Verbindung zum Server.");
          status.classList.add("chat-proposal-error");
          confirm.disabled = discard.disabled = false;
        });
      });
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

    function showProposals(m) {
      (m.proposals || []).forEach(function (p) {
        proposalCard(root, p, function (text) {
          // Das Ergebnis geht mit der nächsten Frage an das Modell, damit es weiß, was gespeichert ist
          m.outcomes = (m.outcomes || []).concat([text]);
          save(root, messages);
        });
      });
    }

    function forModel() {
      var out = [];
      messages.forEach(function (m) {
        out.push({role: m.role, content: m.content});
        if (m.outcomes && m.outcomes.length) out.push({role: "user", content: "(" + m.outcomes.join(" ") + ")"});
      });
      return out;
    }

    messages.forEach(function (m) { add(root, m.role, m.content, m.note); showProposals(m); });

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
      post(root, {messages: forModel()}).then(function (res) {
        waiting.remove();
        if (!res.ok) {
          messages.pop();  // die Frage kann noch einmal gestellt werden
          add(root, "error", res.data.error || gettext("Das hat nicht geklappt."));
          input.value = text;
          return;
        }
        var note = lookedUp(res.data.looked_up);
        var answer = {role: "assistant", content: res.data.answer, note: note};
        if (res.data.proposals && res.data.proposals.length) answer.proposals = res.data.proposals;
        messages.push(answer);
        add(root, "assistant", res.data.answer, note);
        showProposals(answer);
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

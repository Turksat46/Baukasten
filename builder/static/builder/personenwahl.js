// Mitbearbeiter einladen: Auswahlliste mit Suche statt Benutzernamen raten.
// Das Textfeld (name="username") bleibt erhalten; ohne JavaScript oder wenn die Suche nichts
// findet, lässt sich der Benutzername weiter von Hand eintippen. Die Treffer kommen vom Server
// (designer/<app>/personen.json), nur für Eigentümerin und Admins der App.
(function () {
  function setup(box) {
    // Mitbearbeiter: Feld „username“; Feldtyp „Person“ in Formularen: data-person-input="input"
    var input = box.querySelector(box.dataset.personInput || "input[name=username]");
    var url = box.dataset.personSearch;
    if (!input || !url || box.dataset.ready) return;
    box.dataset.ready = "1";

    var list = document.createElement("ul");
    var listId = "person-picker-" + Math.random().toString(36).slice(2, 8);
    list.id = listId;
    list.className = "person-picker-list";
    list.setAttribute("role", "listbox");
    list.hidden = true;
    box.appendChild(list);
    input.setAttribute("role", "combobox");
    input.setAttribute("aria-autocomplete", "list");
    input.setAttribute("aria-controls", listId);
    input.setAttribute("aria-expanded", "false");

    var items = [], active = -1, timer = null, seq = 0;

    function close() {
      list.hidden = true;
      input.setAttribute("aria-expanded", "false");
      input.removeAttribute("aria-activedescendant");
      active = -1;
    }

    function highlight(index) {
      var options = list.querySelectorAll("[role=option]");
      options.forEach(function (el, i) { el.classList.toggle("active", i === index); el.setAttribute("aria-selected", i === index ? "true" : "false"); });
      active = index;
      if (index >= 0 && options[index]) {
        input.setAttribute("aria-activedescendant", options[index].id);
        options[index].scrollIntoView({ block: "nearest" });
      } else {
        input.removeAttribute("aria-activedescendant");
      }
    }

    function choose(index) {
      var person = items[index];
      if (!person) return;
      input.value = person.username;
      close();
      input.focus();
    }

    function show(results, text) {
      items = results;
      list.innerHTML = "";
      if (!results.length) {
        var empty = document.createElement("li");
        empty.className = "person-picker-empty";
        empty.textContent = window.gettext ? window.gettext("Niemand gefunden. Du kannst den Benutzernamen auch direkt eintippen.")
          : "Niemand gefunden. Du kannst den Benutzernamen auch direkt eintippen.";
        list.appendChild(empty);
      }
      results.forEach(function (person, i) {
        var li = document.createElement("li");
        li.id = listId + "-" + i;
        li.setAttribute("role", "option");
        var main = document.createElement("span");
        main.className = "person-picker-name";
        main.textContent = person.name ? person.name + " (" + person.username + ")" : person.username;
        li.appendChild(main);
        if (person.email) {
          var mail = document.createElement("span");
          mail.className = "person-picker-mail";
          mail.textContent = person.email;
          li.appendChild(mail);
        }
        // mousedown statt click: sonst verliert das Feld vorher den Fokus und die Liste schließt
        li.addEventListener("mousedown", function (event) { event.preventDefault(); choose(i); });
        list.appendChild(li);
      });
      list.hidden = false;
      input.setAttribute("aria-expanded", "true");
      highlight(results.length ? 0 : -1);
    }

    function search() {
      var text = input.value.trim();
      if (text.length < 2) { close(); return; }
      var mine = ++seq;
      fetch(url + "?q=" + encodeURIComponent(text), { credentials: "same-origin", headers: { "Accept": "application/json" } })
        .then(function (r) { return r.ok ? r.json() : { results: [] }; })
        .then(function (data) { if (mine === seq && document.activeElement === input) show(data.results || [], text); })
        .catch(function () { /* Suche nicht erreichbar: Freitext funktioniert weiter */ });
    }

    input.addEventListener("input", function () {
      clearTimeout(timer);
      timer = setTimeout(search, 200);
    });
    input.addEventListener("focus", function () { if (input.value.trim().length >= 2 && list.hidden) search(); });
    input.addEventListener("blur", function () { setTimeout(close, 100); });
    input.addEventListener("keydown", function (event) {
      if (list.hidden) {
        if (event.key === "ArrowDown") { search(); event.preventDefault(); }
        return;
      }
      if (event.key === "ArrowDown") { highlight(Math.min(active + 1, items.length - 1)); event.preventDefault(); }
      else if (event.key === "ArrowUp") { highlight(Math.max(active - 1, 0)); event.preventDefault(); }
      else if (event.key === "Escape") { close(); event.preventDefault(); }
      else if (event.key === "Enter" && active >= 0) {
        // Erster Druck übernimmt die Person, der zweite lädt ein
        if (items[active] && input.value !== items[active].username) { choose(active); event.preventDefault(); }
        else close();
      }
    });
  }

  function init() { document.querySelectorAll("[data-person-search]").forEach(setup); }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();

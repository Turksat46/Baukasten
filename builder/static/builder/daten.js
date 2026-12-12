// Daten-Ansicht im Designer: Einträge auswählen und löschen, Tabelle leeren erst nach eingetipptem Namen.
(function () {
  var form = document.getElementById("data-select");
  if (form) {
    var boxes = Array.prototype.slice.call(document.querySelectorAll('input[name="ids"][form="data-select"]'));
    var all = document.querySelector("[data-select-all]");
    var count = form.querySelector("[data-selected-count]");
    var button = form.querySelector("[data-delete-selected]");
    var none = count.textContent;
    var update = function () {
      var n = boxes.filter(function (b) { return b.checked; }).length;
      button.disabled = n === 0;
      count.textContent = n === 0 ? none : window.interpolate
        ? interpolate(ngettext("%s Eintrag ausgewählt", "%s Einträge ausgewählt", n), [n]) : String(n);
      if (all) {
        all.checked = n > 0 && n === boxes.length;
        all.indeterminate = n > 0 && n < boxes.length;
      }
    };
    boxes.forEach(function (b) { b.addEventListener("change", update); });
    if (all) all.addEventListener("change", function () {
      boxes.forEach(function (b) { b.checked = all.checked; });
      update();
    });
    update();
  }

  var input = document.querySelector("[data-must-match]");
  if (input) {
    var clear = input.form.querySelector("[data-clear-button]");
    var check = function () { clear.disabled = input.value.trim() !== input.dataset.mustMatch; };
    input.addEventListener("input", check);
    check();
  }
})();

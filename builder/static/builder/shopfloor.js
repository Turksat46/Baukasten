// Shopfloor: Fotos vor dem Hochladen verkleinern (Feldtyp „Foto“) und Codes mit der Kamera lesen
// (Baustein „Scannen“). Handscanner brauchen kein JavaScript: Sie tippen den Code und drücken Enter.
(function () {
  var MAX_SIDE = 1600;       // längste Seite in Pixeln
  var QUALITY = 0.82;        // JPEG-Qualität
  var LIMIT = 1.5 * 1024 * 1024;

  // ---------- Foto verkleinern ----------
  function shrink(input) {
    var file = input.files && input.files[0];
    if (!file || !/^image\/(jpeg|png|webp)$/.test(file.type) || typeof DataTransfer === "undefined") return;
    var url = URL.createObjectURL(file);
    var img = new Image();
    img.onload = function () {
      var scale = Math.min(1, MAX_SIDE / Math.max(img.naturalWidth, img.naturalHeight));
      URL.revokeObjectURL(url);
      if (scale === 1 && file.size <= LIMIT) return;
      var canvas = document.createElement("canvas");
      canvas.width = Math.round(img.naturalWidth * scale);
      canvas.height = Math.round(img.naturalHeight * scale);
      canvas.getContext("2d").drawImage(img, 0, 0, canvas.width, canvas.height);
      canvas.toBlob(function (blob) {
        if (!blob) return;
        var name = file.name.replace(/\.[^.]+$/, "") + ".jpg";
        var transfer = new DataTransfer();
        transfer.items.add(new File([blob], name, { type: "image/jpeg" }));
        input.files = transfer.files;
      }, "image/jpeg", QUALITY);
    };
    img.onerror = function () { URL.revokeObjectURL(url); };
    img.src = url;
  }

  // Vorschau als Canvas: Das Bild wird aus der Datei gezeichnet, keine URL aus Nutzerdaten landet im DOM.
  function preview(input) {
    var box = input.closest(".photo-input");
    var file = input.files && input.files[0];
    if (!box || !file || typeof createImageBitmap !== "function") return;
    createImageBitmap(file).then(function (bitmap) {
      var scale = Math.min(1, 180 / bitmap.width, 140 / bitmap.height);
      var canvas = document.createElement("canvas");
      canvas.className = "photo-thumb";
      canvas.width = Math.max(1, Math.round(bitmap.width * scale));
      canvas.height = Math.max(1, Math.round(bitmap.height * scale));
      canvas.getContext("2d").drawImage(bitmap, 0, 0, canvas.width, canvas.height);
      var old = box.querySelector(".photo-thumb");
      if (old) old.replaceWith(canvas); else box.insertBefore(canvas, box.firstChild);
    }).catch(function () { /* kein Bild: Server lehnt die Datei ohnehin ab */ });
  }

  document.addEventListener("change", function (event) {
    var input = event.target;
    if (!input.matches || !input.matches("input[data-photo]")) return;
    preview(input);
    shrink(input);
  });

  // ---------- Scannen mit der Kamera ----------
  var detectorReady = "BarcodeDetector" in window && navigator.mediaDevices && navigator.mediaDevices.getUserMedia;

  function stopStream(video) {
    var stream = video.srcObject;
    if (stream) stream.getTracks().forEach(function (t) { t.stop(); });
    video.srcObject = null;
  }

  function openCamera(form) {
    var input = form.querySelector("[data-scan-input]");
    var dialog = document.createElement("dialog");
    dialog.className = "scan-dialog";
    var video = document.createElement("video");
    video.setAttribute("playsinline", "");
    video.muted = true;
    var close = document.createElement("button");
    close.type = "button";
    close.className = "btn btn-secondary";
    close.textContent = window.gettext ? gettext("Abbrechen") : "Abbrechen";
    dialog.appendChild(video);
    dialog.appendChild(close);
    document.body.appendChild(dialog);
    var running = true;
    function finish() {
      running = false;
      stopStream(video);
      if (dialog.open) dialog.close();
      dialog.remove();
      input.focus();
    }
    close.addEventListener("click", finish);
    dialog.addEventListener("cancel", finish);
    dialog.showModal();
    var detector = new window.BarcodeDetector();
    navigator.mediaDevices.getUserMedia({ video: { facingMode: "environment" } }).then(function (stream) {
      video.srcObject = stream;
      return video.play();
    }).then(function loop() {
      if (!running) return;
      detector.detect(video).then(function (codes) {
        if (codes.length && codes[0].rawValue) {
          input.value = codes[0].rawValue;
          finish();
          form.requestSubmit ? form.requestSubmit() : form.submit();
          return;
        }
        window.setTimeout(loop, 200);
      }).catch(function () { window.setTimeout(loop, 400); });
    }).catch(function () { finish(); });
  }

  document.querySelectorAll("form[data-scan]").forEach(function (form) {
    var camera = form.querySelector("[data-scan-camera]");
    if (camera && detectorReady && window.isSecureContext) {
      camera.hidden = false;
      camera.addEventListener("click", function () { openCamera(form); });
    }
  });
})();

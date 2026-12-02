(function () {
  "use strict";

  // Mobile menu
  var toggle = document.querySelector(".nav-toggle");
  var nav = document.getElementById("primary-nav");
  if (toggle && nav) {
    toggle.addEventListener("click", function () {
      var open = nav.classList.toggle("is-open");
      toggle.setAttribute("aria-expanded", open ? "true" : "false");
    });
    nav.addEventListener("click", function (e) {
      if (e.target.closest("a")) {
        nav.classList.remove("is-open");
        toggle.setAttribute("aria-expanded", "false");
      }
    });
  }

  // Hero slideshow
  var slides = document.querySelectorAll(".hero-slide");
  var reduce = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (slides.length > 1 && !reduce) {
    var current = 0;
    setInterval(function () {
      slides[current].classList.remove("is-active");
      current = (current + 1) % slides.length;
      slides[current].classList.add("is-active");
    }, 5500);
  }

  // Lightbox
  var links = Array.prototype.slice.call(document.querySelectorAll("a[data-lightbox]"));
  if (links.length && typeof HTMLDialogElement === "function") {
    var dlg = document.createElement("dialog");
    dlg.className = "lightbox";
    dlg.setAttribute("aria-label", "Photo viewer");
    dlg.innerHTML =
      '<button class="lb-btn lb-close" type="button" aria-label="Close">&times;</button>' +
      '<button class="lb-btn lb-prev" type="button" aria-label="Previous photo">&#8249;</button>' +
      '<figure><img alt=""><figcaption></figcaption></figure>' +
      '<button class="lb-btn lb-next" type="button" aria-label="Next photo">&#8250;</button>';
    document.body.appendChild(dlg);
    var big = dlg.querySelector("img");
    var cap = dlg.querySelector("figcaption");
    var group = [];
    var index = 0;

    function show(i) {
      index = (i + group.length) % group.length;
      var a = group[index];
      big.src = a.getAttribute("href");
      big.alt = a.dataset.caption || "";
      cap.textContent = a.dataset.caption || "";
    }

    links.forEach(function (a) {
      a.addEventListener("click", function (e) {
        e.preventDefault();
        group = links.filter(function (x) { return x.dataset.lightbox === a.dataset.lightbox; });
        show(group.indexOf(a));
        dlg.showModal();
      });
    });
    dlg.querySelector(".lb-close").addEventListener("click", function () { dlg.close(); });
    dlg.querySelector(".lb-prev").addEventListener("click", function () { show(index - 1); });
    dlg.querySelector(".lb-next").addEventListener("click", function () { show(index + 1); });
    dlg.addEventListener("click", function (e) { if (e.target === dlg) dlg.close(); });
    dlg.addEventListener("keydown", function (e) {
      if (e.key === "ArrowLeft") show(index - 1);
      if (e.key === "ArrowRight") show(index + 1);
      if (e.key === "Escape" && dlg.open) dlg.close();
    });
  }

  // Enquiry forms: email through Web3Forms when a key is set, otherwise WhatsApp
  function whatsappMessage(form) {
    var d = new FormData(form);
    var lines = ["Hello " + form.dataset.brand + "! I would like to make an enquiry."];
    if (d.get("service")) lines.push("Service: " + d.get("service"));
    if (d.get("event_date")) lines.push("Event date: " + d.get("event_date"));
    if (d.get("message")) lines.push("Details: " + d.get("message"));
    lines.push("Name: " + d.get("name"));
    lines.push("Phone: " + d.get("phone"));
    return lines.join("\n");
  }

  function openWhatsApp(form) {
    var url = "https://wa.me/" + form.dataset.wa + "?text=" + encodeURIComponent(whatsappMessage(form));
    window.open(url, "_blank", "noopener");
  }

  document.querySelectorAll("form[data-enquiry]").forEach(function (form) {
    var status = form.querySelector(".form-status");
    var waButton = form.querySelector("[data-wa-send]");

    function say(text, kind) {
      status.textContent = text;
      status.className = "form-status " + (kind || "");
    }

    if (waButton) {
      waButton.addEventListener("click", function () {
        if (form.reportValidity()) openWhatsApp(form);
      });
    }

    form.addEventListener("submit", function (e) {
      e.preventDefault();
      if (!form.dataset.endpoint) {
        openWhatsApp(form);
        say("Opening WhatsApp with your enquiry...", "ok");
        return;
      }
      var button = form.querySelector('button[type="submit"]');
      var payload = {};
      new FormData(form).forEach(function (value, key) { if (value) payload[key] = value; });
      payload.access_key = form.dataset.key;
      payload.from_name = form.dataset.brand + " website";
      payload.subject = "New enquiry from " + payload.name + " - " + form.dataset.brand;
      button.disabled = true;
      say("Sending...", "");
      fetch(form.dataset.endpoint, {
        method: "POST",
        headers: { "Content-Type": "application/json", Accept: "application/json" },
        body: JSON.stringify(payload)
      })
        .then(function (r) { return r.json(); })
        .then(function (res) {
          if (!res.success) throw new Error(res.message || "failed");
          form.reset();
          say("Thank you! We have received your enquiry and will contact you soon.", "ok");
        })
        .catch(function () {
          say("Sorry, that did not go through. Please message us on WhatsApp or call us.", "err");
        })
        .then(function () { button.disabled = false; });
    });
  });
})();

// Lightbox for photo galleries
(() => {
  const dlg = document.querySelector(".lightbox");
  if (!dlg || !dlg.showModal) return;
  const img = dlg.querySelector("img");
  document.addEventListener("click", (e) => {
    const a = e.target.closest("a[data-lightbox]");
    if (!a) return;
    e.preventDefault();
    const inner = a.querySelector("img");
    img.src = a.href;
    img.alt = inner ? inner.alt : "";
    dlg.showModal();
  });
  dlg.addEventListener("click", () => dlg.close());
})();

// Contact form (Web3Forms)
(() => {
  const form = document.querySelector("form[data-contact]");
  if (!form) return;
  const status = form.querySelector(".form-status");
  const button = form.querySelector("button[type=submit]");
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    if (form.access_key.value.startsWith("YOUR-")) {
      status.textContent = "The form isn't connected yet. Please try again soon.";
      return;
    }
    button.disabled = true;
    status.textContent = "Sending…";
    try {
      const data = Object.fromEntries(new FormData(form));
      data.name = [data.first_name, data.last_name].filter(Boolean).join(" ");
      const res = await fetch(form.action, {
        method: "POST",
        headers: { "Content-Type": "application/json", Accept: "application/json" },
        body: JSON.stringify(data),
      });
      const json = await res.json();
      if (json.success) {
        form.reset();
        status.textContent = "Thanks. Your message is on its way, and I'll be in touch.";
      } else {
        status.textContent = "Something went wrong. Please try again in a moment.";
      }
    } catch {
      status.textContent = "Something went wrong. Please try again in a moment.";
    } finally {
      button.disabled = false;
    }
  });
})();

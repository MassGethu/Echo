const form = document.getElementById("upload"), steps = document.getElementById("steps");

if (form) {
  const input = form.file, drop = document.getElementById("drop"), chosen = document.getElementById("chosen");
  const button = form.querySelector("button"), label = button.textContent;
  const show = () => { if (input.files[0]) chosen.textContent = input.files[0].name; };
  input.addEventListener("change", show);
  for (const name of ["dragover", "dragleave", "drop"])
    drop.addEventListener(name, e => { e.preventDefault(); drop.classList.toggle("over", name === "dragover"); });
  drop.addEventListener("drop", e => { if (e.dataTransfer.files.length) { input.files = e.dataTransfer.files; show(); } });
  form.addEventListener("submit", () => { button.disabled = true; button.textContent = "Sending…"; });
  // The browser can bring the page back exactly as it was left.
  addEventListener("pageshow", () => { button.disabled = false; button.textContent = label; show(); });
}

if (steps) {
  const items = [...steps.children];
  const poll = async () => {
    try {
      const now = await (await fetch(steps.dataset.poll)).json();
      if (now.state === "done" || now.state === "failed") return location.replace(steps.dataset.poll.split("?")[0]);
      const at = items.findIndex(li => li.dataset.step === now.step);
      items.forEach((li, i) => {
        li.classList.toggle("done", i < at);
        i === at ? li.setAttribute("aria-current", "step") : li.removeAttribute("aria-current");
      });
    } catch { /* the app may be restarting; try again */ }
    setTimeout(poll, 600);
  };
  poll();
}

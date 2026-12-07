(() => {
  const form = document.getElementById("exam-form");
  const timer = document.getElementById("exam-timer");
  if (!form || !timer) return;

  const duration = Number(document.querySelector('meta[name="exam-duration-seconds"]')?.content);
  const startedAtValue = document.querySelector('meta[name="attempt-started-at"]')?.content;
  const startedAt = startedAtValue
    ? Date.parse(`${startedAtValue.replace(" ", "T")}Z`)
    : Number.NaN;
  if (!Number.isFinite(duration) || !Number.isFinite(startedAt)) return;

  let submitted = false;
  const updateTimer = () => {
    const remaining = Math.max(0, duration - Math.floor((Date.now() - startedAt) / 1000));
    const minutes = Math.floor(remaining / 60);
    const seconds = remaining % 60;
    timer.textContent = `${minutes}:${String(seconds).padStart(2, "0")}`;
    if (remaining === 0 && !submitted) {
      submitted = true;
      form.requestSubmit();
      timer.closest(".timer-card").classList.add("expired");
    }
  };

  form.addEventListener("submit", (event) => {
    if (!submitted && !window.confirm("Submit your exam now? You will not be able to change your answers.")) {
      event.preventDefault();
    } else {
      submitted = true;
    }
  });
  updateTimer();
  window.setInterval(updateTimer, 1000);
})();

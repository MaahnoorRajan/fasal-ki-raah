(() => {
  const guide = document.querySelector("[data-practice]");
  if (!guide) return;
  const stops = [...guide.querySelectorAll(".practice-stop")];
  const tools = guide.querySelector(".practice-tools");
  let current = 0;
  function show(index, moveFocus) {
    current = index;
    stops.forEach((stop, i) => { stop.hidden = i !== index; });
    tools.hidden = index === 0;
    if (moveFocus) stops[index].querySelector("h3").focus();
  }
  guide.querySelectorAll("[data-next]").forEach(button => {
    button.hidden = false;
    button.addEventListener("click", () => show(Math.min(current + 1, stops.length - 1), true));
  });
  guide.querySelector("[data-back]").addEventListener("click", () => show(Math.max(current - 1, 0), true));
  guide.querySelector("[data-restart]").addEventListener("click", () => show(0, true));
  show(0, false);
})();

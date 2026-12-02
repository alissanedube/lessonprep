// "Use as focus" buttons: copy the goal, the promised action or a recurring
// difficulty into the Focus field, without reloading the page.
// The text is read from data-focus and written with .value (never innerHTML),
// so it can never be run as HTML.

const focusInput = document.getElementById("focus");

document.querySelectorAll(".use-focus").forEach((button) => {
  button.addEventListener("click", () => {
    focusInput.value = button.dataset.focus.slice(0, 100); // same limit as the server
    focusInput.focus();
  });
});

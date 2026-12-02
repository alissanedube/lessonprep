// Ask before any destructive action. Every form with a data-confirm
// attribute (delete student, delete lesson) shows that question first.
// If the tutor clicks "Cancel", the form is not sent.

document.querySelectorAll("form[data-confirm]").forEach((form) => {
  form.addEventListener("submit", (event) => {
    if (!window.confirm(form.dataset.confirm)) {
      event.preventDefault();
    }
  });
});

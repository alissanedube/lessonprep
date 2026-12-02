// Instant feedback on the lesson form: the date is required and cannot be
// in the future, the topic is required. The server checks it all again.

const lessonForm = document.getElementById("lesson-form");
const dateInput = document.getElementById("date");
const topicInput = document.getElementById("topic");
const dateHint = document.getElementById("date-hint");
const topicHint = document.getElementById("topic-hint");

// Today's date as "YYYY-MM-DD" in the tutor's own time zone.
function todayString() {
  const now = new Date();
  const month = String(now.getMonth() + 1).padStart(2, "0");
  const day = String(now.getDate()).padStart(2, "0");
  return `${now.getFullYear()}-${month}-${day}`;
}

function showHint(input, hint, message) {
  hint.textContent = message;
  hint.classList.toggle("bad", message !== "");
  input.classList.toggle("invalid", message !== "");
  return message === "";
}

function checkDate() {
  const value = dateInput.value; // "" if empty or not a full date
  if (value === "") return showHint(dateInput, dateHint, "Choose the lesson date.");
  // Dates in YYYY-MM-DD format can be compared as strings.
  if (value > todayString()) return showHint(dateInput, dateHint, "The lesson date cannot be in the future.");
  return showHint(dateInput, dateHint, "");
}

function checkTopic() {
  const ok = topicInput.value.trim() !== "";
  return showHint(topicInput, topicHint, ok ? "" : "Write the lesson topic.");
}

if (lessonForm) {
  dateInput.addEventListener("input", checkDate);
  topicInput.addEventListener("input", checkTopic);
  lessonForm.addEventListener("submit", (event) => {
    const allOk = [checkDate(), checkTopic()].every(Boolean);
    if (!allOk) event.preventDefault();
  });
}

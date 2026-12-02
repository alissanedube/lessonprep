// Live filter: hide the student cards that do not match the name typed,
// the language selected, or the recurring difficulty selected.
// Runs in the browser, no page reload.

const search = document.getElementById("search");
const languageFilter = document.getElementById("language-filter");
const difficultyFilter = document.getElementById("difficulty-filter");
const cards = document.querySelectorAll(".student-card");
const count = document.getElementById("student-count");
const noResults = document.getElementById("no-results");

function applyFilters() {
  const query = search.value.trim().toLowerCase();
  const language = languageFilter.value; // "" means all languages
  const difficulty = difficultyFilter.value; // "" means any
  let visible = 0;

  cards.forEach((card) => {
    // data-name and data-language are set in lower case by the template.
    const nameOk = card.dataset.name.includes(query);
    const languageOk = language === "" || card.dataset.language === language;
    // data-difficulties is "past tense|noun gender": split it into a list.
    const tags = card.dataset.difficulties ? card.dataset.difficulties.split("|") : [];
    const difficultyOk = difficulty === "" || tags.includes(difficulty);
    const match = nameOk && languageOk && difficultyOk;
    card.hidden = !match;
    if (match) visible++;
  });

  count.textContent = visible;
  noResults.hidden = visible > 0;
}

// The filters only exist when the tutor has at least one student.
if (search && languageFilter && difficultyFilter) {
  search.addEventListener("input", applyFilters);
  languageFilter.addEventListener("change", applyFilters);
  difficultyFilter.addEventListener("change", applyFilters);
}

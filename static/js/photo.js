// Check the chosen photo before uploading it: right type and not too big.
// The server checks the real content of the file again.

const photoForm = document.getElementById("photo-form");
const photoInput = document.getElementById("photo");
const photoHint = document.getElementById("photo-hint");
const ALLOWED = ["image/jpeg", "image/png", "image/webp"];

function checkPhoto() {
  const file = photoInput.files[0];
  const maxMb = Number(photoInput.dataset.maxMb);
  let message = "";
  if (!file) {
    message = "Choose a photo first.";
  } else if (!ALLOWED.includes(file.type)) {
    message = "The photo must be a JPEG, PNG or WebP image.";
  } else if (file.size > maxMb * 1024 * 1024) {
    message = `The photo is too large (max ${maxMb} MB).`;
  }
  if (message) {
    photoHint.textContent = message;
    photoHint.classList.add("bad");
  } else {
    photoHint.textContent = `${file.name} is ready to upload.`;
    photoHint.classList.remove("bad");
  }
  return message === "";
}

if (photoForm) {
  photoInput.addEventListener("change", checkPhoto);
  photoForm.addEventListener("submit", (event) => {
    if (!checkPhoto()) event.preventDefault();
  });
}

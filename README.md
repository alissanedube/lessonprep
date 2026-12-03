# LessonPrep

LessonPrep helps independent language tutors prepare personalized lessons
faster by bringing each student's goals, recurring difficulties, and next
steps into one private view.

SOEN 287 — Course Project, Fall 2026
Alissane Dube 40375727

## Tech stack
- Back end: Python 3 + Flask
- Front end: HTML5, CSS (Flexbox/Grid, responsive), vanilla JavaScript
- Storage: JSON files in `data/` (no SQL database)
- Authentication: Flask sessions, passwords hashed with Werkzeug (`generate_password_hash`)

## Features
**Public (no account needed)**
- Landing page
- Public tutor profile (`/tutor/<id>`): photo, "About me", each language with its own CEFR levels,
  teaching approach, and a trial-lesson request form
- Profile photo upload: JPEG, PNG or WebP only (checked from the file content), 2 MB max

**Accounts**
- Sign up, log in, log out; passwords hashed with Werkzeug (scrypt)
- Session cookie is `HttpOnly` and `SameSite=Lax`; log out is a POST

**Private workspace (logged-in tutor only, own data only)**
- Students: create, read, edit, delete (deleting also removes their lessons and plan)
- Dated lesson notes: topic, progress, difficulties, action for next time
- Difficulty tags: an *active* difficulty seen in **2 or more lessons** is highlighted
  as recurring; the tutor can see which lessons triggered it and mark it resolved
- "Prepare next lesson" page: the student's goal, the last lesson and the action
  promised, recurring difficulties, and an editable plan (focus, activity, ready)
- Dashboard: plan status per student, trial requests, public profile editor

**Client-side JavaScript (DOM)**
- Live validation of the sign-up form and of the lesson form (no future dates)
- Live student filter by name, language and recurring difficulty
- "Use as focus" buttons on the preparation page
- Confirmation before deleting a student or a lesson

**Server side**
- Every form is validated again on the server; invalid or missing input never crashes the app
- Every student route checks that the student belongs to the logged-in tutor (404 otherwise)

## Setup and run
```bash
# 1. Create and activate a virtual environment
python -m venv venv
# macOS / Linux
source venv/bin/activate
# Windows
venv\Scripts\activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Create your .env file
cp .env.example .env          # Windows: copy .env.example .env
# then replace SECRET_KEY with the output of:
python -c "import secrets; print(secrets.token_hex(32))"

# 4. (Optional) create a demo tutor with fictional students and lessons
python seed.py          # account: demo@lessonprep.test, password asked in the terminal

# 5. Run
python app.py
```
Open http://127.0.0.1:5000 in your browser.

Make sure `FLASK_DEBUG=0` in `.env` for the demo ("production") run.

## Tests
```bash
python -m unittest discover tests
```
The tests use a temporary data folder. They check password hashing, protected
routes, per-tutor isolation (another tutor gets 404), server-side validation,
HTML escaping on the public page, and the 2-lessons rule.

## Data layout
```
data/tutors.json              every tutor: account + public profile
data/tutors/<tutor_id>.json   one tutor's private data:
                              students, lessons, plans, trial requests
data/photos/<tutor_id>.<ext>  the tutor's profile photo (jpg, png or webp)
```

## Project structure
```
app.py            routes, validation, authentication, authorization
storage.py        reads and writes the JSON files (only file that touches the disk)
prep.py           the preparation rule (recurring difficulties), no Flask, no files
seed.py           creates a demo tutor with fictional data
tests/            automated tests (unittest)
templates/        HTML pages (Jinja templates)
static/css/       stylesheet
static/js/        client-side JavaScript
data/             JSON data, created at runtime (not committed)
```

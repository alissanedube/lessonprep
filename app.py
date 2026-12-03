"""LessonPrep — lesson preparation for independent language tutors.

Final version:
  - public landing page
  - public tutor profile with a trial-lesson request form (no account needed)
  - registration, login, logout (hashed passwords, sessions)
  - protected dashboard: the tutor's own students, profile and trial requests
  - students: create, read, update, delete
  - dated lesson notes with difficulty tags
  - "Prepare next lesson" page: goal, last lesson, recurring difficulties, plan
"""
import os
import re
from datetime import date
from functools import wraps

from dotenv import load_dotenv
from flask import (Flask, abort, flash, redirect, render_template, request, send_file,
                   session, url_for)
from werkzeug.security import check_password_hash, generate_password_hash

import prep
import storage

load_dotenv()  # reads SECRET_KEY and FLASK_DEBUG from the .env file

app = Flask(__name__)

# The secret key signs the session cookie. It comes from the environment,
# never from the source code. Without it, the app refuses to start.
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY")
if not app.config["SECRET_KEY"]:
    raise RuntimeError("SECRET_KEY is missing. Copy .env.example to .env and set it.")

# Session cookie hardening: JavaScript cannot read it, and it is not sent
# on requests coming from other websites.
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

# Largest request accepted (a profile photo): bigger requests get a 413 error.
MAX_PHOTO_MB = 2
app.config["MAX_CONTENT_LENGTH"] = MAX_PHOTO_MB * 1024 * 1024

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
LEVELS = ["A1", "A2", "B1", "B2", "C1", "C2"]
# CEFR level names, so "B1" is understandable to a visitor.
LEVEL_NAMES = {
    "A1": "Beginner", "A2": "Elementary",
    "B1": "Intermediate", "B2": "Upper intermediate",
    "C1": "Advanced", "C2": "Proficient",
}
MAX_TAUGHT_LANGUAGES = 3  # rows in the "Languages and levels" form


@app.context_processor
def level_names():
    """Make LEVEL_NAMES available in every template."""
    return {"level_names": LEVEL_NAMES}


# ---------- Helpers ----------

def login_required(view):
    """Decorator: send visitors who are not logged in to the login page."""
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "tutor_id" not in session:
            flash("Please log in first.", "error")
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped


def field(name):
    """Read a form field safely: missing fields become "" instead of crashing."""
    return (request.form.get(name) or "").strip()


def teaching_rows(profile):
    """The tutor's languages, each with its own levels:
    [{"language": "French", "levels": ["A2", "B1"]}, ...]

    Profiles saved before this change had one "languages" text and one
    list of levels for all languages: show them as a single row."""
    if "teaching" in profile:
        return profile["teaching"]
    if profile.get("languages"):
        return [{"language": profile["languages"], "levels": profile.get("levels", [])}]
    return []


def valid_email(email):
    return bool(EMAIL_RE.match(email)) and len(email) <= 120


def owned_student_or_404(student_id):
    """Authorization check used by every student route.
    The student is looked up ONLY in the logged-in tutor's own file,
    so an id belonging to another tutor gives 404, never their data."""
    student = storage.get_student(session["tutor_id"], student_id)
    if student is None:
        abort(404)
    return student


def read_student_form():
    """Read and validate the student form (used by add AND edit)."""
    data = {
        "name": field("name"),
        "language": field("language"),
        "level": field("level"),
        "goal": field("goal"),
    }
    errors = []
    if not 1 <= len(data["name"]) <= 60:
        errors.append("Student name is required (max 60 characters).")
    if not 1 <= len(data["language"]) <= 40:
        errors.append("Language is required (max 40 characters).")
    if data["level"] not in LEVELS:
        errors.append("Choose a level between A1 and C2.")
    if len(data["goal"]) > 200:
        errors.append("Learning goal must be 200 characters or less.")
    return data, errors


def parse_lesson_date(text):
    """Return (date_string, error). The date must be a real date
    in YYYY-MM-DD format and cannot be in the future."""
    try:
        day = date.fromisoformat(text)
    except ValueError:
        return None, "Enter a valid lesson date."
    if day > date.today():
        return None, "The lesson date cannot be in the future."
    if day.year < 2000:
        return None, "The lesson date is too far in the past."
    return day.isoformat(), None


def flash_all(errors):
    for e in errors:
        flash(e, "error")


# ---------- Public pages ----------

@app.route("/")
def index():
    return render_template("index.html")


@app.route("/tutor/<tutor_id>", methods=["GET", "POST"])
def public_profile(tutor_id):
    """The tutor's public front door. Anyone can view it and send a
    trial-lesson request; nothing private is shown here."""
    tutor = storage.find_tutor_by_id(tutor_id)
    if tutor is None:
        abort(404)

    if request.method == "POST":
        name = field("name")
        email = field("email").lower()
        message = field("message")

        errors = []
        if not 1 <= len(name) <= 60:
            errors.append("Please enter your name (max 60 characters).")
        if not valid_email(email):
            errors.append("Please enter a valid email address.")
        if not 1 <= len(message) <= 1000:
            errors.append("Please write a short message (max 1000 characters).")

        if errors:
            for e in errors:
                flash(e, "error")
            return render_template("profile_public.html", tutor=tutor,
                                   teaching=teaching_rows(tutor["profile"]),
                                   form={"name": name, "email": email, "message": message}), 400

        storage.add_trial_request(tutor["id"], name, email, message)
        flash(f"Thanks! {tutor['name']} will contact you soon.", "success")
        return redirect(url_for("public_profile", tutor_id=tutor["id"]))

    return render_template("profile_public.html", tutor=tutor,
                           teaching=teaching_rows(tutor["profile"]), form={})


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "GET":
        return render_template("register.html", form={})

    name = field("name")
    email = field("email").lower()
    password = request.form.get("password") or ""
    confirm = request.form.get("confirm") or ""

    # Server-side validation: the browser checks can be bypassed,
    # so every rule is checked again here.
    errors = []
    if not 1 <= len(name) <= 60:
        errors.append("Name is required (max 60 characters).")
    if not valid_email(email):
        errors.append("Enter a valid email address.")
    if len(password) < 8:
        errors.append("Password must be at least 8 characters.")
    if password != confirm:
        errors.append("Passwords do not match.")

    if not errors:
        tutor = storage.create_tutor(name, email, generate_password_hash(password))
        if tutor is None:
            errors.append("An account with this email already exists.")
        else:
            session.clear()
            session["tutor_id"] = tutor["id"]
            flash(f"Welcome to LessonPrep, {tutor['name']}!", "success")
            return redirect(url_for("dashboard"))

    for e in errors:
        flash(e, "error")
    # Send back what was typed (except passwords) so the user does not retype it.
    return render_template("register.html", form={"name": name, "email": email}), 400


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "GET":
        return render_template("login.html", form={})

    email = field("email").lower()
    password = request.form.get("password") or ""
    tutor = storage.find_tutor_by_email(email)

    # Same message whether the email or the password is wrong,
    # so an attacker cannot discover which emails have accounts.
    if tutor is None or not check_password_hash(tutor["password_hash"], password):
        flash("Incorrect email or password.", "error")
        return render_template("login.html", form={"email": email}), 401

    session.clear()  # start a fresh session at login
    session["tutor_id"] = tutor["id"]
    return redirect(url_for("dashboard"))


@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    flash("You are logged out.", "success")
    return redirect(url_for("index"))


# ---------- Protected pages ----------

@app.route("/dashboard")
@login_required
def dashboard():
    tutor = storage.find_tutor_by_id(session["tutor_id"])
    if tutor is None:  # account no longer exists
        session.clear()
        return redirect(url_for("login"))
    students = storage.list_students(tutor["id"])
    lessons = storage.list_all_lessons(tutor["id"])
    plans = {p["student_id"]: p for p in storage.list_plans(tutor["id"])}

    # For each student: recurring difficulties, last lesson date, plan status.
    overview = {}
    for s in students:
        mine = [l for l in lessons if l["student_id"] == s["id"]]
        overview[s["id"]] = {
            "recurring": [d["tag"] for d in
                          prep.recurring_difficulties(mine, s.get("resolved", []))],
            "last_date": max((l["date"] for l in mine), default=None),
            "plan": plans.get(s["id"]),
        }

    languages = sorted({s["language"] for s in students}, key=str.lower)
    all_recurring = sorted({t for o in overview.values() for t in o["recurring"]})
    need_plan = sum(1 for o in overview.values() if not (o["plan"] and o["plan"]["ready"]))
    return render_template(
        "dashboard.html",
        tutor=tutor,
        students=students,
        overview=overview,
        languages=languages,
        all_recurring=all_recurring,
        need_plan=need_plan,
        requests=storage.list_trial_requests(tutor["id"]),
        levels=LEVELS,
        teaching=teaching_rows(tutor["profile"]),
        max_taught=MAX_TAUGHT_LANGUAGES,
        max_photo_mb=MAX_PHOTO_MB,
    )


@app.route("/students", methods=["POST"])
@login_required
def add_student():
    data, errors = read_student_form()
    if errors:
        flash_all(errors)
    else:
        # The owner comes from the session, not from the form:
        # a tutor cannot create a student in someone else's workspace.
        storage.create_student(session["tutor_id"], data["name"], data["language"],
                               data["level"], data["goal"])
        flash(f"{data['name']} was added.", "success")
    return redirect(url_for("dashboard"))


@app.route("/students/<student_id>")
@login_required
def student_page(student_id):
    student = owned_student_or_404(student_id)
    lessons = storage.list_lessons(session["tutor_id"], student_id)
    return render_template(
        "student.html",
        student=student,
        lessons=lessons,
        difficulties=prep.all_difficulties(lessons, student.get("resolved", [])),
        plan=storage.get_plan(session["tutor_id"], student_id),
        levels=LEVELS,
        today=date.today().isoformat(),
    )


@app.route("/students/<student_id>/edit", methods=["POST"])
@login_required
def edit_student(student_id):
    owned_student_or_404(student_id)
    data, errors = read_student_form()
    if errors:
        flash_all(errors)
    else:
        storage.update_student(session["tutor_id"], student_id, data["name"],
                               data["language"], data["level"], data["goal"])
        flash("Student updated.", "success")
    return redirect(url_for("student_page", student_id=student_id))


@app.route("/students/<student_id>/delete", methods=["POST"])
@login_required
def delete_student(student_id):
    student = owned_student_or_404(student_id)
    storage.delete_student(session["tutor_id"], student_id)
    flash(f"{student['name']} and their lessons were deleted.", "success")
    return redirect(url_for("dashboard"))


# ---------- Lessons and difficulties ----------

@app.route("/students/<student_id>/lessons", methods=["POST"])
@login_required
def add_lesson(student_id):
    owned_student_or_404(student_id)
    lesson_date, date_error = parse_lesson_date(field("date"))
    topic = field("topic")
    progress = field("progress")
    next_action = field("next_action")
    difficulties, tag_error = prep.parse_difficulties(field("difficulties"))

    errors = [e for e in (date_error, tag_error) if e]
    if not 1 <= len(topic) <= 100:
        errors.append("Topic is required (max 100 characters).")
    if len(progress) > 500:
        errors.append("Progress: max 500 characters.")
    if len(next_action) > 200:
        errors.append("Next action: max 200 characters.")

    if errors:
        flash_all(errors)
    else:
        storage.create_lesson(session["tutor_id"], student_id, lesson_date, topic,
                              progress, difficulties, next_action)
        # The previous plan was for this lesson: it has now been used.
        storage.clear_plan(session["tutor_id"], student_id)
        flash("Lesson saved.", "success")
    return redirect(url_for("student_page", student_id=student_id))


@app.route("/students/<student_id>/lessons/<lesson_id>/delete", methods=["POST"])
@login_required
def delete_lesson(student_id, lesson_id):
    owned_student_or_404(student_id)
    if not storage.delete_lesson(session["tutor_id"], student_id, lesson_id):
        abort(404)
    flash("Lesson deleted.", "success")
    return redirect(url_for("student_page", student_id=student_id))


@app.route("/students/<student_id>/difficulties", methods=["POST"])
@login_required
def update_difficulty(student_id):
    """Mark a difficulty resolved, or make it active again."""
    owned_student_or_404(student_id)
    tag = field("tag").lower()
    action = field("action")
    if not tag or len(tag) > prep.MAX_TAG_LENGTH or action not in ("resolve", "reopen"):
        abort(400)
    storage.set_difficulty_resolved(session["tutor_id"], student_id, tag,
                                    resolved=(action == "resolve"))
    flash(f"“{tag}” marked as {'resolved' if action == 'resolve' else 'active'}.",
          "success")
    # Go back to the page the tutor came from (student page or prepare page).
    if field("back") == "prepare":
        return redirect(url_for("prepare", student_id=student_id))
    return redirect(url_for("student_page", student_id=student_id))


# ---------- Prepare next lesson ----------

@app.route("/students/<student_id>/prepare")
@login_required
def prepare(student_id):
    """Everything needed to decide what to teach this student next,
    on one page: goal, last lesson, recurring difficulties, plan."""
    student = owned_student_or_404(student_id)
    lessons = storage.list_lessons(session["tutor_id"], student_id)
    return render_template(
        "prepare.html",
        student=student,
        last_lesson=lessons[0] if lessons else None,
        recurring=prep.recurring_difficulties(lessons, student.get("resolved", [])),
        plan=storage.get_plan(session["tutor_id"], student_id),
    )


@app.route("/students/<student_id>/plan", methods=["POST"])
@login_required
def save_plan(student_id):
    owned_student_or_404(student_id)
    focus = field("focus")
    activity = field("activity")
    ready = request.form.get("ready") == "yes"

    errors = []
    if not 1 <= len(focus) <= 100:
        errors.append("Choose a focus for the next lesson (max 100 characters).")
    if len(activity) > 1000:
        errors.append("Activity plan: max 1000 characters.")

    if errors:
        flash_all(errors)
    else:
        storage.save_plan(session["tutor_id"], student_id, focus, activity, ready)
        flash("Plan saved." + (" Marked as ready." if ready else ""), "success")
    return redirect(url_for("prepare", student_id=student_id))


@app.route("/profile", methods=["POST"])
@login_required
def edit_profile():
    """The form has 3 rows: language_1 + levels_1, language_2 + levels_2, ...
    Each language gets its own levels, so "French A2-C1, Spanish B1-B2"
    is clear. Empty rows are ignored."""
    about = field("about")
    philosophy = field("philosophy")
    teaching = []
    errors = []
    for i in range(1, MAX_TAUGHT_LANGUAGES + 1):
        language = field(f"language_{i}")
        # getlist returns every checked box; keep only real levels, in order.
        picked = request.form.getlist(f"levels_{i}")
        levels = [lvl for lvl in LEVELS if lvl in picked]
        if not language and not levels:
            continue  # empty row
        if not language:
            errors.append(f"Row {i}: write the language for the levels you checked.")
        elif len(language) > 40:
            errors.append(f"Row {i}: language name is too long (max 40 characters).")
        elif not levels:
            errors.append(f"Check at least one level for {language}.")
        elif language.lower() in [t["language"].lower() for t in teaching]:
            errors.append(f"{language} is listed twice.")
        else:
            teaching.append({"language": language, "levels": levels})
    if len(about) > 1000:
        errors.append("About me: max 1000 characters.")
    if len(philosophy) > 500:
        errors.append("Teaching philosophy: max 500 characters.")

    if errors:
        flash_all(errors)
    else:
        storage.update_profile(session["tutor_id"], teaching, philosophy, about)
        flash("Public profile saved.", "success")
    return redirect(url_for("dashboard"))


@app.route("/profile/photo", methods=["POST"])
@login_required
def edit_photo():
    """Upload or remove the tutor's profile photo."""
    tutor_id = session["tutor_id"]
    if field("action") == "remove":
        storage.delete_photo(tutor_id)
        flash("Photo removed.", "success")
        return redirect(url_for("dashboard"))

    upload = request.files.get("photo")
    if upload is None or upload.filename == "":
        flash("Choose a photo first.", "error")
        return redirect(url_for("dashboard"))

    data = upload.read()
    ext = storage.detect_image_type(data)
    if ext is None:
        flash("The photo must be a JPEG, PNG or WebP image.", "error")
    else:
        storage.save_photo(tutor_id, data, ext)
        flash("Photo saved.", "success")
    return redirect(url_for("dashboard"))


@app.route("/photo/<tutor_id>")
def tutor_photo(tutor_id):
    """Public: the photo shown on the tutor's profile page."""
    found = storage.photo_file(tutor_id)
    if found is None:
        abort(404)
    path, mimetype = found
    response = send_file(path, mimetype=mimetype)
    # The browser must trust our image type and never guess another one.
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


# ---------- Errors ----------

@app.errorhandler(400)
def bad_request(_e):
    return render_template("error.html", message="This request is not valid."), 400


@app.errorhandler(413)
def too_large(_e):
    flash(f"The photo is too large (max {MAX_PHOTO_MB} MB).", "error")
    return redirect(url_for("dashboard"))


@app.errorhandler(404)
def not_found(_e):
    return render_template("error.html", message="Page not found."), 404


@app.errorhandler(405)
def bad_method(_e):
    return render_template("error.html", message="This action is not allowed."), 405


if __name__ == "__main__":
    # Debug mode only if FLASK_DEBUG=1 in .env — never on in "production".
    app.run(debug=os.environ.get("FLASK_DEBUG") == "1")

"""Create a demo tutor with FICTIONAL students and lessons, for the live demo.

    python seed.py

Account created: demo@lessonprep.test
The password is read from the DEMO_PASSWORD environment variable, or asked
in the terminal: no password is written in the source code.
If the demo account already exists, it is left as is.
"""
import getpass
import os
from datetime import date, timedelta

from dotenv import load_dotenv
from werkzeug.security import generate_password_hash

import storage

DEMO_EMAIL = "demo@lessonprep.test"


def days_ago(n):
    return (date.today() - timedelta(days=n)).isoformat()


def main():
    load_dotenv()
    if storage.find_tutor_by_email(DEMO_EMAIL):
        print(f"{DEMO_EMAIL} already exists, nothing to do.")
        return

    password = os.environ.get("DEMO_PASSWORD") or getpass.getpass("Demo password (8+ characters): ")
    if len(password) < 8:
        print("Password too short.")
        return

    tutor = storage.create_tutor("Camille Martin", DEMO_EMAIL, generate_password_hash(password))
    tid = tutor["id"]
    storage.update_profile(
        tid,
        [{"language": "French", "levels": ["A2", "B1", "B2", "C1"]},
         {"language": "Spanish", "levels": ["B1", "B2"]}],
        "Mistakes are how we learn. Every lesson starts from your own goal "
        "and from what we noticed last time.",
        about="I have taught French and Spanish online for six years, to adults "
              "and teenagers. I grew up in Montreal speaking both languages, I studied "
              "linguistics, and I help students prepare for the DELF and DELE exams.")

    lucas = storage.create_student(tid, "Lucas", "French", "B1",
                                   "Speak confidently with friends")
    storage.create_lesson(tid, lucas["id"], days_ago(14), "Telling a story about the weekend",
                          "Good vocabulary, hesitant with verbs.",
                          ["past tense", "liaison"], "Review passé composé vs imparfait")
    storage.create_lesson(tid, lucas["id"], days_ago(7), "Planning a trip with friends",
                          "More fluent, still avoids the past.",
                          ["past tense"], "Prepare a group conversation exercise")

    sofia = storage.create_student(tid, "Sofia", "French", "A2", "Pass the DELF A2 exam")
    storage.create_lesson(tid, sofia["id"], days_ago(10), "Describing my family",
                          "", ["noun gender", "articles"], "Article quiz")
    storage.create_lesson(tid, sofia["id"], days_ago(3), "At the restaurant",
                          "Article quiz done: 8/10.", ["noun gender"], "Role-play ordering food")
    storage.save_plan(tid, sofia["id"], "noun gender",
                      "Sort 20 food words by gender, then role-play ordering.", True)

    storage.create_student(tid, "Daniel", "Spanish", "B2", "Prepare a job interview")

    print(f"Demo tutor created: {DEMO_EMAIL}")
    print(f"Public profile: /tutor/{tid}")


if __name__ == "__main__":
    main()

import os
import sqlite3
from pathlib import Path
from flask import Flask, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash

DB_PATH = Path("student_results.db")

app = Flask(__name__)
app.secret_key = "change-this-secret-key"  # replace in production


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    if not DB_PATH.exists():
        conn = get_db()
        with app.open_resource("schema.sql", mode="r") as f:
            conn.executescript(f.read())
        # Seed default data: 1 lecturer and 10 subjects
        conn.execute(
            "INSERT INTO lecturers (username, password_hash, name) VALUES (?, ?, ?)",
            ("admin", generate_password_hash("admin123"), "Admin Lecturer"),
        )
        default_subjects = [
            ("MAT301", "Mathematics-III"),
            ("CSE301", "Data Structures"),
            ("CSE302", "Algorithms"),
            ("ECE301", "Digital Electronics"),
            ("ME301", "Mechanics"),
            ("CSE303", "Operating Systems"),
            ("CSE304", "DBMS"),
            ("CSE305", "Computer Networks"),
            ("CSE306", "Software Engineering"),
            ("CSE307", "Web Technologies"),
        ]
        conn.executemany(
            "INSERT INTO subjects (code, name) VALUES (?, ?)", default_subjects
        )
        conn.commit()
        conn.close()


@app.context_processor
def inject_globals():
    return {"logged_student": session.get("student_id"), "logged_lecturer": session.get("lecturer_id")}


@app.route("/")
def index():
    return render_template("index.html")


# Student auth
@app.route("/login/student", methods=["GET", "POST"])
def login_student():
    if request.method == "POST":
        usn = request.form.get("usn", "").strip().upper()
        name = request.form.get("name", "").strip()
        conn = get_db()
        cur = conn.execute("SELECT id FROM students WHERE usn=? AND name=?", (usn, name))
        row = cur.fetchone()
        if row:
            session.clear()
            session["student_id"] = row["id"]
            return redirect(url_for("student_dashboard"))
        flash("Invalid USN or Name")
    return render_template("login_student.html")


@app.route("/logout/student")
def logout_student():
    session.pop("student_id", None)
    return redirect(url_for("index"))


# Lecturer auth
@app.route("/login/lecturer", methods=["GET", "POST"])
def login_lecturer():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        conn = get_db()
        cur = conn.execute("SELECT id, password_hash FROM lecturers WHERE username=?", (username,))
        row = cur.fetchone()
        if row and check_password_hash(row["password_hash"], password):
            session.clear()
            session["lecturer_id"] = row["id"]
            return redirect(url_for("lecturer_dashboard"))
        flash("Invalid credentials")
    return render_template("login_lecturer.html")


@app.route("/logout/lecturer")
def logout_lecturer():
    session.pop("lecturer_id", None)
    return redirect(url_for("index"))


def require_student():
    if not session.get("student_id"):
        return redirect(url_for("login_student"))
    return None


def require_lecturer():
    if not session.get("lecturer_id"):
        return redirect(url_for("login_lecturer"))
    return None


@app.route("/student/dashboard")
def student_dashboard():
    guard = require_student()
    if guard:
        return guard
    student_id = session["student_id"]
    conn = get_db()
    stu = conn.execute("SELECT * FROM students WHERE id=?", (student_id,)).fetchone()
    subjects = conn.execute("SELECT * FROM subjects ORDER BY id").fetchall()
    results = []
    for subj in subjects:
        ia_rows = conn.execute(
            "SELECT ia_number, score, max_score FROM ia_marks WHERE student_id=? AND subject_id=? ORDER BY ia_number",
            (student_id, subj["id"]),
        ).fetchall()
        assignments = conn.execute(
            "SELECT assignment_number, score, max_score FROM assignments WHERE student_id=? AND subject_id=? ORDER BY assignment_number",
            (student_id, subj["id"]),
        ).fetchall()
        att = conn.execute(
            "SELECT percentage FROM attendance WHERE student_id=? AND subject_id=?",
            (student_id, subj["id"]),
        ).fetchone()

        ia_scores = [r["score"] or 0 for r in ia_rows]
        ia_maxes = [r["max_score"] or 0 for r in ia_rows]
        # best two obtained
        top_two_scores = sorted(ia_scores, reverse=True)[:2]
        top_two_maxes = sorted(ia_maxes, reverse=True)[:2]
        total_ia_obt = sum(top_two_scores)
        total_ia_max = sum(top_two_maxes)

        total_ass_obt = sum([(r["score"] or 0) for r in assignments])
        total_ass_max = sum([(r["max_score"] or 0) for r in assignments])

        grand_total_obt = total_ia_obt + total_ass_obt
        grand_total_max = total_ia_max + total_ass_max

        results.append({
            "subject": subj,
            "ias": ia_rows,
            "assignments": assignments,
            "attendance": att["percentage"] if att else None,
            "total_ia": (total_ia_obt, total_ia_max),
            "total_assignments": (total_ass_obt, total_ass_max),
            "grand_total": (grand_total_obt, grand_total_max),
        })
    return render_template("student_dashboard.html", student=stu, results=results)


@app.route("/student/result/<int:subject_id>")
def student_view_result(subject_id):
    guard = require_student()
    if guard:
        return guard
    student_id = session["student_id"]
    conn = get_db()
    subj = conn.execute("SELECT * FROM subjects WHERE id=?", (subject_id,)).fetchone()
    ia_rows = conn.execute(
        "SELECT ia_number, score, max_score FROM ia_marks WHERE student_id=? AND subject_id=? ORDER BY ia_number",
        (student_id, subject_id),
    ).fetchall()
    assignments = conn.execute(
        "SELECT assignment_number, score, max_score FROM assignments WHERE student_id=? AND subject_id=? ORDER BY assignment_number",
        (student_id, subject_id),
    ).fetchall()
    att = conn.execute(
        "SELECT percentage FROM attendance WHERE student_id=? AND subject_id=?",
        (student_id, subject_id),
    ).fetchone()

    ia_scores = [r["score"] or 0 for r in ia_rows]
    ia_maxes = [r["max_score"] or 0 for r in ia_rows]
    top_two_scores = sorted(ia_scores, reverse=True)[:2]
    top_two_maxes = sorted(ia_maxes, reverse=True)[:2]
    total_ia_obt = sum(top_two_scores)
    total_ia_max = sum(top_two_maxes)
    total_ass_obt = sum([(r["score"] or 0) for r in assignments])
    total_ass_max = sum([(r["max_score"] or 0) for r in assignments])
    grand_total_obt = total_ia_obt + total_ass_obt
    grand_total_max = total_ia_max + total_ass_max

    return render_template(
        "view_result.html",
        subject=subj,
        ias=ia_rows,
        assignments=assignments,
        attendance=att["percentage"] if att else None,
        total_ia=(total_ia_obt, total_ia_max),
        total_assignments=(total_ass_obt, total_ass_max),
        grand_total=(grand_total_obt, grand_total_max),
        back_url=url_for("student_dashboard"),
    )


@app.route("/lecturer/dashboard")
def lecturer_dashboard():
    guard = require_lecturer()
    if guard:
        return guard
    conn = get_db()
    students = conn.execute("SELECT * FROM students ORDER BY usn").fetchall()
    subjects = conn.execute("SELECT * FROM subjects ORDER BY id").fetchall()
    return render_template("lecturer_dashboard.html", students=students, subjects=subjects)


@app.route("/lecturer/view_result/<int:student_id>/<int:subject_id>")
def lecturer_view_result(student_id, subject_id):
    guard = require_lecturer()
    if guard:
        return guard
    conn = get_db()
    subj = conn.execute("SELECT * FROM subjects WHERE id=?", (subject_id,)).fetchone()
    ia_rows = conn.execute(
        "SELECT ia_number, score, max_score FROM ia_marks WHERE student_id=? AND subject_id=? ORDER BY ia_number",
        (student_id, subject_id),
    ).fetchall()
    assignments = conn.execute(
        "SELECT assignment_number, score, max_score FROM assignments WHERE student_id=? AND subject_id=? ORDER BY assignment_number",
        (student_id, subject_id),
    ).fetchall()
    att = conn.execute(
        "SELECT percentage FROM attendance WHERE student_id=? AND subject_id=?",
        (student_id, subject_id),
    ).fetchone()
    ia_scores = [r["score"] or 0 for r in ia_rows]
    ia_maxes = [r["max_score"] or 0 for r in ia_rows]
    top_two_scores = sorted(ia_scores, reverse=True)[:2]
    top_two_maxes = sorted(ia_maxes, reverse=True)[:2]
    total_ia_obt = sum(top_two_scores)
    total_ia_max = sum(top_two_maxes)
    total_ass_obt = sum([(r["score"] or 0) for r in assignments])
    total_ass_max = sum([(r["max_score"] or 0) for r in assignments])
    grand_total_obt = total_ia_obt + total_ass_obt
    grand_total_max = total_ia_max + total_ass_max
    return render_template(
        "view_result.html",
        subject=subj,
        ias=ia_rows,
        assignments=assignments,
        attendance=att["percentage"] if att else None,
        total_ia=(total_ia_obt, total_ia_max),
        total_assignments=(total_ass_obt, total_ass_max),
        grand_total=(grand_total_obt, grand_total_max),
        back_url=url_for("lecturer_dashboard"),
    )


@app.route("/lecturer/students", methods=["GET", "POST"])
def manage_students():
    guard = require_lecturer()
    if guard:
        return guard
    conn = get_db()
    if request.method == "POST":
        action = request.form.get("action")
        if action == "add":
            usn = request.form.get("usn", "").strip().upper()
            name = request.form.get("name", "").strip()
            branch = request.form.get("branch", "").strip()
            semester = int(request.form.get("semester", "3") or 3)
            try:
                conn.execute(
                    "INSERT INTO students (usn, name, branch, semester) VALUES (?, ?, ?, ?)",
                    (usn, name, branch, semester),
                )
                conn.commit()
            except sqlite3.IntegrityError:
                flash("USN already exists")
        elif action == "delete":
            sid = int(request.form.get("student_id"))
            conn.execute("DELETE FROM ia_marks WHERE student_id=?", (sid,))
            conn.execute("DELETE FROM assignments WHERE student_id=?", (sid,))
            conn.execute("DELETE FROM attendance WHERE student_id=?", (sid,))
            conn.execute("DELETE FROM students WHERE id=?", (sid,))
            conn.commit()
        elif action == "edit":
            sid = int(request.form.get("student_id"))
            usn = request.form.get("usn", "").strip().upper()
            name = request.form.get("name", "").strip()
            branch = request.form.get("branch", "").strip()
            semester = int(request.form.get("semester", "3") or 3)
            conn.execute(
                "UPDATE students SET usn=?, name=?, branch=?, semester=? WHERE id=?",
                (usn, name, branch, semester, sid),
            )
            conn.commit()
    students = conn.execute("SELECT * FROM students ORDER BY usn").fetchall()
    return render_template("manage_students.html", students=students)


@app.route("/lecturer/lecturers", methods=["GET", "POST"]) 
def manage_lecturers():
    guard = require_lecturer()
    if guard:
        return guard
    conn = get_db()
    current_id = session["lecturer_id"]
    if request.method == "POST":
        action = request.form.get("action")
        if action == "add":
            username = request.form.get("username", "").strip()
            password = request.form.get("password", "")
            name = request.form.get("name", "").strip()
            try:
                conn.execute(
                    "INSERT INTO lecturers (username, password_hash, name) VALUES (?, ?, ?)",
                    (username, generate_password_hash(password), name),
                )
                conn.commit()
            except sqlite3.IntegrityError:
                flash("Username already exists")
        elif action == "delete":
            lid = int(request.form.get("lecturer_id"))
            if lid == current_id:
                flash("Cannot delete currently logged-in lecturer")
            else:
                conn.execute("DELETE FROM lecturers WHERE id=?", (lid,))
                conn.commit()
        elif action == "change_username":
            new_username = request.form.get("new_username", "").strip()
            try:
                conn.execute("UPDATE lecturers SET username=? WHERE id=?", (new_username, current_id))
                conn.commit()
            except sqlite3.IntegrityError:
                flash("Username already exists")
        elif action == "change_password":
            old = request.form.get("old_password", "")
            new = request.form.get("new_password", "")
            row = conn.execute("SELECT password_hash FROM lecturers WHERE id=?", (current_id,)).fetchone()
            if row and check_password_hash(row["password_hash"], old):
                conn.execute(
                    "UPDATE lecturers SET password_hash=? WHERE id=?",
                    (generate_password_hash(new), current_id),
                )
                conn.commit()
            else:
                flash("Old password incorrect")
    lecturers = conn.execute("SELECT * FROM lecturers ORDER BY id").fetchall()
    me = conn.execute("SELECT * FROM lecturers WHERE id=?", (current_id,)).fetchone()
    return render_template("manage_lecturers.html", lecturers=lecturers, me=me)


@app.route("/lecturer/subjects", methods=["GET", "POST"]) 
def manage_subjects():
    guard = require_lecturer()
    if guard:
        return guard
    conn = get_db()
    if request.method == "POST":
        action = request.form.get("action")
        if action == "add":
            code = request.form.get("code", "").strip().upper()
            name = request.form.get("name", "").strip()
            try:
                conn.execute("INSERT INTO subjects (code, name) VALUES (?, ?)", (code, name))
                conn.commit()
            except sqlite3.IntegrityError:
                flash("Subject code exists")
        elif action == "delete":
            sid = int(request.form.get("subject_id"))
            conn.execute("DELETE FROM ia_marks WHERE subject_id=?", (sid,))
            conn.execute("DELETE FROM assignments WHERE subject_id=?", (sid,))
            conn.execute("DELETE FROM attendance WHERE subject_id=?", (sid,))
            conn.execute("DELETE FROM subjects WHERE id=?", (sid,))
            conn.commit()
        elif action == "edit":
            sid = int(request.form.get("subject_id"))
            code = request.form.get("code", "").strip().upper()
            name = request.form.get("name", "").strip()
            conn.execute("UPDATE subjects SET code=?, name=? WHERE id=?", (code, name, sid))
            conn.commit()
    subjects = conn.execute("SELECT * FROM subjects ORDER BY id").fetchall()
    return render_template("manage_subjects.html", subjects=subjects)


@app.route("/lecturer/marks/<int:student_id>/<int:subject_id>", methods=["GET", "POST"]) 
def edit_marks(student_id, subject_id):
    guard = require_lecturer()
    if guard:
        return guard
    conn = get_db()
    if request.method == "POST":
        # IA marks: three entries
        for i in [1, 2, 3]:
            score = request.form.get(f"ia{i}_score")
            max_score = request.form.get(f"ia{i}_max")
            score = float(score) if score not in (None, "") else None
            max_score = float(max_score) if max_score not in (None, "") else None
            row = conn.execute(
                "SELECT id FROM ia_marks WHERE student_id=? AND subject_id=? AND ia_number=?",
                (student_id, subject_id, i),
            ).fetchone()
            if row:
                conn.execute(
                    "UPDATE ia_marks SET score=?, max_score=? WHERE id=?",
                    (score, max_score, row["id"]),
                )
            else:
                conn.execute(
                    "INSERT INTO ia_marks (student_id, subject_id, ia_number, score, max_score) VALUES (?, ?, ?, ?, ?)",
                    (student_id, subject_id, i, score, max_score),
                )
        # Assignments: variable number, passed as arrays
        conn.execute(
            "DELETE FROM assignments WHERE student_id=? AND subject_id=?",
            (student_id, subject_id),
        )
        ass_scores = request.form.getlist("assignment_score[]")
        ass_maxes = request.form.getlist("assignment_max[]")
        for idx, (s, m) in enumerate(zip(ass_scores, ass_maxes), start=1):
            score = float(s) if s not in (None, "") else None
            max_score = float(m) if m not in (None, "") else None
            conn.execute(
                "INSERT INTO assignments (student_id, subject_id, assignment_number, score, max_score) VALUES (?, ?, ?, ?, ?)",
                (student_id, subject_id, idx, score, max_score),
            )
        # Attendance
        att_perc = request.form.get("attendance")
        if att_perc in (None, ""):
            conn.execute(
                "DELETE FROM attendance WHERE student_id=? AND subject_id=?",
                (student_id, subject_id),
            )
        else:
            att_perc = float(att_perc)
            row = conn.execute(
                "SELECT id FROM attendance WHERE student_id=? AND subject_id=?",
                (student_id, subject_id),
            ).fetchone()
            if row:
                conn.execute(
                    "UPDATE attendance SET percentage=? WHERE id=?",
                    (att_perc, row["id"]),
                )
            else:
                conn.execute(
                    "INSERT INTO attendance (student_id, subject_id, percentage) VALUES (?, ?, ?)",
                    (student_id, subject_id, att_perc),
                )
        conn.commit()
        flash("Saved")
        return redirect(url_for("edit_marks", student_id=student_id, subject_id=subject_id))

    stu = conn.execute("SELECT * FROM students WHERE id=?", (student_id,)).fetchone()
    subj = conn.execute("SELECT * FROM subjects WHERE id=?", (subject_id,)).fetchone()
    ia_rows = conn.execute(
        "SELECT ia_number, score, max_score FROM ia_marks WHERE student_id=? AND subject_id=? ORDER BY ia_number",
        (student_id, subject_id),
    ).fetchall()
    ia_map = {r["ia_number"]: r for r in ia_rows}
    assignments = conn.execute(
        "SELECT assignment_number, score, max_score FROM assignments WHERE student_id=? AND subject_id=? ORDER BY assignment_number",
        (student_id, subject_id),
    ).fetchall()
    att = conn.execute(
        "SELECT percentage FROM attendance WHERE student_id=? AND subject_id=?",
        (student_id, subject_id),
    ).fetchone()
    return render_template(
        "edit_marks.html",
        student=stu,
        subject=subj,
        ia1=ia_map.get(1),
        ia2=ia_map.get(2),
        ia3=ia_map.get(3),
        assignments=assignments,
        attendance=att["percentage"] if att else None,
    )


if __name__ == "__main__":
    init_db()
    app.run(host="127.0.0.1", port=5000, debug=False)
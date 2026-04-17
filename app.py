import os
import sqlite3
from functools import wraps
from flask import Flask, render_template, redirect, url_for, request, flash, session, g, abort
from werkzeug.security import generate_password_hash, check_password_hash

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DATABASE = os.path.join(BASE_DIR, "app.db")

app = Flask(__name__)
app.secret_key = "replace-this-with-a-secure-secret"
app.config["DATABASE"] = DATABASE


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
    return g.db


def close_db(e=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


@app.teardown_appcontext
def teardown_db(exception):
    close_db(exception)


def init_db():
    db = get_db()
    db.executescript(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS students (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            course TEXT NOT NULL,
            enrolled_date TEXT NOT NULL
        );
        """
    )
    existing_columns = [row[1] for row in db.execute("PRAGMA table_info(users)").fetchall()]
    if "email" not in existing_columns:
        db.execute("ALTER TABLE users ADD COLUMN email TEXT")
    db.commit()


def login_required(view):
    @wraps(view)
    def wrapped_view(**kwargs):
        if "user_id" not in session:
            flash("Please log in to continue.", "warning")
            return redirect(url_for("login"))
        return view(**kwargs)
    return wrapped_view


def validate_user_form(username, email, password, confirm=None):
    errors = []
    if not username or username.strip() == "":
        errors.append("Username is required.")
    if not email or email.strip() == "":
        errors.append("Email is required.")
    elif "@" not in email or "." not in email:
        errors.append("Enter a valid email address.")
    if not password or len(password) < 6:
        errors.append("Password must be at least 6 characters.")
    if confirm is not None and password != confirm:
        errors.append("Passwords do not match.")
    return errors


def validate_student_form(name, email, course, enrolled_date):
    errors = []
    if not name or name.strip() == "":
        errors.append("Student name is required.")
    if not email or email.strip() == "":
        errors.append("Email is required.")
    if not course or course.strip() == "":
        errors.append("Course is required.")
    if not enrolled_date or enrolled_date.strip() == "":
        errors.append("Enrollment date is required.")
    return errors


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username")
        email = request.form.get("email")
        password = request.form.get("password")
        confirm = request.form.get("confirm_password")
        errors = validate_user_form(username, email, password, confirm)
        if errors:
            for error in errors:
                flash(error, "danger")
            return render_template("register.html")

        db = get_db()
        try:
            db.execute(
                "INSERT INTO users (username, email, password) VALUES (?, ?, ?)",
                (username.strip(), email.strip().lower(), generate_password_hash(password)),
            )
            db.commit()
            flash("Registration successful. Please log in.", "success")
            return redirect(url_for("login"))
        except sqlite3.IntegrityError:
            flash("Username or email already exists. Please choose another.", "danger")

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        identifier = request.form.get("identifier")
        password = request.form.get("password")
        if not identifier or not password:
            flash("Email/Username and password are required.", "danger")
            return render_template("login.html", title="Student Login")

        db = get_db()
        user = db.execute(
            "SELECT * FROM users WHERE username = ? OR email = ?", (identifier.strip(), identifier.strip().lower())
        ).fetchone()
        if user and check_password_hash(user["password"], password):
            session.clear()
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            session["email"] = user["email"]
            flash("Welcome back, {}!".format(user["username"]), "success")
            return redirect(url_for("dashboard"))

        flash("Invalid email/username or password.", "danger")

    return render_template("login.html", title="Student Login")


@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("login"))


@app.route("/dashboard")
@login_required
def dashboard():
    db = get_db()
    student_count = db.execute("SELECT COUNT(*) FROM students").fetchone()[0]
    return render_template("dashboard.html", student_count=student_count)


@app.route("/students")
@login_required
def students():
    db = get_db()
    student_list = db.execute("SELECT * FROM students ORDER BY id DESC").fetchall()
    return render_template("students.html", students=student_list)


@app.route("/add_student", methods=["GET", "POST"])
@login_required
def add_student():
    if request.method == "POST":
        name = request.form.get("name")
        email = request.form.get("email")
        course = request.form.get("course")
        enrolled_date = request.form.get("enrolled_date")
        errors = validate_student_form(name, email, course, enrolled_date)
        if errors:
            for error in errors:
                flash(error, "danger")
            return render_template("student_form.html", student={}, action="Add")

        db = get_db()
        try:
            db.execute(
                "INSERT INTO students (name, email, course, enrolled_date) VALUES (?, ?, ?, ?)",
                (name.strip(), email.strip(), course.strip(), enrolled_date.strip()),
            )
            db.commit()
            flash("Student added successfully.", "success")
            return redirect(url_for("students"))
        except sqlite3.IntegrityError:
            flash("A student with this email already exists.", "danger")

    return render_template("student_form.html", student={}, action="Add")


@app.route("/edit_student/<int:student_id>", methods=["GET", "POST"])
@login_required
def edit_student(student_id):
    db = get_db()
    student = db.execute("SELECT * FROM students WHERE id = ?", (student_id,)).fetchone()
    if student is None:
        abort(404)

    if request.method == "POST":
        name = request.form.get("name")
        email = request.form.get("email")
        course = request.form.get("course")
        enrolled_date = request.form.get("enrolled_date")
        errors = validate_student_form(name, email, course, enrolled_date)
        if errors:
            for error in errors:
                flash(error, "danger")
            return render_template("student_form.html", student=student, action="Edit")

        try:
            db.execute(
                "UPDATE students SET name = ?, email = ?, course = ?, enrolled_date = ? WHERE id = ?",
                (name.strip(), email.strip(), course.strip(), enrolled_date.strip(), student_id),
            )
            db.commit()
            flash("Student updated successfully.", "success")
            return redirect(url_for("students"))
        except sqlite3.IntegrityError:
            flash("A student with this email already exists.", "danger")

    return render_template("student_form.html", student=student, action="Edit")


@app.route("/delete_student/<int:student_id>", methods=["POST"])
@login_required
def delete_student(student_id):
    db = get_db()
    db.execute("DELETE FROM students WHERE id = ?", (student_id,))
    db.commit()
    flash("Student record deleted.", "success")
    return redirect(url_for("students"))


@app.errorhandler(404)
def page_not_found(error):
    return render_template("error.html", title="Page not found", message="The requested page could not be found."), 404


@app.errorhandler(500)
def internal_error(error):
    return render_template("error.html", title="Server error", message="An unexpected error occurred. Please try again later."), 500


if __name__ == "__main__":
    with app.app_context():
        init_db()
    app.run(debug=True)

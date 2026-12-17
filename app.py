"""Flask web application for the Student Management System."""

import os
import re
import secrets
from functools import wraps
from typing import Any, Dict, Optional, Tuple

from flask import (
    Flask,
    abort,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash

import database as db

EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
STUDENT_ID_REGEX = re.compile(r"^[A-Za-z0-9_-]{3,30}$")
PHONE_ALLOWED_REGEX = re.compile(r"^[0-9+\-\s()]{7,20}$")


def create_app(test_config: Optional[Dict[str, Any]] = None) -> Flask:
    """Create and configure the Flask application."""
    app = Flask(__name__)
    app.config.from_mapping(
        SECRET_KEY=os.environ.get("SECRET_KEY", "student-mgmt-dev-secret-key-change-me"),
        DATABASE=db.DEFAULT_DB_PATH,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        CSRF_ENABLED=True,
    )

    if test_config:
        app.config.update(test_config)

    db.init_db(app.config["DATABASE"])

    def get_csrf_token() -> str:
        """Retrieve or create a per-session CSRF token."""
        token = session.get("_csrf_token")
        if not token:
            token = secrets.token_urlsafe(32)
            session["_csrf_token"] = token
        return token

    @app.context_processor
    def inject_template_globals() -> Dict[str, Any]:
        """Expose CSRF helper and shared constants to all Jinja templates."""
        return {
            "csrf_token": get_csrf_token,
            "current_admin": session.get("admin_username"),
        }

    @app.before_request
    def verify_csrf() -> None:
        """Validate CSRF token on all state-changing POST requests."""
        if not app.config.get("CSRF_ENABLED", True):
            return
        if request.method == "POST":
            session_token = session.get("_csrf_token", "")
            form_token = request.form.get("csrf_token", "")
            if not session_token or not form_token or not secrets.compare_digest(
                session_token, form_token
            ):
                abort(400, description="Invalid or missing CSRF token.")

    def login_required(view_func):
        """Redirect unauthenticated visitors to the admin login page."""

        @wraps(view_func)
        def wrapped_view(*args, **kwargs):
            if "admin_id" not in session:
                if request.path != url_for("dashboard"):
                    flash("Please log in to access that page.", "warning")
                return redirect(url_for("login", next=request.path))
            return view_func(*args, **kwargs)

        return wrapped_view

    def validate_student_form(
        form_data: Dict[str, Any], exclude_record_id: Optional[int] = None
    ) -> Tuple[Dict[str, str], Dict[str, str]]:
        """Validate and sanitize student form fields; return (cleaned_data, errors)."""
        cleaned = {
            "student_id": str(form_data.get("student_id", "")).strip(),
            "full_name": str(form_data.get("full_name", "")).strip(),
            "email": str(form_data.get("email", "")).strip(),
            "phone": str(form_data.get("phone", "")).strip(),
            "gender": str(form_data.get("gender", "")).strip(),
            "department": str(form_data.get("department", "")).strip(),
            "year_of_study": str(form_data.get("year_of_study", "")).strip(),
            "address": str(form_data.get("address", "")).strip(),
        }
        errors: Dict[str, str] = {}

        if not cleaned["student_id"]:
            errors["student_id"] = "Student ID is required."
        elif not STUDENT_ID_REGEX.match(cleaned["student_id"]):
            errors["student_id"] = (
                "Student ID must be 3–30 characters using letters, numbers, hyphens, or underscores."
            )

        if not cleaned["full_name"]:
            errors["full_name"] = "Full name is required."
        elif len(cleaned["full_name"]) < 2 or len(cleaned["full_name"]) > 100:
            errors["full_name"] = "Full name must be between 2 and 100 characters."

        if not cleaned["email"]:
            errors["email"] = "Email address is required."
        elif len(cleaned["email"]) > 120 or not EMAIL_REGEX.match(cleaned["email"]):
            errors["email"] = "Please enter a valid email address."

        phone_digits = re.sub(r"\D", "", cleaned["phone"])
        if not cleaned["phone"]:
            errors["phone"] = "Phone number is required."
        elif not PHONE_ALLOWED_REGEX.match(cleaned["phone"]) or not (
            7 <= len(phone_digits) <= 15
        ):
            errors["phone"] = "Please enter a valid phone number (7–15 digits)."

        if cleaned["gender"] not in db.GENDERS:
            errors["gender"] = "Please select a valid gender."

        valid_departments = db.get_all_departments(app.config["DATABASE"])
        if not cleaned["department"]:
            errors["department"] = "Please select a department."
        elif cleaned["department"] not in valid_departments:
            errors["department"] = "Selected department is not valid."

        if cleaned["year_of_study"] not in db.YEARS_OF_STUDY:
            errors["year_of_study"] = "Please select a valid year of study."

        if not cleaned["address"]:
            errors["address"] = "Address is required."
        elif len(cleaned["address"]) < 5 or len(cleaned["address"]) > 250:
            errors["address"] = "Address must be between 5 and 250 characters."

        if "student_id" not in errors or "email" not in errors:
            dup_errors = db.check_duplicate_student(
                cleaned["student_id"],
                cleaned["email"],
                exclude_record_id=exclude_record_id,
                db_path=app.config["DATABASE"],
            )
            for field, message in dup_errors.items():
                if field not in errors:
                    errors[field] = message

        return cleaned, errors

    @app.route("/login", methods=["GET", "POST"])
    def login():
        """Authenticate admin user and establish a secure session."""
        if "admin_id" in session:
            return redirect(url_for("dashboard"))

        username = ""
        if request.method == "POST":
            username = request.form.get("username", "").strip()
            password = request.form.get("password", "")

            if not username or not password:
                flash("Please enter both username and password.", "danger")
                return render_template("login.html", username=username), 400

            admin = db.get_admin_by_username(username, app.config["DATABASE"])
            if admin and check_password_hash(admin["password_hash"], password):
                session.clear()
                session["admin_id"] = admin["id"]
                session["admin_username"] = admin["username"]
                session["_csrf_token"] = secrets.token_urlsafe(32)

                next_url = request.args.get("next", "")
                if next_url.startswith("/") and not next_url.startswith("//"):
                    return redirect(next_url)
                flash(f"Welcome back, {admin['username']}!", "success")
                return redirect(url_for("dashboard"))

            flash("Invalid username or password. Please try again.", "danger")
            return render_template("login.html", username=username), 401

        return render_template("login.html", username=username)

    @app.route("/logout", methods=["POST"])
    @login_required
    def logout():
        """Clear admin session and redirect to login page."""
        session.clear()
        flash("You have been logged out successfully.", "info")
        return redirect(url_for("login"))

    @app.route("/")
    @login_required
    def dashboard():
        """Display summary statistics and recent student registrations."""
        stats = db.get_dashboard_stats(app.config["DATABASE"])
        return render_template("dashboard.html", stats=stats, active_page="dashboard")

    @app.route("/students")
    @login_required
    def view_students():
        """Display all students with optional search by name/ID and department filter."""
        search_query = request.args.get("q", "").strip()
        department_filter = request.args.get("department", "").strip()

        students = db.get_students(
            search_query=search_query,
            department=department_filter,
            db_path=app.config["DATABASE"],
        )
        departments = db.get_all_departments(app.config["DATABASE"])

        return render_template(
            "students.html",
            students=students,
            departments=departments,
            search_query=search_query,
            department_filter=department_filter,
            active_page="students",
        )

    @app.route("/students/add", methods=["GET", "POST"])
    @login_required
    def add_student():
        """Render and process the Add Student form."""
        departments = db.get_all_departments(app.config["DATABASE"])
        form_data: Dict[str, str] = {}
        errors: Dict[str, str] = {}

        if request.method == "POST":
            form_data, errors = validate_student_form(request.form)
            if not errors:
                db.create_student(form_data, app.config["DATABASE"])
                flash(
                    f"Student '{form_data['full_name']}' ({form_data['student_id']}) was added successfully.",
                    "success",
                )
                return redirect(url_for("view_students"))
            flash("Please fix the highlighted errors below.", "danger")

        return render_template(
            "student_form.html",
            mode="add",
            student=form_data,
            errors=errors,
            departments=departments,
            genders=db.GENDERS,
            years=db.YEARS_OF_STUDY,
            active_page="add_student",
        )

    @app.route("/students/<int:record_id>/edit", methods=["GET", "POST"])
    @login_required
    def edit_student(record_id: int):
        """Render and process the Edit Student form."""
        existing = db.get_student_by_id(record_id, app.config["DATABASE"])
        if not existing:
            flash("Student record not found.", "warning")
            return redirect(url_for("view_students"))

        departments = db.get_all_departments(app.config["DATABASE"])
        form_data = dict(existing)
        errors: Dict[str, str] = {}

        if request.method == "POST":
            form_data, errors = validate_student_form(
                request.form, exclude_record_id=record_id
            )
            form_data["id"] = record_id
            if not errors:
                db.update_student(record_id, form_data, app.config["DATABASE"])
                flash(
                    f"Student '{form_data['full_name']}' was updated successfully.",
                    "success",
                )
                return redirect(url_for("view_students"))
            flash("Please fix the highlighted errors below.", "danger")

        return render_template(
            "student_form.html",
            mode="edit",
            student=form_data,
            errors=errors,
            departments=departments,
            genders=db.GENDERS,
            years=db.YEARS_OF_STUDY,
            active_page="students",
        )

    @app.route("/students/<int:record_id>/delete", methods=["POST"])
    @login_required
    def delete_student(record_id: int):
        """Delete a student record after modal confirmation."""
        existing = db.get_student_by_id(record_id, app.config["DATABASE"])
        if not existing:
            flash("Student record was not found or already deleted.", "warning")
            return redirect(url_for("view_students"))

        db.delete_student(record_id, app.config["DATABASE"])
        flash(
            f"Student '{existing['full_name']}' ({existing['student_id']}) has been deleted.",
            "success",
        )
        return redirect(url_for("view_students"))

    @app.errorhandler(400)
    def bad_request(error):
        message = getattr(error, "description", "Invalid or missing request parameters.")
        flash(message, "danger")
        if "admin_id" not in session:
            return render_template("login.html", username=""), 400
        return message, 400

    @app.errorhandler(404)
    def page_not_found(_error):
        if "admin_id" in session:
            flash("The requested page was not found.", "warning")
            return redirect(url_for("dashboard"))
        return redirect(url_for("login"))

    return app


app = create_app()

if __name__ == "__main__":
    app.run(debug=True)

"""SQLite database setup and data-access helpers for the Student Management System."""

import os
import sqlite3
from typing import Any, Dict, List, Optional

from werkzeug.security import generate_password_hash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_DB_PATH = os.path.join(BASE_DIR, "student_management.db")

DEPARTMENTS = [
    "Computer Science",
    "Information Technology",
    "Electronics & Communication",
    "Mechanical Engineering",
    "Civil Engineering",
    "Electrical Engineering",
    "Business Administration",
    "Mathematics",
    "Physics",
]

GENDERS = ["Male", "Female", "Other"]
YEARS_OF_STUDY = ["1st Year", "2nd Year", "3rd Year", "4th Year"]


def get_connection(db_path: Optional[str] = None) -> sqlite3.Connection:
    """Open a SQLite connection configured with row access by column name."""
    target_path = db_path or DEFAULT_DB_PATH
    conn = sqlite3.connect(target_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db(db_path: Optional[str] = None) -> None:
    """Create tables if they do not exist and seed a default admin account."""
    conn = get_connection(db_path)
    try:
        with conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS admins (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT UNIQUE NOT NULL,
                    password_hash TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS students (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    student_id TEXT UNIQUE NOT NULL,
                    full_name TEXT NOT NULL,
                    email TEXT UNIQUE NOT NULL,
                    phone TEXT NOT NULL,
                    gender TEXT NOT NULL CHECK (gender IN ('Male', 'Female', 'Other')),
                    department TEXT NOT NULL,
                    year_of_study TEXT NOT NULL,
                    address TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
                """
            )

            existing_admin = conn.execute("SELECT COUNT(*) FROM admins;").fetchone()[0]
            if existing_admin == 0:
                conn.execute(
                    "INSERT INTO admins (username, password_hash) VALUES (?, ?);",
                    ("admin", generate_password_hash("admin123")),
                )
    finally:
        conn.close()


def get_admin_by_username(
    username: str, db_path: Optional[str] = None
) -> Optional[Dict[str, Any]]:
    """Fetch an admin record by username."""
    conn = get_connection(db_path)
    try:
        row = conn.execute(
            "SELECT id, username, password_hash, created_at FROM admins WHERE username = ?;",
            (username,),
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def get_dashboard_stats(db_path: Optional[str] = None) -> Dict[str, Any]:
    """Return aggregate student counts and the five most recent registrations."""
    conn = get_connection(db_path)
    try:
        counts = conn.execute(
            """
            SELECT
                COUNT(*) AS total_students,
                COALESCE(SUM(CASE WHEN gender = 'Male' THEN 1 ELSE 0 END), 0) AS male_students,
                COALESCE(SUM(CASE WHEN gender = 'Female' THEN 1 ELSE 0 END), 0) AS female_students,
                COUNT(DISTINCT department) AS departments_count
            FROM students;
            """
        ).fetchone()

        recent_rows = conn.execute(
            """
            SELECT id, student_id, full_name, email, gender, department, year_of_study, created_at
            FROM students
            ORDER BY created_at DESC, id DESC
            LIMIT 5;
            """
        ).fetchall()

        return {
            "total_students": counts["total_students"],
            "male_students": counts["male_students"],
            "female_students": counts["female_students"],
            "departments_count": counts["departments_count"],
            "recent_students": [dict(row) for row in recent_rows],
        }
    finally:
        conn.close()


def get_all_departments(db_path: Optional[str] = None) -> List[str]:
    """Return sorted department choices combining defaults and existing records."""
    conn = get_connection(db_path)
    try:
        rows = conn.execute(
            "SELECT DISTINCT department FROM students ORDER BY department ASC;"
        ).fetchall()
        db_departments = {row["department"] for row in rows if row["department"]}
        combined = sorted(set(DEPARTMENTS) | db_departments)
        return combined
    finally:
        conn.close()


def get_students(
    search_query: str = "",
    department: str = "",
    db_path: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Retrieve students filtered by optional name/ID search and department."""
    conn = get_connection(db_path)
    try:
        sql = """
            SELECT id, student_id, full_name, email, phone, gender,
                   department, year_of_study, address, created_at, updated_at
            FROM students
            WHERE 1 = 1
        """
        params: List[Any] = []

        cleaned_search = search_query.strip()
        if cleaned_search:
            pattern = f"%{cleaned_search}%"
            sql += " AND (LOWER(full_name) LIKE LOWER(?) OR LOWER(student_id) LIKE LOWER(?))"
            params.extend([pattern, pattern])

        cleaned_dept = department.strip()
        if cleaned_dept:
            sql += " AND department = ?"
            params.append(cleaned_dept)

        sql += " ORDER BY created_at DESC, id DESC;"
        rows = conn.execute(sql, params).fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()


def get_student_by_id(
    record_id: int, db_path: Optional[str] = None
) -> Optional[Dict[str, Any]]:
    """Fetch a single student record by primary key ID."""
    conn = get_connection(db_path)
    try:
        row = conn.execute(
            """
            SELECT id, student_id, full_name, email, phone, gender,
                   department, year_of_study, address, created_at, updated_at
            FROM students
            WHERE id = ?;
            """,
            (record_id,),
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def check_duplicate_student(
    student_id: str,
    email: str,
    exclude_record_id: Optional[int] = None,
    db_path: Optional[str] = None,
) -> Dict[str, str]:
    """Return field-level error messages if student_id or email already exists."""
    conn = get_connection(db_path)
    errors: Dict[str, str] = {}
    try:
        if exclude_record_id is None:
            id_match = conn.execute(
                "SELECT id FROM students WHERE LOWER(student_id) = LOWER(?);",
                (student_id,),
            ).fetchone()
            email_match = conn.execute(
                "SELECT id FROM students WHERE LOWER(email) = LOWER(?);",
                (email,),
            ).fetchone()
        else:
            id_match = conn.execute(
                "SELECT id FROM students WHERE LOWER(student_id) = LOWER(?) AND id != ?;",
                (student_id, exclude_record_id),
            ).fetchone()
            email_match = conn.execute(
                "SELECT id FROM students WHERE LOWER(email) = LOWER(?) AND id != ?;",
                (email, exclude_record_id),
            ).fetchone()

        if id_match:
            errors["student_id"] = "A student with this Student ID already exists."
        if email_match:
            errors["email"] = "A student with this Email address already exists."
        return errors
    finally:
        conn.close()


def create_student(data: Dict[str, str], db_path: Optional[str] = None) -> int:
    """Insert a new student record and return its database primary key."""
    conn = get_connection(db_path)
    try:
        with conn:
            cursor = conn.execute(
                """
                INSERT INTO students (
                    student_id, full_name, email, phone,
                    gender, department, year_of_study, address
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    data["student_id"],
                    data["full_name"],
                    data["email"],
                    data["phone"],
                    data["gender"],
                    data["department"],
                    data["year_of_study"],
                    data["address"],
                ),
            )
            return int(cursor.lastrowid)
    finally:
        conn.close()


def update_student(
    record_id: int, data: Dict[str, str], db_path: Optional[str] = None
) -> bool:
    """Update an existing student record. Returns True if a row was updated."""
    conn = get_connection(db_path)
    try:
        with conn:
            cursor = conn.execute(
                """
                UPDATE students
                SET student_id = ?,
                    full_name = ?,
                    email = ?,
                    phone = ?,
                    gender = ?,
                    department = ?,
                    year_of_study = ?,
                    address = ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = ?;
                """,
                (
                    data["student_id"],
                    data["full_name"],
                    data["email"],
                    data["phone"],
                    data["gender"],
                    data["department"],
                    data["year_of_study"],
                    data["address"],
                    record_id,
                ),
            )
            return cursor.rowcount > 0
    finally:
        conn.close()


def delete_student(record_id: int, db_path: Optional[str] = None) -> bool:
    """Delete a student record by primary key ID. Returns True if deleted."""
    conn = get_connection(db_path)
    try:
        with conn:
            cursor = conn.execute("DELETE FROM students WHERE id = ?;", (record_id,))
            return cursor.rowcount > 0
    finally:
        conn.close()

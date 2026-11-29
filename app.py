
import os
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash
from database import get_db
from notification_utils import create_notification

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "local-demo-secret-change-before-deployment")

ADMIN_EMAIL = os.getenv("ADMIN_EMAIL", "")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "")


# Student login protection
def student_login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("student_id"):
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapper


# Show unread notification count in templates
@app.context_processor
def notification_count():
    if session.get("student_id"):
        db = get_db()
        cur = db.cursor()

        try:
            cur.execute(
                """SELECT COUNT(*) FROM Notifications
                   WHERE Student_ID=%s AND Is_Read=FALSE""",
                (session["student_id"],)
            )
            count = cur.fetchone()[0]
        finally:
            cur.close()
            db.close()

        return {"unread_notifications": count}

    return {"unread_notifications": 0}


@app.route("/")
def index():
    return render_template("index.html")


# Student registration
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        db = get_db()
        cur = db.cursor()

        try:
            cur.execute(
                """INSERT INTO Student
                   (Name, Email, Password_Hash, Department, Semester, CGPA)
                   VALUES (%s,%s,%s,%s,%s,%s)""",
                (
                    request.form["name"],
                    request.form["email"].lower(),
                    generate_password_hash(request.form["password"]),
                    request.form.get("department"),
                    request.form.get("semester") or None,
                    request.form.get("cgpa") or None
                )
            )

            db.commit()
            flash("Registration successful. Please log in.")
            return redirect(url_for("login"))

        except Exception:
            db.rollback()
            flash("Registration failed. This email may already be registered.")

        finally:
            cur.close()
            db.close()

    return render_template("register.html")


# Login
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form["email"].lower()
        password = request.form["password"]

        if email == ADMIN_EMAIL and password == ADMIN_PASSWORD:
            session.clear()
            session["admin"] = True
            return redirect(url_for("admin"))

        db = get_db()
        cur = db.cursor(dictionary=True)

        cur.execute(
            "SELECT * FROM Student WHERE Email=%s",
            (email,)
        )

        user = cur.fetchone()
        cur.close()
        db.close()

        if user and check_password_hash(user["Password_Hash"], password):
            session.clear()
            session["student_id"] = user["Student_ID"]
            session["student_name"] = user["Name"]
            return redirect(url_for("dashboard"))

        flash("Invalid email or password.")

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("index"))


# Display opportunities
@app.route("/opportunities")
def opportunities():
    db = get_db()
    cur = db.cursor(dictionary=True)

    cur.execute(
        """SELECT o.*, c.Company_Name, c.Location
           FROM Opportunity o
           JOIN Company c ON c.Company_ID=o.Company_ID
           ORDER BY o.Opportunity_ID DESC"""
    )

    rows = cur.fetchall()
    cur.close()
    db.close()

    return render_template("opportunities.html", opportunities=rows)


# Student applies for an opportunity
@app.route("/apply/<int:opportunity_id>", methods=["POST"])
@student_login_required
def apply(opportunity_id):
    db = get_db()
    cur = db.cursor()

    try:
        cur.execute(
            """INSERT INTO Application(Student_ID, Opportunity_ID)
               VALUES(%s,%s)""",
            (session["student_id"], opportunity_id)
        )

        db.commit()
        flash("Application submitted.")

    except Exception:
        db.rollback()
        flash("You may have already applied.")

    finally:
        cur.close()
        db.close()

    return redirect(url_for("opportunities"))


# Student dashboard
@app.route("/dashboard")
@student_login_required
def dashboard():
    db = get_db()
    cur = db.cursor(dictionary=True)

    cur.execute(
        """SELECT a.Application_ID, a.Status,
                  o.Role, c.Company_Name
           FROM Application a
           JOIN Opportunity o ON o.Opportunity_ID=a.Opportunity_ID
           JOIN Company c ON c.Company_ID=o.Company_ID
           WHERE a.Student_ID=%s""",
        (session["student_id"],)
    )

    rows = cur.fetchall()
    cur.close()
    db.close()

    return render_template("dashboard.html", applications=rows)


# Admin dashboard
@app.route("/admin")
def admin():
    if not session.get("admin"):
        return redirect(url_for("login"))

    db = get_db()
    cur = db.cursor(dictionary=True)

    stats = {}

    for table in ["Student", "Company", "Opportunity", "Application"]:
        cur.execute("SELECT COUNT(*) AS total FROM " + table)
        stats[table] = cur.fetchone()["total"]

    cur.close()
    db.close()

    return render_template("admin.html", stats=stats)


# Add company
@app.route("/admin/company", methods=["POST"])
def add_company():
    if not session.get("admin"):
        return redirect(url_for("login"))

    db = get_db()
    cur = db.cursor()

    cur.execute(
        "INSERT INTO Company(Company_Name, Location) VALUES(%s,%s)",
        (request.form["name"], request.form.get("location"))
    )

    db.commit()
    cur.close()
    db.close()

    flash("Company added.")
    return redirect(url_for("admin"))


# Add opportunity
@app.route("/admin/opportunity", methods=["POST"])
def add_opportunity():
    if not session.get("admin"):
        return redirect(url_for("login"))

    db = get_db()
    cur = db.cursor()

    cur.execute(
        """INSERT INTO Opportunity
           (Company_ID, Type, Role, Salary, Description)
           VALUES(%s,%s,%s,%s,%s)""",
        (
            request.form["company_id"],
            request.form["type"],
            request.form["role"],
            request.form.get("salary"),
            request.form.get("description")
        )
    )

    db.commit()
    cur.close()
    db.close()

    flash("Opportunity added.")
    return redirect(url_for("admin"))


# Admin views all student applications
@app.route("/admin/applications")
def admin_applications():
    if not session.get("admin"):
        return redirect(url_for("login"))

    db = get_db()
    cur = db.cursor(dictionary=True)

    cur.execute(
        """SELECT a.Application_ID, a.Status,
                  s.Name, s.Email,
                  o.Role, c.Company_Name
           FROM Application a
           JOIN Student s ON s.Student_ID=a.Student_ID
           JOIN Opportunity o ON o.Opportunity_ID=a.Opportunity_ID
           JOIN Company c ON c.Company_ID=o.Company_ID
           ORDER BY a.Application_ID DESC"""
    )

    rows = cur.fetchall()
    cur.close()
    db.close()

    return render_template(
        "admin_applications.html",
        applications=rows
    )


# Admin updates application status
@app.route("/admin/application/update/<int:application_id>", methods=["POST"])
def update_application_status(application_id):
    if not session.get("admin"):
        return redirect(url_for("login"))

    allowed_statuses = [
    "Applied",
    "Under Review",
    "Shortlisted",
    "Approved",
    "Rejected",
    "Selected"
]
    

    new_status = request.form.get("status")

    if new_status not in allowed_statuses:
        flash("Invalid application status.")
        return redirect(url_for("admin_applications"))

    db = get_db()
    cur = db.cursor(dictionary=True)

    try:
        cur.execute(
            """SELECT a.Student_ID, a.Status, s.Email, o.Role
               FROM Application a
               JOIN Student s ON s.Student_ID=a.Student_ID
               JOIN Opportunity o ON o.Opportunity_ID=a.Opportunity_ID
               WHERE a.Application_ID=%s""",
            (application_id,)
        )

        application = cur.fetchone()

        if not application:
            flash("Application not found.")

        elif application["Status"] == new_status:
            flash("Application already has this status.")

        else:
            cur.execute(
                """UPDATE Application
                   SET Status=%s
                   WHERE Application_ID=%s""",
                (new_status, application_id)
            )

            db.commit()

            title = "Application Status Updated"
            message = (
                f"Your application for {application['Role']} "
                f"has been updated to: {new_status}."
            )

            create_notification(
                application["Student_ID"],
                title,
                message,
                application["Email"]
            )

            flash("Status updated and notification created.")

    except Exception:
        db.rollback()
        raise

    finally:
        cur.close()
        db.close()

    return redirect(url_for("admin_applications"))


# Student views notifications
@app.route("/notifications")
@student_login_required
def notifications():
    db = get_db()
    cur = db.cursor(dictionary=True)

    cur.execute(
        """SELECT * FROM Notifications
           WHERE Student_ID=%s
           ORDER BY Created_At DESC""",
        (session["student_id"],)
    )

    rows = cur.fetchall()
    cur.close()
    db.close()

    return render_template(
        "notifications.html",
        notifications=rows
    )


# Mark notification as read
@app.route("/notifications/read/<int:notification_id>", methods=["POST"])
@student_login_required
def mark_notification_read(notification_id):
    db = get_db()
    cur = db.cursor()

    cur.execute(
        """UPDATE Notifications
           SET Is_Read=TRUE
           WHERE Notification_ID=%s AND Student_ID=%s""",
        (notification_id, session["student_id"])
    )

    db.commit()
    cur.close()
    db.close()

    return redirect(url_for("notifications"))


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=5000,
        debug=True,
        use_reloader=False
    )
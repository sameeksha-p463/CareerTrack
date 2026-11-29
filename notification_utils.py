
import os
import smtplib
from email.message import EmailMessage
from database import get_db


def send_email(to_email, subject, message):
    username = os.getenv("MAIL_USERNAME")
    password = os.getenv("MAIL_PASSWORD")
    sender = os.getenv("MAIL_FROM", username)

    if not username or not password or not sender:
        print("Email settings are not configured.")
        return False

    try:
        email = EmailMessage()
        email["Subject"] = subject
        email["From"] = sender
        email["To"] = to_email
        email.set_content(message)

        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as smtp:
            smtp.login(username, password)
            smtp.send_message(email)

        print("Email sent successfully!")
        return True

    except Exception as error:
        print("Email sending failed:", error)
        return False


def create_notification(student_id, title, message, email_address=None):
    db = get_db()
    cursor = db.cursor()

    try:
        cursor.execute(
            """INSERT INTO Notifications
               (Student_ID, Title, Message)
               VALUES (%s, %s, %s)""",
            (student_id, title, message)
        )
        db.commit()

    finally:
        cursor.close()
        db.close()

    if email_address:
        send_email(email_address, title, message)

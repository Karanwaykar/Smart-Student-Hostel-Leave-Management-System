import os
import smtplib
from email.message import EmailMessage
from datetime import datetime
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = "super_secret_hostel_key_change_in_prod"
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///hostel.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db = SQLAlchemy(app)

# ==================== DATABASE MODELS ====================

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(200), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="student")  # 'student' or 'warden'
    room_no = db.Column(db.String(20), nullable=True)
    parent_email = db.Column(db.String(120), nullable=True)

    leaves = db.relationship("LeaveRequest", backref="student", lazy=True)
    tickets = db.relationship("MaintenanceTicket", backref="student", lazy=True)


class LeaveRequest(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    leave_type = db.Column(db.String(50), nullable=False)  # Outpass, Weekend, Vacation, Medical
    from_date = db.Column(db.String(20), nullable=False)
    to_date = db.Column(db.String(20), nullable=False)
    destination = db.Column(db.String(150), nullable=False)
    reason = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(20), default="Pending")  # Pending, Approved, Rejected
    warden_remark = db.Column(db.String(200), default="")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class MaintenanceTicket(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    category = db.Column(db.String(50), nullable=False)  # Electrical, Plumbing, Wi-Fi, Furniture
    description = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(20), default="Open")  # Open, In Progress, Resolved
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


# ==================== HELPER FUNCTIONS ====================

def login_required(role=None):
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if "user_id" not in session:
                flash("Please log in first.", "warning")
                return redirect(url_for("login"))
            if role and session.get("role") != role:
                flash("Unauthorized access.", "danger")
                return redirect(url_for("login"))
            return f(*args, **kwargs)
        return decorated_function
    return decorator


def notify_parent(student, leave):
    """
    Sends email notification to parent upon leave approval.
    Logs to console by default; configure SMTP credentials to send real emails.
    """
    if not student.parent_email:
        return
    subject = f"Hostel Leave Approved: {student.name} (Room {student.room_no})"
    body = (
        f"Dear Parent,\n\n"
        f"Your ward {student.name} (Room {student.room_no}) has been granted {leave.leave_type} leave.\n"
        f"From: {leave.from_date} To: {leave.to_date}\n"
        f"Destination: {leave.destination}\n"
        f"Warden Remark: {leave.warden_remark or 'Approved'}\n\n"
        f"Regards,\nHostel Administration"
    )
    print(f"\n[PARENT NOTIFICATION LOG]\nTo: {student.parent_email}\nSubject: {subject}\n{body}\n")


# ==================== AUTH ROUTES ====================

@app.route("/", methods=["GET", "POST"])
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        action = request.form.get("action")

        if action == "register":
            name = request.form.get("name")
            email = request.form.get("email")
            password = request.form.get("password")
            room_no = request.form.get("room_no")
            parent_email = request.form.get("parent_email")

            if User.query.filter_by(email=email).first():
                flash("Email already registered!", "danger")
                return redirect(url_for("login"))

            new_student = User(
                name=name,
                email=email,
                password_hash=generate_password_hash(password),
                role="student",
                room_no=room_no,
                parent_email=parent_email,
            )
            db.session.add(new_student)
            db.session.commit()
            flash("Registration successful! Please log in.", "success")
            return redirect(url_for("login"))

        elif action == "login":
            email = request.form.get("email")
            password = request.form.get("password")
            user = User.query.filter_by(email=email).first()

            if user and check_password_hash(user.password_hash, password):
                session["user_id"] = user.id
                session["user_name"] = user.name
                session["role"] = user.role
                if user.role == "warden":
                    return redirect(url_for("warden_dashboard"))
                return redirect(url_for("student_dashboard"))
            else:
                flash("Invalid email or password.", "danger")

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("Logged out successfully.", "info")
    return redirect(url_for("login"))


# ==================== STUDENT ROUTES ====================

@app.route("/student")
@login_required(role="student")
def student_dashboard():
    student = User.query.get(session["user_id"])
    leaves = LeaveRequest.query.filter_by(student_id=student.id).order_by(LeaveRequest.created_at.desc()).all()
    tickets = MaintenanceTicket.query.filter_by(student_id=student.id).order_by(MaintenanceTicket.created_at.desc()).all()
    return render_template("student_dash.html", student=student, leaves=leaves, tickets=tickets)


@app.route("/student/apply_leave", methods=["POST"])
@login_required(role="student")
def apply_leave():
    leave = LeaveRequest(
        student_id=session["user_id"],
        leave_type=request.form.get("leave_type"),
        from_date=request.form.get("from_date"),
        to_date=request.form.get("to_date"),
        destination=request.form.get("destination"),
        reason=request.form.get("reason"),
    )
    db.session.add(leave)
    db.session.commit()
    flash("Leave request submitted to Warden.", "success")
    return redirect(url_for("student_dashboard"))


@app.route("/student/raise_ticket", methods=["POST"])
@login_required(role="student")
def raise_ticket():
    ticket = MaintenanceTicket(
        student_id=session["user_id"],
        category=request.form.get("category"),
        description=request.form.get("description"),
    )
    db.session.add(ticket)
    db.session.commit()
    flash("Maintenance ticket raised.", "success")
    return redirect(url_for("student_dashboard"))


# ==================== WARDEN ROUTES ====================

@app.route("/warden")
@login_required(role="warden")
def warden_dashboard():
    leaves = LeaveRequest.query.order_by(LeaveRequest.created_at.desc()).all()
    tickets = MaintenanceTicket.query.order_by(MaintenanceTicket.created_at.desc()).all()
    students = User.query.filter_by(role="student").all()

    stats = {
        "total_students": len(students),
        "pending_leaves": LeaveRequest.query.filter_by(status="Pending").count(),
        "approved_leaves": LeaveRequest.query.filter_by(status="Approved").count(),
        "open_tickets": MaintenanceTicket.query.filter(MaintenanceTicket.status != "Resolved").count(),
    }
    return render_template("warden_dash.html", leaves=leaves, tickets=tickets, students=students, stats=stats)


@app.route("/warden/leave/<int:leave_id>", methods=["POST"])
@login_required(role="warden")
def update_leave(leave_id):
    leave = LeaveRequest.query.get_or_404(leave_id)
    decision = request.form.get("decision")  # Approved or Rejected
    remark = request.form.get("remark")

    leave.status = decision
    leave.warden_remark = remark
    db.session.commit()

    if decision == "Approved":
        notify_parent(leave.student, leave)

    flash(f"Leave #{leave.id} marked as {decision}.", "info")
    return redirect(url_for("warden_dashboard"))


@app.route("/warden/ticket/<int:ticket_id>", methods=["POST"])
@login_required(role="warden")
def update_ticket(ticket_id):
    ticket = MaintenanceTicket.query.get_or_404(ticket_id)
    ticket.status = request.form.get("status")
    db.session.commit()
    flash(f"Ticket #{ticket.id} updated to {ticket.status}.", "info")
    return redirect(url_for("warden_dashboard"))


# ==================== DB INITIALIZATION ====================

# ==================== DB INITIALIZATION & REALISTIC SEED DATA ====================

def init_db():
    with app.app_context():
        db.create_all()

        # Check if database is already seeded
        if User.query.first():
            return

        # 1. Create Chief Warden
        warden = User(
            name="Dr. Rajesh Kulkarni",
            email="warden@college.edu",
            password_hash=generate_password_hash("warden123"),
            role="warden",
            room_no="Admin-Block-01",
        )
        db.session.add(warden)

        # 2. Create Realistic Student Accounts (Default password: 'student123')
        students_data = [
            {
                "name": "Aarav Sharma",
                "email": "aarav.sharma@college.edu",
                "room_no": "B-204",
                "parent_email": "m.sharma.pune@gmail.com",
            },
            {
                "name": "Rohan Deshmukh",
                "email": "rohan.deshmukh@college.edu",
                "room_no": "A-112",
                "parent_email": "suresh.deshmukh@yahoo.com",
            },
            {
                "name": "Siddharth Joshi",
                "email": "siddharth.joshi@college.edu",
                "room_no": "C-305",
                "parent_email": "anil.joshi74@gmail.com",
            },
            {
                "name": "Omkar Patil",
                "email": "omkar.patil@college.edu",
                "room_no": "B-208",
                "parent_email": "vijay.patil.dhule@gmail.com",
            },
            {
                "name": "Pranav Nair",
                "email": "pranav.nair@college.edu",
                "room_no": "A-104",
                "parent_email": "ramesh.nair@outlook.com",
            },
        ]

        created_students = []
        for s in students_data:
            student = User(
                name=s["name"],
                email=s["email"],
                password_hash=generate_password_hash("student123"),
                role="student",
                room_no=s["room_no"],
                parent_email=s["parent_email"],
            )
            db.session.add(student)
            created_students.append(student)

        db.session.commit()  # Commit users first to generate their IDs

        # 3. Create Realistic Leave Requests
        leaves_data = [
            LeaveRequest(
                student_id=created_students[0].id,
                leave_type="Weekend",
                from_date="2026-12-05",
                to_date="2026-12-07",
                destination="Nashik (Home)",
                reason="Attending cousin's wedding ceremony with family.",
                status="Approved",
                warden_remark="Approved. Parent email confirmation verified.",
            ),
            LeaveRequest(
                student_id=created_students[1].id,
                leave_type="Vacation",
                from_date="2026-12-18",
                to_date="2026-12-28",
                destination="Nagpur",
                reason="Semester break home visit after practical exams.",
                status="Pending",
                warden_remark="",
            ),
            LeaveRequest(
                student_id=created_students[2].id,
                leave_type="Outpass",
                from_date="2026-12-04",
                to_date="2026-12-04",
                destination="FC Road / Deccan, Pune",
                reason="Purchasing project hardware components and spiral binding.",
                status="Approved",
                warden_remark="Return to hostel before 8:30 PM gate closing.",
            ),
            LeaveRequest(
                student_id=created_students[3].id,
                leave_type="Medical",
                from_date="2026-12-01",
                to_date="2026-12-03",
                destination="Dhule",
                reason="Follow-up dental checkup and recovery.",
                status="Approved",
                warden_remark="Medical prescription attached and verified.",
            ),
            LeaveRequest(
                student_id=created_students[4].id,
                leave_type="Weekend",
                from_date="2026-12-06",
                to_date="2026-12-08",
                destination="Lonavala",
                reason="Weekend trip with friends.",
                status="Rejected",
                warden_remark="Rejected: Mandatory internal assessment scheduled on Monday.",
            ),
            LeaveRequest(
                student_id=created_students[0].id,
                leave_type="Outpass",
                from_date="2026-12-08",
                to_date="2026-12-08",
                destination="Magarpatta City, Pune",
                reason="Visiting relatives for dinner; will return by 9:00 PM.",
                status="Pending",
                warden_remark="",
            ),
        ]
        db.session.add_all(leaves_data)

        # 4. Create Realistic Maintenance Tickets
        tickets_data = [
            MaintenanceTicket(
                student_id=created_students[0].id,
                category="Electrical",
                description="Ceiling fan regulator in Room B-204 is stuck on speed 1 and making a humming noise.",
                status="In Progress",
            ),
            MaintenanceTicket(
                student_id=created_students[1].id,
                category="Wi-Fi",
                description="Weak router signal near A-wing corridor; frequent packet drops during evening hours.",
                status="Open",
            ),
            MaintenanceTicket(
                student_id=created_students[2].id,
                category="Plumbing",
                description="Washbasin tap in C-305 attached bathroom is leaking continuously.",
                status="Resolved",
            ),
            MaintenanceTicket(
                student_id=created_students[3].id,
                category="Furniture",
                description="Study table drawer lock is jammed and needs replacement.",
                status="Open",
            ),
        ]
        db.session.add_all(tickets_data)
        db.session.commit()


if __name__ == "__main__":
    init_db()
    app.run(debug=True)
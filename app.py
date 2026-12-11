import os, secrets
from flask import Flask, render_template, redirect, url_for, flash, request, abort
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from werkzeug.utils import secure_filename
from config import Config
from models import db, User, Exam, Question, RubricItem, Submission, Answer
from scoring import score_answer, equations_equivalent

ALLOWED_DIAGRAMS = {"png", "jpg", "jpeg", "webp"}

def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
    db.init_app(app)

    login_manager = LoginManager()
    login_manager.login_view = "login"
    login_manager.init_app(app)

    @login_manager.user_loader
    def load_user(user_id):
        return db.session.get(User, int(user_id))

    with app.app_context():
        db.create_all()

    def role_required(role):
        def decorator(fn):
            from functools import wraps
            @wraps(fn)
            @login_required
            def wrapped(*args, **kwargs):
                if current_user.role != role:
                    abort(403)
                return fn(*args, **kwargs)
            return wrapped
        return decorator

    @app.route("/")
    def index():
        return redirect(url_for("dashboard")) if current_user.is_authenticated else redirect(url_for("login"))

    @app.route("/register", methods=["GET", "POST"])
    def register():
        if request.method == "POST":
            name = request.form.get("name", "").strip()
            email = request.form.get("email", "").strip().lower()
            password = request.form.get("password", "")
            role = request.form.get("role", "student")
            if role not in {"student", "teacher"}:
                role = "student"
            if not name or not email or len(password) < 8:
                flash("Enter your name, email and a password of at least 8 characters.")
                return render_template("register.html")
            if User.query.filter_by(email=email).first():
                flash("That email is already registered.")
                return render_template("register.html")
            user = User(name=name, email=email, role=role)
            user.set_password(password)
            db.session.add(user)
            db.session.commit()
            login_user(user)
            return redirect(url_for("dashboard"))
        return render_template("register.html")

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if request.method == "POST":
            user = User.query.filter_by(email=request.form.get("email", "").lower().strip()).first()
            if user and user.check_password(request.form.get("password", "")):
                login_user(user)
                return redirect(url_for("dashboard"))
            flash("Invalid email or password.")
        return render_template("login.html")

    @app.route("/logout")
    @login_required
    def logout():
        logout_user()
        return redirect(url_for("login"))

    @app.route("/dashboard")
    @login_required
    def dashboard():
        if current_user.role == "teacher":
            exams = Exam.query.filter_by(teacher_id=current_user.id).order_by(Exam.id.desc()).all()
            return render_template("teacher_dashboard.html", exams=exams)
        submissions = Submission.query.filter_by(student_id=current_user.id).order_by(Submission.id.desc()).all()
        return render_template("student_dashboard.html", submissions=submissions)

    @app.route("/teacher/exam/create", methods=["GET", "POST"])
    @role_required("teacher")
    def create_exam():
        if request.method == "POST":
            title = request.form.get("title", "").strip()
            if not title:
                flash("Exam title is required.")
                return render_template("create_exam.html")
            code = secrets.token_hex(3).upper()
            exam = Exam(title=title, exam_code=code, teacher_id=current_user.id)
            db.session.add(exam)
            db.session.commit()
            return redirect(url_for("add_question", exam_id=exam.id))
        return render_template("create_exam.html")

    @app.route("/teacher/exam/<int:exam_id>/question", methods=["GET", "POST"])
    @role_required("teacher")
    def add_question(exam_id):
        exam = Exam.query.filter_by(id=exam_id, teacher_id=current_user.id).first_or_404()
        if request.method == "POST":
            try:
                prompt = request.form["prompt"].strip()
                model_answer = request.form["model_answer"].strip()
                max_marks = float(request.form["max_marks"])
                if not prompt or not model_answer or max_marks <= 0:
                    raise ValueError()
                question = Question(exam=exam, prompt=prompt, model_answer=model_answer,
                                    max_marks=max_marks,
                                    expected_equation=request.form.get("expected_equation", "").strip() or None)
                db.session.add(question)
                db.session.flush()
                criteria = request.form.getlist("criterion[]")
                keywords = request.form.getlist("keywords[]")
                marks = request.form.getlist("rubric_marks[]")
                total = 0.0
                for c, k, m in zip(criteria, keywords, marks):
                    if c.strip() and k.strip() and m.strip():
                        value = float(m)
                        if value < 0: raise ValueError()
                        db.session.add(RubricItem(question_id=question.id, criterion=c.strip(),
                                                  keywords=k.strip(), marks=value))
                        total += value
                if abs(total - max_marks) > 0.001:
                    db.session.rollback()
                    flash(f"Rubric marks must add up to {max_marks:g}. They currently add up to {total:g}.")
                    return render_template("add_question.html", exam=exam)
                db.session.commit()
                flash("Question and rubric saved.")
                return redirect(url_for("add_question", exam_id=exam.id))
            except (ValueError, KeyError):
                db.session.rollback()
                flash("Check the question, marks and rubric values.")
        return render_template("add_question.html", exam=exam)

    @app.route("/exam/join", methods=["GET", "POST"])
    @role_required("student")
    def join_exam():
        if request.method == "POST":
            code = request.form.get("exam_code", "").strip().upper()
            exam = Exam.query.filter_by(exam_code=code).first()
            if not exam:
                flash("Exam code not found.")
                return render_template("join_exam.html")
            if not exam.questions:
                flash("This exam has no questions yet.")
                return render_template("join_exam.html")
            return redirect(url_for("take_exam", exam_id=exam.id))
        return render_template("join_exam.html")

    @app.route("/exam/<int:exam_id>", methods=["GET", "POST"])
    @role_required("student")
    def take_exam(exam_id):
        exam = Exam.query.get_or_404(exam_id)
        if not exam.questions:
            flash("This exam has no questions yet.")
            return redirect(url_for("dashboard"))
        if request.method == "POST":
            submission = Submission(exam_id=exam.id, student_id=current_user.id)
            db.session.add(submission)
            db.session.flush()
            total_review = False
            for question in exam.questions:
                text = request.form.get(f"answer_{question.id}", "").strip()
                equation = request.form.get(f"equation_{question.id}", "").strip()
                file = request.files.get(f"diagram_{question.id}")
                filename = None
                if file and file.filename:
                    ext = file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else ""
                    if ext not in ALLOWED_DIAGRAMS:
                        db.session.rollback()
                        flash("Diagram files must be PNG, JPG or WEBP.")
                        return render_template("take_exam.html", exam=exam)
                    filename = secrets.token_hex(12) + "." + ext
                    file.save(os.path.join(app.config["UPLOAD_FOLDER"], filename))
                marks, feedback = score_answer(text, question.rubric_items, question.max_marks)
                eq_result = equations_equivalent(equation, question.expected_equation)
                if question.expected_equation:
                    if eq_result is True:
                        feedback += " Equation check: equivalent to the expected expression."
                    elif eq_result is False:
                        feedback += " Equation check: expression differs from the expected expression."
                    else:
                        feedback += " Equation check: could not automatically verify; teacher review recommended."
                review = bool(filename) or (question.expected_equation is not None and eq_result is None)
                total_review = total_review or review
                db.session.add(Answer(submission_id=submission.id, question_id=question.id,
                    answer_text=text, equation_text=equation or None, diagram_filename=filename,
                    awarded_marks=marks, feedback=feedback, teacher_review_required=review))
            submission.status = "pending_teacher_review" if total_review else "auto_evaluated"
            db.session.commit()
            return redirect(url_for("view_result", submission_id=submission.id))
        return render_template("take_exam.html", exam=exam)

    @app.route("/result/<int:submission_id>")
    @login_required
    def view_result(submission_id):
        submission = Submission.query.get_or_404(submission_id)
        if current_user.role == "student" and submission.student_id != current_user.id:
            abort(403)
        if current_user.role == "teacher" and submission.exam.teacher_id != current_user.id:
            abort(403)
        return render_template("result.html", submission=submission)

    @app.route("/uploads/<filename>")
    @login_required
    def uploaded_diagram(filename):
        from flask import send_from_directory
        answer = Answer.query.filter_by(diagram_filename=filename).first_or_404()
        sub = answer.submission
        if current_user.role == "student" and sub.student_id != current_user.id:
            abort(403)
        if current_user.role == "teacher" and sub.exam.teacher_id != current_user.id:
            abort(403)
        return send_from_directory(app.config["UPLOAD_FOLDER"], filename)

    return app

app = create_app()

if __name__ == "__main__":
    app.run(debug=True)

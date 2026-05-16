import os
from datetime import date

from dotenv import load_dotenv
from flask import Flask, render_template, redirect, url_for, flash, request, jsonify, abort
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from flask_sqlalchemy import SQLAlchemy
from flask_wtf import FlaskForm
from werkzeug.security import generate_password_hash, check_password_hash
from wtforms import StringField, PasswordField, SubmitField, TextAreaField, SelectField, DateField
from wtforms.validators import DataRequired, Email, EqualTo, Length, Optional, ValidationError

load_dotenv()

app = Flask(
    __name__,
    template_folder="../frontend/templates",
    static_folder="../frontend/static",
    instance_relative_config=True,
)

# Ensure instance folder exists
try:
    os.makedirs(app.instance_path)
except OSError:
    pass

app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "dev-secret-key")
database_url = os.environ.get("DATABASE_URL")
if not database_url:
    db_path = os.path.join(app.instance_path, "task_manager.db")
    database_url = f"sqlite:///{db_path}"
app.config["SQLALCHEMY_DATABASE_URI"] = database_url
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = "login"


def create_db():
    """Initialize database tables."""
    with app.app_context():
        db.create_all()


class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(120), unique=True, nullable=False)
    email = db.Column(db.String(160), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    role = db.Column(db.String(16), nullable=False, default="member")
    owned_projects = db.relationship("Project", backref="owner", lazy=True)
    assigned_tasks = db.relationship("Task", backref="assignee", foreign_keys="Task.assignee_id", lazy=True)
    created_tasks = db.relationship("Task", backref="creator", foreign_keys="Task.created_by_id", lazy=True)
    memberships = db.relationship("ProjectMember", backref="user", lazy=True)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def is_admin(self):
        return self.role == "admin"

    def is_member_of(self, project):
        if self.is_admin() or project.owner_id == self.id:
            return True
        return ProjectMember.query.filter_by(user_id=self.id, project_id=project.id).first() is not None


class Project(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(180), nullable=False)
    description = db.Column(db.Text, nullable=True)
    owner_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    created_at = db.Column(db.Date, default=date.today)
    members = db.relationship("ProjectMember", backref="project", lazy=True, cascade="all, delete-orphan")
    tasks = db.relationship("Task", backref="project", lazy=True, cascade="all, delete-orphan")


class ProjectMember(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(db.Integer, db.ForeignKey("project.id"), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)


class Task(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=True)
    due_date = db.Column(db.Date, nullable=True)
    status = db.Column(db.String(24), nullable=False, default="To Do")
    project_id = db.Column(db.Integer, db.ForeignKey("project.id"), nullable=False)
    assignee_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    created_by_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    created_at = db.Column(db.Date, default=date.today)


@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


class RegistrationForm(FlaskForm):
    username = StringField("Username", validators=[DataRequired(), Length(min=3, max=120)])
    email = StringField("Email", validators=[DataRequired(), Email(), Length(max=160)])
    password = PasswordField("Password", validators=[DataRequired(), Length(min=6)])
    confirm = PasswordField("Confirm Password", validators=[DataRequired(), EqualTo("password")])
    role = SelectField("Role", choices=[("member", "Member"), ("admin", "Admin")], default="member")
    submit = SubmitField("Sign Up")

    def validate_username(self, field):
        if User.query.filter_by(username=field.data).first():
            raise ValidationError("Username already exists.")

    def validate_email(self, field):
        if User.query.filter_by(email=field.data).first():
            raise ValidationError("Email already registered.")


class LoginForm(FlaskForm):
    email = StringField("Email", validators=[DataRequired(), Email(), Length(max=160)])
    password = PasswordField("Password", validators=[DataRequired()])
    submit = SubmitField("Log In")


class ProjectForm(FlaskForm):
    name = StringField("Project Name", validators=[DataRequired(), Length(max=180)])
    description = TextAreaField("Description", validators=[Optional(), Length(max=1000)])
    submit = SubmitField("Save Project")


class TaskForm(FlaskForm):
    title = StringField("Task Title", validators=[DataRequired(), Length(max=200)])
    description = TextAreaField("Description", validators=[Optional(), Length(max=1200)])
    assignee_email = StringField("Assignee Email", validators=[DataRequired(), Email(), Length(max=160)])
    due_date = DateField("Due Date", validators=[Optional()])
    status = SelectField("Status", choices=[("To Do", "To Do"), ("In Progress", "In Progress"), ("Done", "Done")], default="To Do")
    submit = SubmitField("Create Task")


class AddMemberForm(FlaskForm):
    email = StringField("Member Email", validators=[DataRequired(), Email(), Length(max=160)])
    submit = SubmitField("Add Member")


class ProfileForm(FlaskForm):
    username = StringField("Username", validators=[DataRequired(), Length(min=3, max=120)])
    email = StringField("Email", validators=[DataRequired(), Email(), Length(max=160)])
    submit = SubmitField("Save")


class DeleteForm(FlaskForm):
    submit = SubmitField("Delete")
# Initialize database on app startup
create_db()


@app.route("/")
def home():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))


@app.route("/signup", methods=["GET", "POST"])
def signup():
    form = RegistrationForm()
    if form.validate_on_submit():
        user = User(username=form.username.data.strip(), email=form.email.data.strip().lower(), role=form.role.data)
        user.set_password(form.password.data)
        db.session.add(user)
        db.session.commit()
        flash("Account created. Please log in.", "success")
        return redirect(url_for("login"))
    return render_template("signup.html", form=form)


@app.route("/login", methods=["GET", "POST"])
def login():
    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(email=form.email.data.strip().lower()).first()
        if user and user.check_password(form.password.data):
            login_user(user)
            return redirect(url_for("dashboard"))
        flash("Invalid email or password.", "danger")
    return render_template("login.html", form=form)


@app.route("/logout")
@login_required
def logout():
    logout_user()
    flash("You have been logged out.", "info")
    return redirect(url_for("login"))


@app.route("/dashboard")
@login_required
def dashboard():
    if current_user.is_admin():
        projects = Project.query.order_by(Project.created_at.desc()).all()
        tasks = Task.query.order_by(Task.created_at.desc()).all()
    else:
        project_ids = [m.project_id for m in current_user.memberships]
        projects = Project.query.filter((Project.owner_id == current_user.id) | (Project.id.in_(project_ids))).order_by(Project.created_at.desc()).all()
        tasks = Task.query.filter((Task.assignee_id == current_user.id) | (Task.project_id.in_(project_ids))).order_by(Task.due_date.asc()).all()

    current_date = date.today()
    overdue = [task for task in tasks if task.due_date and task.due_date < current_date and task.status != "Done"]
    return render_template("dashboard.html", projects=projects, tasks=tasks, overdue=overdue, current_date=current_date)


@app.route("/projects")
@login_required
def list_projects():
    if current_user.is_admin():
        projects = Project.query.order_by(Project.created_at.desc()).all()
    else:
        project_ids = [m.project_id for m in current_user.memberships]
        projects = Project.query.filter((Project.owner_id == current_user.id) | (Project.id.in_(project_ids))).order_by(Project.created_at.desc()).all()
    delete_form = DeleteForm()
    return render_template("projects.html", projects=projects, delete_form=delete_form)


@app.route("/projects/create", methods=["GET", "POST"])
@login_required
def create_project():
    form = ProjectForm()
    if form.validate_on_submit():
        project = Project(name=form.name.data.strip(), description=form.description.data.strip(), owner_id=current_user.id)
        db.session.add(project)
        db.session.commit()
        flash("Project created successfully.", "success")
        return redirect(url_for("project_detail", project_id=project.id))
    return render_template("project_form.html", form=form, title="Create Project")


def require_project_access(project):
    if not current_user.is_member_of(project):
        abort(403)


@app.route("/projects/<int:project_id>")
@login_required
def project_detail(project_id):
    project = Project.query.get_or_404(project_id)
    require_project_access(project)
    members = [project.owner] + [member.user for member in project.members]
    new_task_form = TaskForm()
    add_member_form = AddMemberForm()
    return render_template(
        "project_detail.html",
        project=project,
        members=members,
        tasks=project.tasks,
        task_form=new_task_form,
        add_member_form=add_member_form,
    )
/* help */
@app.route("/projects/<int:project_id>/add-member", methods=["POST"])
@login_required
def add_member(project_id):
    project = Project.query.get_or_404(project_id)
    if not (current_user.is_admin() or project.owner_id == current_user.id):
        abort(403)
    form = AddMemberForm()
    if form.validate_on_submit():
        user = User.query.filter_by(email=form.email.data.strip().lower()).first()
        if not user:
            flash("No user found with that email.", "warning")
            return redirect(url_for("project_detail", project_id=project.id))
        if user.id == project.owner_id:
            flash("Owner is already in the project.", "info")
            return redirect(url_for("project_detail", project_id=project.id))
        existing = ProjectMember.query.filter_by(project_id=project.id, user_id=user.id).first()
        if existing:
            flash("User is already a member of the project.", "info")
            return redirect(url_for("project_detail", project_id=project.id))
        membership = ProjectMember(project_id=project.id, user_id=user.id)
        db.session.add(membership)
        db.session.commit()
        flash(f"{user.username} added to the project.", "success")
    return redirect(url_for("project_detail", project_id=project.id))


@app.route("/projects/<int:project_id>/tasks/create", methods=["POST"])
@login_required
def create_task(project_id):
    project = Project.query.get_or_404(project_id)
    if not current_user.is_member_of(project):
        abort(403)
    form = TaskForm()
    if form.validate_on_submit():
        assignee = User.query.filter_by(email=form.assignee_email.data.strip().lower()).first()
        if not assignee:
            flash("Assignee email does not match any user.", "warning")
            return redirect(url_for("project_detail", project_id=project.id))
        if assignee.id != project.owner_id and not ProjectMember.query.filter_by(project_id=project.id, user_id=assignee.id).first():
            flash("Assignee must be a project member.", "warning")
            return redirect(url_for("project_detail", project_id=project.id))
        task = Task(
            title=form.title.data.strip(),
            description=form.description.data.strip(),
            due_date=form.due_date.data,
            status=form.status.data,
            project_id=project.id,
            assignee_id=assignee.id,
            created_by_id=current_user.id,
        )
        db.session.add(task)
        db.session.commit()
        flash("Task created successfully.", "success")
    return redirect(url_for("project_detail", project_id=project.id))


@app.route("/tasks/<int:task_id>/update", methods=["POST"])
@login_required
def update_task(task_id):
    task = Task.query.get_or_404(task_id)
    if not current_user.is_member_of(task.project):
        abort(403)
    new_status = request.form.get("status")
    if new_status not in ["To Do", "In Progress", "Done"]:
        flash("Invalid status.", "warning")
        return redirect(url_for("project_detail", project_id=task.project_id))
    task.status = new_status
    db.session.commit()
    flash("Task status updated.", "success")
    return redirect(url_for("project_detail", project_id=task.project_id))


@app.route("/tasks/<int:task_id>/delete", methods=["POST"])
@login_required
def delete_task(task_id):
    task = Task.query.get_or_404(task_id)
    if not current_user.is_member_of(task.project):
        abort(403)
    project_id = task.project_id
    db.session.delete(task)
    db.session.commit()
    flash("Task deleted successfully.", "success")
    return redirect(url_for("project_detail", project_id=project_id))


@app.route("/api/projects", methods=["GET"])
@login_required
def api_projects():
    if current_user.is_admin():
        projects = Project.query.all()
    else:
        project_ids = [m.project_id for m in current_user.memberships]
        projects = Project.query.filter((Project.owner_id == current_user.id) | (Project.id.in_(project_ids))).all()
    data = [
        {
            "id": project.id,
            "name": project.name,
            "description": project.description,
            "owner": project.owner.username,
            "members": [project.owner.username] + [member.user.username for member in project.members],
        }
        for project in projects
    ]
    return jsonify(data)


@app.route("/api/projects/<int:project_id>", methods=["GET"])
@login_required
def api_project(project_id):
    project = Project.query.get_or_404(project_id)
    require_project_access(project)
    return jsonify(
        {
            "id": project.id,
            "name": project.name,
            "description": project.description,
            "owner": project.owner.username,
            "members": [project.owner.username] + [member.user.username for member in project.members],
            "tasks": [
                {
                    "id": task.id,
                    "title": task.title,
                    "status": task.status,
                    "due_date": task.due_date.isoformat() if task.due_date else None,
                }
                for task in project.tasks
            ],
        }
    )


@app.route("/api/tasks", methods=["GET"])
@login_required
def api_tasks():
    if current_user.is_admin():
        tasks = Task.query.all()
    else:
        project_ids = [m.project_id for m in current_user.memberships]
        tasks = Task.query.filter((Task.assignee_id == current_user.id) | (Task.project_id.in_(project_ids))).all()
    return jsonify(
        [
            {
                "id": task.id,
                "title": task.title,
                "status": task.status,
                "due_date": task.due_date.isoformat() if task.due_date else None,
                "project": task.project.name,
                "assignee": task.assignee.username,
            }
            for task in tasks
        ]
    )


@app.route("/tasks")
@login_required
def list_tasks():
    if current_user.is_admin():
        tasks = Task.query.order_by(Task.due_date.asc()).all()
    else:
        project_ids = [m.project_id for m in current_user.memberships]
        tasks = Task.query.filter((Task.assignee_id == current_user.id) | (Task.project_id.in_(project_ids))).order_by(Task.due_date.asc()).all()
    return render_template("tasks.html", tasks=tasks)


@app.route("/projects/<int:project_id>/edit", methods=["GET", "POST"])
@login_required
def edit_project(project_id):
    project = Project.query.get_or_404(project_id)
    if not (current_user.is_admin() or project.owner_id == current_user.id):
        abort(403)
    form = ProjectForm(obj=project)
    if form.validate_on_submit():
        project.name = form.name.data.strip()
        project.description = form.description.data.strip()
        db.session.commit()
        flash("Project updated successfully.", "success")
        return redirect(url_for("project_detail", project_id=project.id))
    return render_template("project_form.html", form=form, title="Edit Project")


@app.route("/projects/<int:project_id>/delete", methods=["POST"])
@login_required
def delete_project(project_id):
    project = Project.query.get_or_404(project_id)
    if not (current_user.is_admin() or project.owner_id == current_user.id):
        abort(403)
    db.session.delete(project)
    db.session.commit()
    flash("Project deleted.", "success")
    return redirect(url_for("list_projects"))


@app.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    form = ProfileForm(obj=current_user)
    if form.validate_on_submit():
        username = form.username.data.strip()
        email = form.email.data.strip().lower()
        # uniqueness checks
        existing = User.query.filter(User.username == username, User.id != current_user.id).first()
        if existing:
            flash("Username already taken.", "warning")
            return render_template("profile.html", form=form)
        existing_email = User.query.filter(User.email == email, User.id != current_user.id).first()
        if existing_email:
            flash("Email already registered.", "warning")
            return render_template("profile.html", form=form)
        current_user.username = username
        current_user.email = email
        db.session.commit()
        flash("Profile updated.", "success")
        return redirect(url_for("dashboard"))
    return render_template("profile.html", form=form)


@app.route("/api/tasks/<int:task_id>", methods=["GET"])
@login_required
def api_task(task_id):
    task = Task.query.get_or_404(task_id)
    require_project_access(task.project)
    return jsonify(
        {
            "id": task.id,
            "title": task.title,
            "description": task.description,
            "status": task.status,
            "due_date": task.due_date.isoformat() if task.due_date else None,
            "project": task.project.name,
            "assignee": task.assignee.username,
        }
    )


@app.errorhandler(403)
def forbidden(error):
    return render_template("403.html"), 403


@app.errorhandler(404)
def not_found(error):
    return render_template("404.html"), 404


if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5000)

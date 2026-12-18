
def _clean_ascii_api_key(raw_key: str) -> str:
    if not raw_key:
        return ""
    cleaned = "".join(ch for ch in raw_key.strip() if ord(ch) < 128 and not ch.isspace())
    return cleaned

from ai_helper import ask_ai
import os, csv, random
from datetime import datetime, date, time, timedelta
from functools import wraps
from sqlalchemy import or_, and_
from flask import jsonify, Flask, render_template, request, redirect, url_for, flash, session, abort, send_file
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from sqlalchemy import or_, func
from analytics import generate_events, run_etl, get_analytics

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "change-this-secret-key")
def _build_database_uri() -> str:
    raw_url = (os.environ.get("DATABASE_URL") or "").strip()
    if not raw_url:
        return "sqlite:///studymate.db"
    if raw_url.startswith("postgres://"):
        raw_url = raw_url.replace("postgres://", "postgresql+psycopg://", 1)
    elif raw_url.startswith("postgresql://"):
        raw_url = raw_url.replace("postgresql://", "postgresql+psycopg://", 1)
    return raw_url

app.config["SQLALCHEMY_DATABASE_URI"] = _build_database_uri()
app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {"pool_pre_ping": True}
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
db = SQLAlchemy(app)

class User(db.Model):
    id=db.Column(db.Integer, primary_key=True)
    full_name=db.Column(db.String(120), nullable=False)
    email=db.Column(db.String(160), unique=True, nullable=False)
    password_hash=db.Column(db.String(255), nullable=False)
    role=db.Column(db.String(20), default="student")
    bio=db.Column(db.Text, default="")
    is_active=db.Column(db.Boolean, default=True)
    created_at=db.Column(db.DateTime, default=datetime.utcnow)
    mentor_profile=db.relationship("MentorProfile", backref="user", uselist=False)
    def set_password(self,p): self.password_hash=generate_password_hash(p)
    def check_password(self,p): return check_password_hash(self.password_hash,p)

class Subject(db.Model):
    id=db.Column(db.Integer, primary_key=True)
    name=db.Column(db.String(100), unique=True, nullable=False)
    description=db.Column(db.Text, default="")

class MentorProfile(db.Model):
    id=db.Column(db.Integer, primary_key=True)
    user_id=db.Column(db.Integer, db.ForeignKey("user.id"), unique=True)
    experience=db.Column(db.String(120), default="Начинающий наставник")
    teaching_format=db.Column(db.String(40), default="Онлайн")
    hourly_rate=db.Column(db.Float, default=0)
    rating=db.Column(db.Float, default=0)

class MentorSubject(db.Model):
    id=db.Column(db.Integer, primary_key=True)
    mentor_id=db.Column(db.Integer, db.ForeignKey("mentor_profile.id"))
    subject_id=db.Column(db.Integer, db.ForeignKey("subject.id"))
    proficiency_level=db.Column(db.String(40), default="Средний")
    description=db.Column(db.Text, default="")
    mentor=db.relationship("MentorProfile", backref="subjects")
    subject=db.relationship("Subject")

class Availability(db.Model):
    id=db.Column(db.Integer, primary_key=True)
    mentor_id=db.Column(db.Integer, db.ForeignKey("mentor_profile.id"))
    weekday=db.Column(db.Integer)
    start_time=db.Column(db.String(5))
    end_time=db.Column(db.String(5))

class Lesson(db.Model):
    id=db.Column(db.Integer, primary_key=True)
    student_id=db.Column(db.Integer, db.ForeignKey("user.id"))
    mentor_id=db.Column(db.Integer, db.ForeignKey("user.id"))
    subject_id=db.Column(db.Integer, db.ForeignKey("subject.id"))
    scheduled_at=db.Column(db.DateTime, nullable=False)
    duration=db.Column(db.Integer, default=60)
    format=db.Column(db.String(40), default="Онлайн")
    status=db.Column(db.String(30), default="Ожидает подтверждения")
    topic=db.Column(db.String(200), default="")
    student=db.relationship("User", foreign_keys=[student_id])
    mentor=db.relationship("User", foreign_keys=[mentor_id])
    subject=db.relationship("Subject")

    meeting_url = db.Column(db.String(500), nullable=True)

class Review(db.Model):
    id=db.Column(db.Integer, primary_key=True)
    lesson_id=db.Column(db.Integer, db.ForeignKey("lesson.id"), unique=True)
    author_id=db.Column(db.Integer, db.ForeignKey("user.id"))
    rating=db.Column(db.Integer)
    comment=db.Column(db.Text, default="")
    is_visible=db.Column(db.Boolean, default=True)
    created_at=db.Column(db.DateTime, default=datetime.utcnow)
    lesson=db.relationship("Lesson", backref=db.backref("review", uselist=False))
    author=db.relationship("User")

class Progress(db.Model):
    id=db.Column(db.Integer, primary_key=True)
    student_id=db.Column(db.Integer, db.ForeignKey("user.id"))
    subject_id=db.Column(db.Integer, db.ForeignKey("subject.id"))
    goal=db.Column(db.String(200))
    progress_note=db.Column(db.Text, default="")
    progress_percent=db.Column(db.Integer, default=0)
    updated_at=db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    student=db.relationship("User")
    subject=db.relationship("Subject")

class Notification(db.Model):
    id=db.Column(db.Integer, primary_key=True)
    user_id=db.Column(db.Integer, db.ForeignKey("user.id"))
    message=db.Column(db.String(255))
    is_read=db.Column(db.Boolean, default=False)
    created_at=db.Column(db.DateTime, default=datetime.utcnow)


class Message(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    sender_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    recipient_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    lesson_id = db.Column(db.Integer, db.ForeignKey("lesson.id"), nullable=True)
    body = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    sender = db.relationship("User", foreign_keys=[sender_id], backref="sent_messages")
    recipient = db.relationship("User", foreign_keys=[recipient_id], backref="received_messages")

def current_user():
    return db.session.get(User, session.get("user_id")) if session.get("user_id") else None

@app.context_processor
def inject_user():
    return {"current_user": current_user(), "now": datetime.now}

def login_required(fn):
    @wraps(fn)
    def wrapper(*a,**kw):
        if not current_user(): flash("Сначала войдите в аккаунт.", "warning"); return redirect(url_for("login"))
        return fn(*a,**kw)
    return wrapper

def role_required(*roles):
    def deco(fn):
        @wraps(fn)
        @login_required
        def wrapper(*a,**kw):
            if current_user().role not in roles: abort(403)
            return fn(*a,**kw)
        return wrapper
    return deco

def notify(uid,msg):
    db.session.add(Notification(user_id=uid,message=msg))

@app.route("/")
def index():
    q=request.args.get("q","").strip()
    subject_id=request.args.get("subject","")
    query=User.query.join(MentorProfile).filter(User.is_active.is_(True))
    if q: query=query.filter(or_(User.full_name.ilike(f"%{q}%"), User.bio.ilike(f"%{q}%")))
    if subject_id:
        query=query.join(MentorProfile.subjects).filter(MentorSubject.subject_id==int(subject_id))
    mentors=query.order_by(User.full_name).all()
    subjects=Subject.query.order_by(Subject.name).all()
    return render_template("index.html",mentors=mentors,subjects=subjects,q=q,subject_id=subject_id)

@app.route("/register",methods=["GET","POST"])
def register():
    if request.method=="POST":
        name=request.form.get("full_name","").strip(); email=request.form.get("email","").lower().strip()
        password=request.form.get("password",""); role=request.form.get("role","student")
        if not name or not email or len(password)<6: flash("Заполните поля. Пароль должен быть не короче 6 символов.","danger")
        elif role not in ("student","mentor"): flash("Недопустимая роль.","danger")
        elif User.query.filter_by(email=email).first(): flash("Этот email уже зарегистрирован.","danger")
        else:
            u=User(full_name=name,email=email,role=role); u.set_password(password); db.session.add(u); db.session.flush()
            if role=="mentor": db.session.add(MentorProfile(user_id=u.id))
            db.session.commit(); session["user_id"]=u.id; flash("Аккаунт создан. Добро пожаловать!","success"); return redirect(url_for("dashboard"))
    return render_template("auth.html",mode="register")

@app.route("/login",methods=["GET","POST"])
def login():
    if request.method=="POST":
        u=User.query.filter_by(email=request.form.get("email","").lower().strip()).first()
        if u and u.is_active and u.check_password(request.form.get("password","")):
            session.clear(); session["user_id"]=u.id; flash("Вы успешно вошли.","success"); return redirect(url_for("dashboard"))
        flash("Неверный email или пароль либо аккаунт отключён.","danger")
    return render_template("auth.html",mode="login")

@app.route("/logout")
def logout():
    session.clear(); flash("Вы вышли из системы.","info"); return redirect(url_for("index"))

@app.route("/dashboard")
@login_required
def dashboard():
    u=current_user()
    if u.role=="admin": return redirect(url_for("admin"))
    if u.role=="mentor":
        lessons=Lesson.query.filter_by(mentor_id=u.id).order_by(Lesson.scheduled_at.desc()).all()
    else: lessons=Lesson.query.filter_by(student_id=u.id).order_by(Lesson.scheduled_at.desc()).all()
    progress=Progress.query.filter_by(student_id=u.id).all() if u.role=="student" else []
    notifications=Notification.query.filter_by(user_id=u.id).order_by(Notification.created_at.desc()).limit(8).all()
    return render_template("dashboard.html",lessons=lessons,progress=progress,notifications=notifications)

@app.route("/mentor/<int:user_id>")
def mentor_detail(user_id):
    mentor=User.query.filter_by(id=user_id,role="mentor",is_active=True).first_or_404()
    reviews=Review.query.join(Lesson).filter(Lesson.mentor_id==user_id,Review.is_visible.is_(True)).order_by(Review.created_at.desc()).all()
    return render_template("mentor.html",mentor=mentor,reviews=reviews,subjects=Subject.query.all())

@app.route("/profile",methods=["GET","POST"])
@login_required
def profile():
    u=current_user()
    if request.method=="POST":
        u.full_name=request.form.get("full_name","").strip()
        u.bio=request.form.get("bio","").strip()
        if u.role=="mentor":
            p=u.mentor_profile
            p.experience=request.form.get("experience","")
            p.teaching_format=request.form.get("teaching_format","Онлайн")
            p.hourly_rate=float(request.form.get("hourly_rate") or 0)
            MentorSubject.query.filter_by(mentor_id=p.id).delete()
            for sid in request.form.getlist("subjects"):
                db.session.add(MentorSubject(mentor_id=p.id,subject_id=int(sid),proficiency_level=request.form.get("level","Средний"),description=request.form.get("subject_description","")))
        db.session.commit(); flash("Профиль сохранён.","success"); return redirect(url_for("profile"))
    return render_template("profile.html",u=u,subjects=Subject.query.order_by(Subject.name).all())

@app.route("/book/<int:mentor_id>",methods=["POST"])
@login_required
def book(mentor_id):
    u=current_user()
    if u.role!="student": abort(403)
    mentor=User.query.filter_by(id=mentor_id,role="mentor",is_active=True).first_or_404()
    try:
        scheduled=datetime.strptime(request.form["scheduled_at"],"%Y-%m-%dT%H:%M")
        sid=int(request.form["subject_id"]); duration=int(request.form.get("duration",60))
        if scheduled <= datetime.now(): raise ValueError()
        if Lesson.query.filter(Lesson.mentor_id==mentor.id,Lesson.scheduled_at==scheduled,Lesson.status.in_(["Ожидает подтверждения","Подтверждено"])).first(): 
            flash("Это время уже занято. Выберите другой слот.","danger"); return redirect(url_for("mentor_detail",user_id=mentor.id))
        if not MentorSubject.query.filter_by(mentor_id=mentor.mentor_profile.id,subject_id=sid).first(): abort(400)
        lesson=Lesson(student_id=u.id,mentor_id=mentor.id,subject_id=sid,scheduled_at=scheduled,duration=duration,format=request.form.get("format","Онлайн"),topic=request.form.get("topic",""))
        db.session.add(lesson); db.session.flush(); notify(mentor.id,f"Новая заявка на занятие от {u.full_name}."); db.session.commit()
        flash("Заявка отправлена наставнику.","success")
    except (ValueError,KeyError): flash("Проверьте дату, время и продолжительность.","danger")
    return redirect(url_for("dashboard"))

@app.route("/lesson/<int:lesson_id>/<action>",methods=["POST"])
@login_required
def lesson_action(lesson_id,action):
    l=Lesson.query.get_or_404(lesson_id); u=current_user()
    if u.id not in (l.student_id,l.mentor_id) and u.role!="admin": abort(403)
    allowed={"confirm":"Подтверждено","reject":"Отклонено","complete":"Завершено","cancel":"Отменено"}
    if action not in allowed: abort(404)
    if action in ("confirm","reject") and u.id!=l.mentor_id: abort(403)
    if action=="complete" and u.id not in (l.mentor_id,l.student_id): abort(403)
    if action=="confirm" and l.status!="Ожидает подтверждения": abort(400)
    if action=="complete" and l.status!="Подтверждено": abort(400)
    if action=="cancel" and l.status in ("Завершено","Отменено","Отклонено"): abort(400)
    l.status=allowed[action]
    target=l.student_id if u.id==l.mentor_id else l.mentor_id
    notify(target,f"Статус занятия #{l.id}: {l.status}."); db.session.commit()
    flash("Статус занятия обновлён.","success"); return redirect(url_for("dashboard"))

@app.route("/lesson/<int:lesson_id>/review",methods=["POST"])
@login_required
def review(lesson_id):
    l=Lesson.query.get_or_404(lesson_id)
    if l.student_id!=current_user().id or l.status!="Завершено" or l.review: abort(403)
    rating=int(request.form.get("rating",0))
    if rating not in range(1,6): abort(400)
    db.session.add(Review(lesson_id=l.id,author_id=current_user().id,rating=rating,comment=request.form.get("comment","")[:1000]))
    db.session.commit(); update_rating(l.mentor_id); flash("Спасибо за отзыв!","success"); return redirect(url_for("dashboard"))

def update_rating(mentor_id):
    p=User.query.get(mentor_id).mentor_profile
    avg=db.session.query(func.avg(Review.rating)).join(Lesson).filter(Lesson.mentor_id==mentor_id,Review.is_visible.is_(True)).scalar()
    p.rating=round(float(avg or 0),2); db.session.commit()

@app.route("/progress",methods=["GET","POST"])
@role_required("student")
def progress_page():
    if request.method=="POST":
        percent=max(0,min(100,int(request.form.get("progress_percent",0))))
        db.session.add(Progress(student_id=current_user().id,subject_id=int(request.form["subject_id"]),goal=request.form["goal"],progress_note=request.form.get("progress_note",""),progress_percent=percent))
        db.session.commit(); flash("Учебная цель добавлена.","success"); return redirect(url_for("progress_page"))
    items=Progress.query.filter_by(student_id=current_user().id).order_by(Progress.updated_at.desc()).all()
    return render_template("progress.html",items=items,subjects=Subject.query.all())

@app.route("/admin")
@role_required("admin")
def admin():
    page = max(1, request.args.get("page", 1, type=int))
    per_page = min(max(1, request.args.get("per_page", 25, type=int)), 100)
    role_filter = request.args.get("role", "").strip()
    q = request.args.get("q", "").strip()

    total_users = User.query.count()
    students_count = User.query.filter_by(role="student").count()
    mentors_count = User.query.filter_by(role="mentor").count()
    admins_count = User.query.filter_by(role="admin").count()

    users_query = User.query
    if role_filter in ("student", "mentor", "admin"):
        users_query = users_query.filter_by(role=role_filter)
    if q:
        users_query = users_query.filter(
            or_(User.full_name.ilike(f"%{q}%"), User.email.ilike(f"%{q}%"))
        )

    pagination = users_query.order_by(User.id.desc()).paginate(page=page, per_page=per_page, error_out=False)
    return render_template(
        "admin.html",
        users=pagination.items,
        pagination=pagination,
        role_filter=role_filter,
        q=q,
        total_users=total_users,
        students_count=students_count,
        mentors_count=mentors_count,
        admins_count=admins_count,
        lessons=Lesson.query.order_by(Lesson.scheduled_at.desc()).limit(12).all(),
        reviews=Review.query.order_by(Review.created_at.desc()).all(),
    )

@app.route("/admin/user/<int:user_id>/toggle",methods=["POST"])
@role_required("admin")
def toggle_user(user_id):
    u=User.query.get_or_404(user_id)
    if u.id==current_user().id: flash("Нельзя отключить собственный аккаунт.","warning")
    else: u.is_active=not u.is_active; db.session.commit(); flash("Статус аккаунта изменён.","success")
    return redirect(url_for("admin"))

@app.route("/admin/review/<int:review_id>/toggle",methods=["POST"])
@role_required("admin")
def toggle_review(review_id):
    r=Review.query.get_or_404(review_id); r.is_visible=not r.is_visible; db.session.commit(); update_rating(r.lesson.mentor_id)
    return redirect(url_for("admin"))

@app.route("/analytics")
@role_required("admin")
def analytics():
    period=request.args.get("period","30")
    subject=request.args.get("subject","")
    data=get_analytics(period,subject)
    return render_template("analytics.html",data=data,period=period,subject=subject,subjects=Subject.query.all())

@app.route("/admin/generate-data",methods=["POST"])
@role_required("admin")
def generate_data_route():
    count=generate_events(int(request.form.get("count",10000)))
    flash(f"Создано {count:,} синтетических событий.".replace(","," "),"success")
    return redirect(url_for("analytics"))

@app.route("/admin/run-etl",methods=["POST"])
@role_required("admin")
def etl_route():
    result=run_etl()
    flash(f"ETL завершён: обработано {result['processed']} из {result['source']} событий. Файл: data/analytics.parquet или CSV.","success")
    return redirect(url_for("analytics"))

def seed():
    if Subject.query.count()==0:
        names=["Математика","Программирование","Английский язык","Физика","История","Базы данных","Алгоритмы","Веб-разработка","Химия","Экономика"]
        for n in names: db.session.add(Subject(name=n,description=f"Занятия и помощь по предмету {n}"))
        db.session.commit()
    if not User.query.filter_by(email="admin@studymate.local").first():
        a=User(full_name="Администратор StudyMate",email="admin@studymate.local",role="admin"); a.set_password("admin123"); db.session.add(a)
    if User.query.filter_by(email="mentor@studymate.local").first() is None:
        m=User(full_name="Александр Иванов",email="mentor@studymate.local",role="mentor",bio="Помогаю разобраться в сложных темах и подготовиться к экзаменам.")
        m.set_password("mentor123"); db.session.add(m); db.session.flush()
        p=MentorProfile(user_id=m.id,experience="3 года",teaching_format="Онлайн",hourly_rate=500,rating=4.8); db.session.add(p); db.session.flush()
        for s in Subject.query.limit(3): db.session.add(MentorSubject(mentor_id=p.id,subject_id=s.id,proficiency_level="Продвинутый",description="Индивидуальные занятия с практикой."))
    if User.query.filter_by(email="student@studymate.local").first() is None:
        s=User(full_name="Мария Петрова",email="student@studymate.local",role="student",bio="Студентка, изучаю IT.")
        s.set_password("student123"); db.session.add(s)
    db.session.commit()

with app.app_context():
    db.create_all()
    seed()

if __name__=="__main__":
    app.run(debug=True)


@app.route("/messages")
def messages():
    user = current_user()
    if not user:
        return redirect(url_for("login"))

    sent_ids = {m.recipient_id for m in Message.query.filter_by(sender_id=user.id).all()}
    recv_ids = {m.sender_id for m in Message.query.filter_by(recipient_id=user.id).all()}

    lesson_partner_ids = set()
    for l in Lesson.query.filter(or_(Lesson.student_id == user.id, Lesson.mentor_id == user.id)).all():
        partner_id = l.mentor_id if l.student_id == user.id else l.student_id
        if partner_id:
            lesson_partner_ids.add(partner_id)

    partner_ids = (sent_ids | recv_ids | lesson_partner_ids) - {user.id}
    partners = User.query.filter(User.id.in_(partner_ids)).all() if partner_ids else []

    dialogs = []
    for p in partners:
        last_msg = (
            Message.query.filter(
                or_(
                    and_(Message.sender_id == user.id, Message.recipient_id == p.id),
                    and_(Message.sender_id == p.id, Message.recipient_id == user.id),
                )
            )
            .order_by(Message.created_at.desc(), Message.id.desc())
            .first()
        )
        dialogs.append({"partner": p, "last_message": last_msg})

    dialogs.sort(
        key=lambda item: item["last_message"].created_at if item["last_message"] else datetime.min,
        reverse=True,
    )
    return render_template("messages.html", dialogs=dialogs, current_user=user)


@app.route("/chat/<int:user_id>", methods=["GET", "POST"])
def chat(user_id):
    user = current_user()
    if not user:
        return redirect(url_for("login"))

    if user.id == user_id:
        flash("Нельзя открыть чат с самим собой.", "error")
        return redirect(url_for("dashboard"))

    partner = User.query.get_or_404(user_id)

    if request.method == "POST":
        body = (request.form.get("body") or "").strip()
        lesson_id = request.form.get("lesson_id", type=int)
        if not body:
            flash("Введите текст сообщения.", "error")
            return redirect(url_for("chat", user_id=partner.id))

        msg = Message(
            sender_id=user.id,
            recipient_id=partner.id,
            lesson_id=lesson_id,
            body=body,
        )
        db.session.add(msg)

        if "Notification" in globals():
            notif = Notification(
                user_id=partner.id,
                message=f"Новое сообщение от {getattr(user, 'name', None) or user.email}: «{body[:60]}»",
            )
            db.session.add(notif)

        db.session.commit()
        return redirect(url_for("chat", user_id=partner.id))

    chat_messages = (
        Message.query.filter(
            or_(
                and_(Message.sender_id == user.id, Message.recipient_id == partner.id),
                and_(Message.sender_id == partner.id, Message.recipient_id == user.id),
            )
        )
        .order_by(Message.created_at.asc(), Message.id.asc())
        .all()
    )
    return render_template("chat.html", partner=partner, messages=chat_messages, current_user=user)


@app.route("/api/ai-assistant", methods=["POST"])
def api_ai_assistant():
    data = request.get_json(silent=True) or {}
    prompt = (data.get("prompt") or request.form.get("prompt") or "").strip()
    if not prompt:
        return jsonify({"ok": False, "error": "Введите вопрос"}), 400

    reply = ask_ai(prompt)
    return jsonify({"ok": True, "reply": reply})


@app.route("/ai-assistant")
def ai_assistant_page():
    user = current_user() if "current_user" in globals() else None
    return render_template("ai_assistant.html", current_user=user)



def get_user_display_name(u):
    if not u:
        return "Пользователь"
    name = getattr(u, "name", None)
    if name and str(name).strip():
        return str(name).strip()
    email = getattr(u, "email", "") or ""
    return email.split("@")[0] if "@" in email else (email or f"User #{u.id}")


def compute_gamification(user):
    if not user:
        return {
            "points": 0,
            "level": 1,
            "points_to_next": 50,
            "level_progress_pct": 0,
            "badges": [],
            "stats": {"lessons": 0, "confirmed_lessons": 0, "completed_lessons": 0, "reviews": 0, "progress": 0, "messages": 0},
        }

    points = 0
    badges = []

    lessons_count = 0
    confirmed_lessons = 0
    completed_lessons = 0
    if "Lesson" in globals():
        try:
            user_lessons = Lesson.query.filter(
                or_(Lesson.student_id == user.id, Lesson.mentor_id == user.id)
            ).all()
            lessons_count = len(user_lessons)
            for l in user_lessons:
                st = (getattr(l, "status", "") or "").lower()
                if "confirm" in st or "подтверж" in st:
                    confirmed_lessons += 1
                if "complet" in st or "finish" in st or "заверш" in st:
                    completed_lessons += 1
        except Exception:
            lessons_count = 0
    points += lessons_count * 25

    reviews_count = 0
    if "Review" in globals():
        try:
            col = getattr(Review, "author_id", None) or getattr(Review, "student_id", None) or getattr(Review, "user_id", None)
            if col is not None:
                reviews_count = Review.query.filter(col == user.id).count()
        except Exception:
            reviews_count = 0
    points += reviews_count * 15

    progress_count = 0
    if "Progress" in globals():
        try:
            col = getattr(Progress, "student_id", None) or getattr(Progress, "user_id", None)
            if col is not None:
                progress_count = Progress.query.filter(col == user.id).count()
        except Exception:
            progress_count = 0
    points += progress_count * 20

    messages_count = 0
    if "Message" in globals():
        try:
            messages_count = Message.query.filter_by(sender_id=user.id).count()
        except Exception:
            messages_count = 0
    points += messages_count * 5

    if lessons_count >= 1:
        badges.append({"title": "Первый шаг", "desc": "Участие в первом занятии на StudyMate"})
    if lessons_count >= 5:
        badges.append({"title": "Активный ученик / наставник", "desc": "5 и более занятий"})
    if messages_count >= 5:
        badges.append({"title": "На связи", "desc": "Отправлено 5+ сообщений в чатах"})
    if progress_count >= 2 or reviews_count >= 2:
        badges.append({"title": "Движение к цели", "desc": "Отмечены учебные цели или отзывы"})
    if points >= 100:
        badges.append({"title": "Schoolhouse Spirit", "desc": "Набрано 100+ очков активности"})

    level = max(1, points // 50 + 1)
    in_current_level = points % 50
    points_to_next = 50 - in_current_level
    level_progress_pct = int((in_current_level / 50) * 100)

    return {
        "points": points,
        "level": level,
        "points_to_next": points_to_next,
        "level_progress_pct": level_progress_pct,
        "badges": badges,
        "stats": {
            "lessons": lessons_count,
            "confirmed_lessons": confirmed_lessons,
            "completed_lessons": completed_lessons,
            "reviews": reviews_count,
            "progress": progress_count,
            "messages": messages_count,
        },
    }


@app.context_processor
def inject_studymate_helpers():
    u = current_user() if "current_user" in globals() else None
    return {
        "display_name": get_user_display_name,
        "user_gamification": compute_gamification(u),
    }



@app.route("/lesson/<int:lesson_id>/meeting", methods=["POST"])
def update_lesson_meeting(lesson_id):
    u = current_user() if "current_user" in globals() else None
    if not u:
        return redirect(url_for("login"))

    lesson = Lesson.query.get_or_404(lesson_id)
    if lesson.mentor_id != u.id:
        flash("Только наставник может изменять ссылку на Discord-урок.", "error")
        return redirect(url_for("dashboard"))

    raw_url = "".join((request.form.get("meeting_url") or "").split())
    if raw_url and not (raw_url.startswith("http://") or raw_url.startswith("https://")):
        raw_url = "https://" + raw_url
    if raw_url and not ("discord.gg/" in raw_url or "discord.com/" in raw_url):
        flash("Укажите корректную ссылку-приглашение Discord (например, https://discord.gg/...).", "error")
        return redirect(url_for("dashboard"))

    lesson.meeting_url = raw_url or None
    db.session.commit()
    flash("Ссылка на Discord сохранена!", "success")
    return redirect(url_for("dashboard"))


def sync_upcoming_lesson_notifications(user):
    if not user or "Lesson" not in globals() or "Notification" not in globals():
        return
    try:
        from datetime import datetime
        now = datetime.now()
        lessons = Lesson.query.filter(
            or_(Lesson.student_id == user.id, Lesson.mentor_id == user.id)
        ).all()

        changed = False
        for l in lessons:
            st = (getattr(l, "status", "") or "").strip()
            if st in ("Отменено", "Отклонено", "Завершено"):
                continue
            sched = getattr(l, "scheduled_at", None)
            if not sched:
                continue

            delta_sec = (sched - now).total_seconds()
            subj_name = getattr(getattr(l, "subject", None), "name", None) or getattr(l, "topic", None) or "Занятие"

            stage = None
            msg = None
            if 0 < delta_sec <= 300:
                mins = max(1, int((delta_sec + 59) // 60))
                stage = "soon"
                msg = f"Урок «{subj_name}» начнётся через {mins} мин."
            elif -1800 <= delta_sec <= 0:
                stage = "started"
                msg = f"Урок «{subj_name}» начался!"

            if not msg:
                continue

            # 1. Уведомление в кабинете (без дублей по стадии и предмету)
            prefix = f"Урок «{subj_name}» начнётся через " if stage == "soon" else f"Урок «{subj_name}» начался!"
            existing_notif = None
            user_notifs = Notification.query.filter_by(user_id=user.id).all()
            for n in user_notifs:
                txt_n = getattr(n, "message", "") or ""
                if stage == "soon" and txt_n.startswith(prefix):
                    existing_notif = n
                    break
                if stage == "started" and txt_n == prefix:
                    existing_notif = n
                    break

            if not existing_notif:
                n_kwargs = {"user_id": user.id, "message": msg}
                if hasattr(Notification, "created_at"):
                    n_kwargs["created_at"] = now
                db.session.add(Notification(**n_kwargs))
                changed = True

            # 2. Напоминание в личный чат между студентом и ментором
            if "Message" in globals() and getattr(l, "student_id", None) and getattr(l, "mentor_id", None):
                sender_id = l.mentor_id if user.id == l.mentor_id else l.student_id
                receiver_id = l.student_id if sender_id == l.mentor_id else l.mentor_id

                chat_tag = f"[Урок #{l.id} · {stage}]"
                chat_text = f"{chat_tag} {msg}"
                if getattr(l, "meeting_url", None):
                    chat_text += f" Discord: {l.meeting_url.strip()}"

                already_in_chat = False
                try:
                    recent_msgs = Message.query.filter_by(sender_id=sender_id).all()
                    for m in recent_msgs:
                        m_body = (
                            getattr(m, "content", None)
                            or getattr(m, "body", None)
                            or getattr(m, "text", None)
                            or getattr(m, "message", None)
                            or ""
                        )
                        if chat_tag in m_body:
                            already_in_chat = True
                            break
                except Exception:
                    already_in_chat = True

                if not already_in_chat:
                    m_kwargs = {}
                    if hasattr(Message, "sender_id"):
                        m_kwargs["sender_id"] = sender_id
                    if hasattr(Message, "receiver_id"):
                        m_kwargs["receiver_id"] = receiver_id
                    elif hasattr(Message, "recipient_id"):
                        m_kwargs["recipient_id"] = receiver_id

                    if hasattr(Message, "content"):
                        m_kwargs["content"] = chat_text
                    elif hasattr(Message, "body"):
                        m_kwargs["body"] = chat_text
                    elif hasattr(Message, "text"):
                        m_kwargs["text"] = chat_text
                    elif hasattr(Message, "message"):
                        m_kwargs["message"] = chat_text

                    if hasattr(Message, "created_at"):
                        m_kwargs["created_at"] = now
                    elif hasattr(Message, "timestamp"):
                        m_kwargs["timestamp"] = now

                    if "sender_id" in m_kwargs and ("receiver_id" in m_kwargs or "recipient_id" in m_kwargs) and len(m_kwargs) >= 3:
                        db.session.add(Message(**m_kwargs))
                        changed = True

        if changed:
            db.session.commit()
    except Exception:
        db.session.rollback()


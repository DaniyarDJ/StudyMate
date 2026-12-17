import random
from datetime import datetime, timedelta
from werkzeug.security import generate_password_hash
import app as app_module

db = app_module.db
flask_app = app_module.app

User = getattr(app_module, "User", None)
Subject = getattr(app_module, "Subject", None)
MentorProfile = getattr(app_module, "MentorProfile", None)
MentorSubject = getattr(app_module, "MentorSubject", None)
Availability = getattr(app_module, "Availability", None)
Lesson = getattr(app_module, "Lesson", None)
Review = getattr(app_module, "Review", None)
Progress = getattr(app_module, "Progress", None)

FIRST_NAMES = [
    "Алия", "Тимур", "Айдай", "Бектур", "Алина", "Руслан", "Медина", "Эрлан",
    "Камила", "Азамат", "Нурай", "Дастан", "Сабина", "Максат", "Асель", "Ислам",
    "Жасмин", "Артур", "Диана", "Эмиль", "Мадина", "Нурбек", "София", "Амир"
]

LAST_NAMES = [
    "Осмонов", "Токтосунов", "Кадыров", "Ибраимов", "Асанов", "Жумабеков",
    "Султанов", "Мамытов", "Бекболотов", "Керимов", "Усенов", "Рыскулов",
    "Абдыкадыров", "Таалайбеков", "Эргешов", "Садыков", "Мусаев", "Волков"
]

DEFAULT_SUBJECTS = [
    ("Математика", "Алгебра, матанализ, линейная алгебра и теория вероятностей"),
    ("Программирование", "Алгоритмы, структуры данных, Python, Java и C++"),
    ("Базы данных", "SQL, проектирование схем, индексы, транзакции и аналитика"),
    ("Веб-разработка", "HTML, CSS, JavaScript, REST API и серверная разработка"),
    ("Алгоритмы", "Сложность алгоритмов, графы, динамическое программирование"),
    ("Английский язык", "Разговорная практика, грамматика, чтение и подготовка к выступлениям"),
]

MENTOR_BIOS = [
    "Помогаю разобраться в сложных темах простыми примерами и практикой на реальных задачах.",
    "Готовлю к контрольным, экзаменам и курсовым проектам с пошаговым разбором ошибок.",
    "Фокус на глубоком понимании базы, аккуратном коде и уверенной защите работ.",
    "Провожу структурированные разборы задач, ревью кода и тренировочные мини-тесты."
]

STUDENT_BIOS = [
    "Студент, активно прокачиваю учебные дисциплины и готовлюсь к сессии.",
    "Хочу систематизировать знания по ключевым предметам и закрыть пробелы.",
    "Ищу практику, разбор типовых задач и регулярный прогресс по учебным целям."
]


def set_if_exists(obj, **kwargs):
    cols = set(obj.__table__.columns.keys())
    for k, v in kwargs.items():
        if k in cols:
            setattr(obj, k, v)


def ensure_subjects():
    if not Subject:
        return []
    existing = {s.name: s for s in Subject.query.all()}
    for name, desc in DEFAULT_SUBJECTS:
        if name not in existing:
            s = Subject()
            set_if_exists(s, name=name, title=name, description=desc)
            db.session.add(s)
            existing[name] = s
    db.session.commit()
    return list(Subject.query.all())


def make_user(idx, role):
    fn = FIRST_NAMES[idx % len(FIRST_NAMES)]
    ln = LAST_NAMES[(idx * 3 + (0 if role == "student" else 7)) % len(LAST_NAMES)]
    full_name = f"{fn} {ln} #{idx + 1}"
    email = f"{role}{idx + 1:03d}@studymate.local"

    existing = User.query.filter_by(email=email).first()
    if existing:
        return existing

    u = User()
    bio = random.choice(STUDENT_BIOS if role == "student" else MENTOR_BIOS)
    set_if_exists(
        u,
        name=full_name,
        full_name=full_name,
        username=f"{role}_{idx + 1:03d}",
        email=email,
        password_hash=generate_password_hash("StudyMate123!"),
        password=generate_password_hash("StudyMate123!"),
        role=role,
        is_active=True,
        active=True,
        status="active",
        bio=bio,
        about=bio,
    )
    db.session.add(u)
    return u


def main():
    random.seed(42)
    with flask_app.app_context():
        if not User:
            print("Модель User не найдена в app.py")
            return

        subjects = ensure_subjects()
        students = [make_user(i, "student") for i in range(100)]
        mentors = [make_user(i, "mentor") for i in range(100)]
        db.session.flush()

        for i, mentor in enumerate(mentors):
            chosen_subjects = random.sample(subjects, k=min(len(subjects), random.randint(1, 3)))
            rate = random.choice([500, 700, 800, 1000, 1200, 1500])
            rating = round(random.uniform(4.3, 5.0), 1)
            exp_years = random.randint(1, 6)
            fmt = random.choice(["Онлайн", "Очно", "Онлайн / Очно"])

            mentor_profile_obj = None
            if MentorProfile:
                mp = MentorProfile.query.filter_by(user_id=mentor.id).first() if "user_id" in MentorProfile.__table__.columns else None
                if not mp:
                    mp = MentorProfile()
                    set_if_exists(
                        mp,
                        user_id=mentor.id,
                        mentor_id=mentor.id,
                        experience_years=exp_years,
                        experience=f"{exp_years} лет опыта",
                        format=fmt,
                        hourly_rate=rate,
                        rate=rate,
                        rating=rating,
                        bio=mentor.bio if hasattr(mentor, "bio") else "",
                    )
                    db.session.add(mp)
                    db.session.flush()
                mentor_profile_obj = mp

            set_if_exists(
                mentor,
                experience_years=exp_years,
                experience=f"{exp_years} лет опыта",
                format=fmt,
                hourly_rate=rate,
                rating=rating,
            )

            if MentorSubject and subjects:
                owner_id = mentor_profile_obj.id if mentor_profile_obj and "mentor_profile_id" in MentorSubject.__table__.columns else mentor.id
                for subj in chosen_subjects:
                    ms = MentorSubject()
                    set_if_exists(
                        ms,
                        mentor_profile_id=owner_id,
                        mentor_id=mentor.id,
                        subject_id=subj.id,
                        proficiency_level=random.choice(["Уверенный", "Продвинутый", "Эксперт"]),
                        description=f"Разбор задач и практики по предмету «{subj.name}».",
                    )
                    db.session.add(ms)

            if Availability:
                owner_id = mentor_profile_obj.id if mentor_profile_obj and "mentor_profile_id" in Availability.__table__.columns else mentor.id
                for day in random.sample(range(0, 7), k=3):
                    start_h = random.choice([10, 14, 16, 18])
                    av = Availability()
                    set_if_exists(
                        av,
                        mentor_profile_id=owner_id,
                        mentor_id=mentor.id,
                        weekday=day,
                        start_time=f"{start_h:02d}:00",
                        end_time=f"{start_h + 2:02d}:00",
                    )
                    db.session.add(av)

        if Progress and subjects:
            for st in students:
                for subj in random.sample(subjects, k=min(len(subjects), 2)):
                    pct = random.choice([15, 30, 50, 70, 85, 100])
                    p = Progress()
                    set_if_exists(
                        p,
                        student_id=st.id,
                        user_id=st.id,
                        subject_id=subj.id,
                        goal=f"Освоить ключевые темы по предмету «{subj.name}»",
                        progress_note="Регулярная практика и разбор заданий с наставником",
                        progress_percent=pct,
                    )
                    db.session.add(p)

        if Lesson and subjects:
            statuses = ["Завершено", "Подтверждено", "Ожидает подтверждения", "Отменено"]
            for i in range(150):
                st = students[i % len(students)]
                mt = mentors[(i * 3) % len(mentors)]
                subj = subjects[i % len(subjects)]
                status = statuses[i % len(statuses)]
                dt = datetime.utcnow() + timedelta(days=random.randint(-20, 14), hours=random.randint(9, 20))

                lesson = Lesson()
                set_if_exists(
                    lesson,
                    student_id=st.id,
                    mentor_id=mt.id,
                    subject_id=subj.id,
                    scheduled_at=dt,
                    duration=random.choice([45, 60, 90]),
                    format=random.choice(["Онлайн", "Очно"]),
                    status=status,
                    topic=f"Практическое занятие по теме «{subj.name}» #{i + 1}",
                )
                db.session.add(lesson)
                db.session.flush()

                if Review and status == "Завершено" and i % 2 == 0:
                    rev = Review()
                    set_if_exists(
                        rev,
                        lesson_id=lesson.id,
                        author_id=st.id,
                        student_id=st.id,
                        mentor_id=mt.id,
                        rating=random.randint(4, 5),
                        comment="Отличное занятие, всё понятно объяснили и разобрали практику.",
                        is_visible=True,
                    )
                    db.session.add(rev)

        db.session.commit()
        print("Готово! Добавлены 100 студентов и 100 менторов с заполненными данными.")


if __name__ == "__main__":
    main()

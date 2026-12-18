from datetime import datetime, timedelta
from werkzeug.security import generate_password_hash
from app import app, db, User, MentorProfile, MentorSubject, Subject

STUDENTS_COUNT = 5000
MENTORS_COUNT = 5000
BATCH_SIZE = 500

FIRST_NAMES = [
    "Данияр", "Амир", "Эмиль", "Тимур", "Азамат", "Нурбек", "Алина", "Мария",
    "Елена", "Айдана", "София", "Дмитрий", "Артур", "Руслан", "Камила", "Диана",
]
LAST_NAMES = [
    "Джапаров", "Иванов", "Петров", "Смирнов", "Ким", "Осмонов", "Алиев",
    "Соколов", "Волков", "Морозов", "Новиков", "Федоров", "Белов", "Орлов",
]

def seed_users():
    with app.app_context():
        db.create_all()
        subject_ids = [s.id for s in Subject.query.order_by(Subject.id).all()]
        password_hash = generate_password_hash("StudyMate123!")
        now = datetime.utcnow()

        existing_emails = {row[0] for row in db.session.query(User.email).all()}
        to_create = []

        for i in range(1, STUDENTS_COUNT + 1):
            email = f"student{i:05d}@seed.studymate.local"
            if email not in existing_emails:
                to_create.append({
                    "full_name": f"{FIRST_NAMES[i % len(FIRST_NAMES)]} {LAST_NAMES[(i * 3) % len(LAST_NAMES)]} #{i}",
                    "email": email,
                    "password_hash": password_hash,
                    "role": "student",
                    "bio": "Студент платформы StudyMate.",
                    "is_active": True,
                    "created_at": now - timedelta(minutes=STUDENTS_COUNT - i),
                })

        for i in range(1, MENTORS_COUNT + 1):
            email = f"mentor{i:05d}@seed.studymate.local"
            if email not in existing_emails:
                to_create.append({
                    "full_name": f"{FIRST_NAMES[(i * 5) % len(FIRST_NAMES)]} {LAST_NAMES[(i * 7) % len(LAST_NAMES)]} #{i}",
                    "email": email,
                    "password_hash": password_hash,
                    "role": "mentor",
                    "bio": "Наставник StudyMate, помогаю с подготовкой и разбором задач.",
                    "is_active": True,
                    "created_at": now - timedelta(minutes=MENTORS_COUNT - i),
                })

        for start in range(0, len(to_create), BATCH_SIZE):
            db.session.bulk_insert_mappings(User, to_create[start:start + BATCH_SIZE])
            db.session.commit()

        mentors = (
            db.session.query(User.id)
            .outerjoin(MentorProfile, MentorProfile.user_id == User.id)
            .filter(User.role == "mentor", MentorProfile.id.is_(None))
            .all()
        )
        profiles = [
            {
                "user_id": uid,
                "experience": f"{1 + (idx % 7)} лет",
                "teaching_format": "Онлайн" if idx % 2 else "Гибрид",
                "hourly_rate": float(300 + (idx % 10) * 100),
                "rating": round(4.0 + (idx % 10) * 0.1, 1),
            }
            for idx, (uid,) in enumerate(mentors, start=1)
        ]
        for start in range(0, len(profiles), BATCH_SIZE):
            db.session.bulk_insert_mappings(MentorProfile, profiles[start:start + BATCH_SIZE])
            db.session.commit()

        if subject_ids:
            existing_mentor_ids = {
                row[0] for row in db.session.query(MentorSubject.mentor_id).distinct().all()
            }
            all_profiles = db.session.query(MentorProfile.id).all()
            mentor_subjects = [
                {
                    "mentor_id": pid,
                    "subject_id": subject_ids[idx % len(subject_ids)],
                    "proficiency_level": "Продвинутый" if idx % 2 else "Средний",
                    "description": "Индивидуальные занятия и разбор практики.",
                }
                for idx, (pid,) in enumerate(all_profiles)
                if pid not in existing_mentor_ids
            ]
            for start in range(0, len(mentor_subjects), BATCH_SIZE):
                db.session.bulk_insert_mappings(MentorSubject, mentor_subjects[start:start + BATCH_SIZE])
                db.session.commit()

        for role in ("admin", "student", "mentor"):
            print(f"{role}: {User.query.filter_by(role=role).count()}")

if __name__ == "__main__":
    seed_users()

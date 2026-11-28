"""Données de DÉMONSTRATION. Tous les comptes ont une adresse @demo.local.

  python manage.py seed_demo          # crée les données de démo
  python manage.py seed_demo --clear  # supprime uniquement les données de démo
"""
import random
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.db import transaction
from django.http import QueryDict
from django.utils import timezone

from apps.accounts.models import User
from apps.assessments.models import Assignment, Choice, Grade, Question, Quiz, Submission
from apps.assessments.services import grade_quiz
from apps.communication.models import ForumPost, ForumThread, Message
from apps.communication.services import notify
from apps.core.models import PlatformSettings
from apps.courses.models import Category, Chapter, Course, Enrollment, Lesson, Resource
from apps.learning.models import LessonProgress
from apps.learning.services import log_activity

DOMAIN = "@demo.local"
PASSWORD = "Demo1234!"

ACCOUNTS = [
    ("admin", "Amira", "Ben Salah", "admin"),
    ("prof.karim", "Karim", "Mansouri", "teacher"),
    ("prof.leila", "Leïla", "Trabelsi", "teacher"),
    ("resp.sami", "Sami", "Haddad", "coordinator"),
    ("etu.yasmine", "Yasmine", "Gharbi", "student"),
    ("etu.omar", "Omar", "Jlassi", "student"),
    ("etu.nour", "Nour", "Bouzid", "student"),
    ("etu.ali", "Ali", "Chaabane", "student"),
    ("etu.salma", "Salma", "Dridi", "student"),
]

COURSES = [
    ("prof.karim", "Introduction à Python", "Les bases de la programmation avec Python : variables, conditions, boucles et fonctions.", "Informatique", "beginner", [
        ("Premiers pas", ["Installer Python", "Variables et types", "Afficher et lire des données"]),
        ("Contrôle du flux", ["Conditions if / else", "Boucles for et while"]),
        ("Fonctions", ["Définir une fonction", "Paramètres et valeurs de retour"]),
    ]),
    ("prof.karim", "Bases de données relationnelles", "Modèle relationnel, SQL et conception d'un schéma cohérent.", "Informatique", "intermediate", [
        ("Concepts", ["Tables, clés et relations", "Normalisation"]),
        ("SQL", ["SELECT et filtres", "Jointures", "Agrégations"]),
    ]),
    ("prof.leila", "Gestion de projet Agile", "Scrum, backlog, sprints et rôles dans une équipe agile.", "Gestion", "beginner", [
        ("Les fondamentaux", ["Le manifeste agile", "Les rôles Scrum"]),
        ("En pratique", ["Planifier un sprint", "La rétrospective"]),
    ]),
]


class Command(BaseCommand):
    help = "Crée (ou supprime avec --clear) les données de démonstration."

    def add_arguments(self, parser):
        parser.add_argument("--clear", action="store_true", help="Supprime les données de démonstration")

    @transaction.atomic
    def handle(self, *args, **opts):
        if opts["clear"]:
            courses = Course.objects.filter(teacher__email__endswith=DOMAIN).delete()
            users = User.objects.filter(email__endswith=DOMAIN).delete()
            self.stdout.write(self.style.SUCCESS(f"Données de démonstration supprimées. {courses[0] + users[0]} objets."))
            return
        if User.objects.filter(email__endswith=DOMAIN).exists():
            self.stdout.write(self.style.WARNING("Les données de démonstration existent déjà. Utilisez --clear pour les supprimer d'abord."))
            return
        random.seed(7)
        PlatformSettings.load()
        users = {}
        for username, first, last, role in ACCOUNTS:
            users[username] = User.objects.create_user(username=username, email=f"{username}{DOMAIN}", password=PASSWORD, first_name=first, last_name=last, role=role)
        students = [u for u in users.values() if u.role == "student"]
        now = timezone.now()

        for teacher, title, desc, cat, level, chapters in COURSES:
            category, _ = Category.objects.get_or_create(name=cat)
            course = Course.objects.create(teacher=users[teacher], title=title, description=desc, category=category, level=level, status="published")
            all_lessons = []
            for ci, (ch_title, lessons) in enumerate(chapters, 1):
                ch = Chapter.objects.create(course=course, title=ch_title, order=ci)
                for li, lt in enumerate(lessons, 1):
                    lesson = Lesson.objects.create(chapter=ch, title=lt, order=li, content=f"{lt}\n\nContenu de démonstration pour la leçon « {lt} » du cours « {title} ».")
                    all_lessons.append(lesson)
            Resource.objects.create(lesson=all_lessons[0], title="Documentation officielle", kind="link", url="https://docs.python.org/fr/3/")
            Resource.objects.create(lesson=all_lessons[0], title="Vidéo d'introduction", kind="video", url="https://www.youtube.com/watch?v=rfscVS0vtbw")

            quiz = Quiz.objects.create(course=course, title=f"Quiz : {title}", description="Quiz de démonstration corrigé automatiquement.", max_attempts=3, passing_score=50, answers_policy="after_submit", is_published=True, due_date=now + timedelta(days=30))
            q1 = Question.objects.create(quiz=quiz, text="Ce cours est un cours de démonstration.", qtype="single", points=1, order=1)
            Choice.objects.create(question=q1, text="Vrai", is_correct=True)
            Choice.objects.create(question=q1, text="Faux")
            q2 = Question.objects.create(quiz=quiz, text="Quelles réponses sont des nombres pairs ?", qtype="multiple", points=2, order=2)
            for t, ok in (("2", True), ("3", False), ("4", True), ("7", False)):
                Choice.objects.create(question=q2, text=t, is_correct=ok)
            Question.objects.create(quiz=quiz, text="Combien font 3 + 4 ?", qtype="text", points=1, expected_answer="7|sept", order=3)

            assignment = Assignment.objects.create(course=course, title=f"Devoir : {title}", instructions="Rédigez une courte synthèse (10 lignes) des notions vues.", due_date=now + timedelta(days=14), max_grade=20)

            for idx, student in enumerate(students):
                if (idx + course.id) % 5 == 4:
                    continue  # tous les étudiants ne suivent pas tous les cours
                Enrollment.objects.create(student=student, course=course)
                log_activity(student, "enroll", f"Inscription au cours « {title} »", course)
                n_done = random.randint(0, len(all_lessons))
                for lesson in all_lessons[:n_done]:
                    LessonProgress.objects.create(student=student, lesson=lesson, is_completed=True, completed_at=now - timedelta(days=random.randint(0, 20)))
                if n_done:
                    log_activity(student, "lesson", f"Leçon terminée : {all_lessons[n_done - 1].title}", course)
                if idx % 2 == 0:
                    post = QueryDict(mutable=True)
                    post.setlist(f"q{q1.id}", [str(q1.choices.filter(is_correct=True).first().id)])
                    post.setlist(f"q{q2.id}", [str(c.id) for c in q2.choices.filter(is_correct=True)][: random.randint(1, 2)])
                    post.setlist(f"q{quiz.questions.last().id}", ["7"])
                    attempt = grade_quiz(quiz, student, post)
                    log_activity(student, "quiz", f"Quiz « {quiz.title} » : {attempt.score}/{attempt.max_score}", course)
                if idx % 3 == 0:
                    sub = Submission.objects.create(assignment=assignment, student=student, text="Synthèse de démonstration.")
                    if idx % 2 == 0:
                        Grade.objects.create(submission=sub, value=random.choice([11, 13.5, 15, 17]), feedback="Bon travail (commentaire de démonstration).", is_published=True, published_at=now, graded_by=users[teacher])
            thread = ForumThread.objects.create(course=course, author=students[0], title="Question sur le premier chapitre")
            ForumPost.objects.create(thread=thread, author=students[0], content="Bonjour, pouvez-vous préciser ce point du premier chapitre ?")
            ForumPost.objects.create(thread=thread, author=users[teacher], content="Bien sûr : relisez la première leçon, puis posez vos questions ici.")

        Message.objects.create(sender=users["prof.karim"], recipient=students[0], subject="Bienvenue sur la plateforme", body="Bonjour, n'hésitez pas à me contacter pour toute question sur le cours.")
        notify(students, "info", "Bienvenue ! Ceci est un compte de démonstration.", "/dashboard/")
        self.stdout.write(self.style.SUCCESS("Données de démonstration créées."))
        self.stdout.write(f"Mot de passe de tous les comptes : {PASSWORD}")
        for username, _, _, role in ACCOUNTS:
            self.stdout.write(f"  {role:<12} {username}")


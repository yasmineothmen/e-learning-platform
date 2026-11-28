from django import forms

from apps.accounts.models import User
from apps.core.forms import BootstrapFormMixin

from .models import Category, Chapter, Course, Lesson, Resource


class CourseForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Course
        fields = ["title", "description", "cover", "category", "level", "status"]
        widgets = {"description": forms.Textarea(attrs={"rows": 5})}


class ChapterForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Chapter
        fields = ["title", "description"]


class LessonForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Lesson
        fields = ["title", "content"]
        widgets = {"content": forms.Textarea(attrs={"rows": 10})}


class ResourceForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Resource
        fields = ["title", "kind", "file", "url"]

    def clean(self):
        data = super().clean()
        kind, file, url = data.get("kind"), data.get("file"), data.get("url")
        if kind == Resource.Kind.FILE and not file:
            self.add_error("file", "Choisissez un fichier à envoyer.")
        elif kind == Resource.Kind.LINK and not url:
            self.add_error("url", "Indiquez l'adresse du lien.")
        elif kind == Resource.Kind.VIDEO and not (url or file):
            self.add_error("url", "Indiquez un lien vidéo ou envoyez un fichier MP4.")
        if kind == Resource.Kind.FILE or kind == Resource.Kind.LINK:
            pass
        return data


class CategoryForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Category
        fields = ["name"]


class AddStudentForm(BootstrapFormMixin, forms.Form):
    student = forms.ModelChoiceField(queryset=User.objects.none(), label="Étudiant")

    def __init__(self, *args, course=None, **kwargs):
        super().__init__(*args, **kwargs)
        already = course.enrollments.values_list("student_id", flat=True)
        self.fields["student"].queryset = User.objects.filter(role=User.Role.STUDENT, is_active=True).exclude(pk__in=already).order_by("last_name", "username")
        self.fields["student"].label_from_instance = lambda u: f"{u.display_name} ({u.username})"

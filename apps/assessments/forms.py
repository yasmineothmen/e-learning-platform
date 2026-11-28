from django import forms
from django.forms import inlineformset_factory

from apps.core.forms import BootstrapFormMixin, LocalDateTimeField

from .models import Assignment, Choice, Grade, Question, Quiz, Submission


class QuizForm(BootstrapFormMixin, forms.ModelForm):
    due_date = LocalDateTimeField(required=False, label="Date limite")

    class Meta:
        model = Quiz
        fields = ["title", "description", "max_attempts", "due_date", "passing_score", "answers_policy", "is_published"]
        widgets = {"description": forms.Textarea(attrs={"rows": 3})}


class QuestionForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Question
        fields = ["text", "qtype", "points", "expected_answer"]
        widgets = {"text": forms.Textarea(attrs={"rows": 3})}


class ChoiceForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Choice
        fields = ["text", "is_correct"]


ChoiceFormSet = inlineformset_factory(Question, Choice, form=ChoiceForm, extra=3, can_delete=True)


class AssignmentForm(BootstrapFormMixin, forms.ModelForm):
    due_date = LocalDateTimeField(required=False, label="Date limite")

    class Meta:
        model = Assignment
        fields = ["title", "instructions", "due_date", "max_grade", "allow_late", "attachment", "is_published"]
        widgets = {"instructions": forms.Textarea(attrs={"rows": 5})}


class SubmissionForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Submission
        fields = ["file", "text"]
        widgets = {"text": forms.Textarea(attrs={"rows": 4})}

    def clean(self):
        data = super().clean()
        has_file = data.get("file") or (self.instance.pk and self.instance.file)
        if not has_file and not data.get("text", "").strip():
            raise forms.ValidationError("Joignez un fichier ou rédigez une réponse.")
        return data


class GradeForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Grade
        fields = ["value", "feedback", "is_published"]
        widgets = {"feedback": forms.Textarea(attrs={"rows": 4})}

    def __init__(self, *args, assignment=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.assignment = assignment
        self.fields["value"].label = f"Note (sur {assignment.max_grade})"
        self.fields["value"].widget.attrs.update({"step": "0.25", "min": "0", "max": str(assignment.max_grade)})

    def clean_value(self):
        value = self.cleaned_data["value"]
        if value < 0 or value > self.assignment.max_grade:
            raise forms.ValidationError(f"La note doit être comprise entre 0 et {self.assignment.max_grade}.")
        return value

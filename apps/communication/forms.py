from django import forms

from apps.core.forms import BootstrapFormMixin

from .models import Message
from .services import allowed_recipients


class ThreadForm(BootstrapFormMixin, forms.Form):
    title = forms.CharField(label="Sujet", max_length=160)
    content = forms.CharField(label="Message", widget=forms.Textarea(attrs={"rows": 5}))


class ReplyForm(BootstrapFormMixin, forms.Form):
    content = forms.CharField(label="Votre réponse", widget=forms.Textarea(attrs={"rows": 3}))


class MessageForm(BootstrapFormMixin, forms.ModelForm):
    recipient = forms.ModelChoiceField(queryset=None, label="Destinataire")

    class Meta:
        model = Message
        fields = ["recipient", "subject", "body"]
        widgets = {"body": forms.Textarea(attrs={"rows": 7})}

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["recipient"].queryset = allowed_recipients(user)
        self.fields["recipient"].label_from_instance = lambda u: f"{u.display_name} · {u.get_role_display()}"

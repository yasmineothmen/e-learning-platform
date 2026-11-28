from django import forms

LOCAL_DT_FORMAT = "%Y-%m-%dT%H:%M"


class BootstrapFormMixin:
    """Ajoute automatiquement les classes Bootstrap aux widgets."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            widget = field.widget
            if isinstance(widget, forms.CheckboxInput):
                css = "form-check-input"
            elif isinstance(widget, (forms.RadioSelect, forms.CheckboxSelectMultiple)):
                continue
            elif isinstance(widget, forms.Select):
                css = "form-select"
            else:
                css = "form-control"
            widget.attrs["class"] = f"{widget.attrs.get('class', '')} {css}".strip()


class LocalDateTimeField(forms.DateTimeField):
    """Champ date/heure compatible avec <input type="datetime-local">."""

    def __init__(self, **kwargs):
        kwargs.setdefault("widget", forms.DateTimeInput(attrs={"type": "datetime-local"}, format=LOCAL_DT_FORMAT))
        kwargs.setdefault("input_formats", [LOCAL_DT_FORMAT, "%Y-%m-%dT%H:%M:%S"])
        super().__init__(**kwargs)

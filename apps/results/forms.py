from django import forms
from .models import DomainAssessment


class DomainAssessmentForm(forms.ModelForm):

    class Meta:
        model = DomainAssessment
        fields = [
            "name",
            "category",
            "order",
            "active",
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        for field in self.fields.values():

            css = "form-control"

            if isinstance(field.widget, forms.Select):
                css = "form-select"

            elif isinstance(field.widget, forms.CheckboxInput):
                css = "form-check-input"

            field.widget.attrs["class"] = css
from django import forms
#from apps.academics.models import ClassSubject

from apps.accounts.models import User
from .models import Staff
from .models import (
    TeacherSubject,
    ClassTeacher,
)

class StaffAdmissionForm(forms.ModelForm):

    first_name = forms.CharField(max_length=150)
    last_name = forms.CharField(max_length=150)
    email = forms.EmailField()

    role = forms.ChoiceField(
        choices=User.Role.choices,
    )

    class Meta:
        model = Staff

        exclude = (
            "user",
            "staff_id",
            "created_at",
            "updated_at",
            "active",
        )

        widgets = {
            "employment_date": forms.DateInput(
                attrs={"type": "date"},
                format="%Y-%m-%d",
            ),
        }

    # <-- NOTICE: This is OUTSIDE Meta
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        for field in self.fields.values():

            if isinstance(field.widget, forms.Select):
                field.widget.attrs["class"] = "form-select"

            elif isinstance(field.widget, forms.CheckboxInput):
                field.widget.attrs["class"] = "form-check-input"

            else:
                field.widget.attrs["class"] = "form-control"



class StaffUpdateForm(forms.ModelForm):
    first_name = forms.CharField(max_length=150)
    last_name = forms.CharField(max_length=150)
    email = forms.EmailField()

    class Meta:
        model = Staff

        exclude = (
            "user",
            "staff_id",
            "created_at",
            "updated_at",
        )

        widgets = {
            "employment_date": forms.DateInput(
                attrs={"type": "date"},
                format="%Y-%m-%d",
            ),

            "active": forms.CheckboxInput(
                attrs={
                    "class": "form-check-input",
                }
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        for field in self.fields.values():
            css = "form-control"

            if isinstance(field.widget, forms.Select):
                css = "form-select"

            elif isinstance(field.widget, forms.CheckboxInput):
                css = "form-check-input"

            field.widget.attrs["class"] = css

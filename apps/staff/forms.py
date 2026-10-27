from django import forms
from apps.accounts.models import User
from .models import Staff
from .models import (
    TeacherSubject,
    ClassTeacher,
)

class StaffAdmissionForm(forms.ModelForm):
    first_name = forms.CharField(max_length=150, widget=forms.TextInput(attrs={"class": "form-control"}))
    last_name = forms.CharField(max_length=150, widget=forms.TextInput(attrs={"class": "form-control"}))
    email = forms.EmailField(widget=forms.EmailInput(attrs={"class": "form-control", "autocomplete": "off"}))

    role = forms.ChoiceField(
        choices=User.Role.choices,
        widget=forms.Select(attrs={"class": "form-select"})
    )

    # NEW: Optional password field for admin entry during staff admission
    password = forms.CharField(
        widget=forms.PasswordInput(attrs={"class": "form-control", "id": "id_password"}),
        required=False,
        help_text="Leave blank to use the default secure password."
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
                attrs={"type": "date", "class": "form-control"},
                format="%Y-%m-%d",
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        for name, field in self.fields.items():
            if name == 'password':
                continue
            
            css = "form-control"
            if isinstance(field.widget, forms.Select):
                css = "form-select"
            elif isinstance(field.widget, forms.CheckboxInput):
                css = "form-check-input"
            
            field.widget.attrs["class"] = css

class StaffUpdateForm(forms.ModelForm):
    first_name = forms.CharField(max_length=150, widget=forms.TextInput(attrs={"class": "form-control"}))
    last_name = forms.CharField(max_length=150, widget=forms.TextInput(attrs={"class": "form-control"}))
    email = forms.EmailField(widget=forms.EmailInput(attrs={"class": "form-control", "autocomplete": "off"}))
    
    # NEW: Optional password field for updating/resetting password
    password = forms.CharField(
        widget=forms.PasswordInput(attrs={"class": "form-control", "id": "id_password"}),
        required=False,
        help_text="Leave blank to keep the current password."
    )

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
                attrs={"type": "date", "class": "form-control"},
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
        for name, field in self.fields.items():
            if name == 'password':
                continue
            css = "form-control"
            if isinstance(field.widget, forms.Select):
                css = "form-select"
            elif isinstance(field.widget, forms.CheckboxInput):
                css = "form-check-input"
            field.widget.attrs["class"] = css
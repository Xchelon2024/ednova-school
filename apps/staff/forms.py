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

    def save(self, commit=True):
        # Save the staff instance first
        staff = super().save(commit=False)
        
        # Update the related User model fields
        user = staff.user
        user.first_name = self.cleaned_data["first_name"]
        user.last_name = self.cleaned_data["last_name"]
        user.email = self.cleaned_data["email"]
        
        password = self.cleaned_data.get("password")
        if password:
            user.set_password(password)
            # A password someone else chose should be replaced by the owner.
            user.must_change_password = True
            
        if commit:
            user.save()
            staff.save()
            self.save_m2m()
            
        return staff
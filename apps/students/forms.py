
from django import forms
from apps.accounts.models import User
from .models import Student
from apps.academics.models import AcademicClass, ClassArm

class StudentAdmissionForm(forms.ModelForm):
    first_name = forms.CharField(max_length=150, widget=forms.TextInput(attrs={"class": "form-control"}))
    last_name = forms.CharField(max_length=150, widget=forms.TextInput(attrs={"class": "form-control"}))
    
      # Ensure no initial="admin" or placeholder="admin" is here
    email = forms.EmailField(
        widget=forms.EmailInput(attrs={"class": "form-control", "autocomplete": "off"})
    )
    
    # NEW: Optional password field for admin entry during admission
    password = forms.CharField(
        widget=forms.PasswordInput(attrs={"class": "form-control"}),
        required=False,
        help_text="Leave blank to use default password (Student@123)."
    )

    class Meta:
        model = Student
        exclude = (
            "user",
            "registration_number",
            "admission_number",
            "active",
            "created_at",
            "updated_at",
        )
        widgets = {
            "admission_date": forms.DateInput(attrs={"type": "date", "class": "form-control"}, format="%Y-%m-%d"),
            "date_of_birth": forms.DateInput(attrs={"type": "date", "class": "form-control"}, format="%Y-%m-%d"),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Ensure guardian_email doesn't inherit accidental values
        if 'guardian_email' in self.fields:
            self.fields['guardian_email'].initial = ''    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name, field in self.fields.items():
            if name not in ['password']:  # widgets already styled
                css = "form-control"
                if isinstance(field.widget, forms.Select):
                    css = "form-select"
                elif isinstance(field.widget, forms.CheckboxInput):
                    css = "form-check-input"
                field.widget.attrs.setdefault("class", css)

class StudentUpdateForm(forms.ModelForm):

    first_name = forms.CharField(max_length=150)
    last_name = forms.CharField(max_length=150)
    email = forms.EmailField()

    class Meta:
        model = Student

        exclude = (
            "user",
            "registration_number",
            "admission_number",
            "created_at",
            "updated_at",
        )

        widgets = {
            "admission_date": forms.DateInput(
                attrs={"type": "date"},
                format="%Y-%m-%d",
            ),
            "date_of_birth": forms.DateInput(
                attrs={"type": "date"},
                format="%Y-%m-%d",
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        for name, field in self.fields.items():

            css = "form-control"

            if isinstance(field.widget, forms.Select):
                css = "form-select"

            elif isinstance(field.widget, forms.CheckboxInput):
                css = "form-check-input"

            elif isinstance(field.widget, forms.ClearableFileInput):
                css = "form-control"

            elif isinstance(field.widget, forms.DateInput):
                css = "form-control"

            elif isinstance(field.widget, forms.Textarea):
                css = "form-control"

            field.widget.attrs.update({
                "class": css,
            })



class StudentBulkUploadForm(forms.Form):
    academic_class = forms.ModelChoiceField(
        queryset=AcademicClass.objects.all(),
        label="Academic Class",
        empty_label="Select Academic Class",
        widget=forms.Select(attrs={"class": "form-select"}),
    )

    class_arm = forms.ModelChoiceField(
        queryset=ClassArm.objects.all(),
        label="Class Arm",
        empty_label="Select Class Arm",
        widget=forms.Select(attrs={"class": "form-select"}),
    )

    file = forms.FileField(
        label="Select Excel or CSV File",
        widget=forms.FileInput(attrs={"class": "form-control", "accept": ".csv, .xlsx, .xls"}),
        help_text=(
            "Required columns: first_name, last_name, email, "
            "date_of_birth, gender, address, guardian_name, "
            "guardian_phone, guardian_relationship. "
            "Other student and guardian details are optional."
        ),
    )


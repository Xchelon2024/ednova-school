from django import forms
from .models import (
    AcademicSession,
    AcademicTerm,
    AcademicClass,
    ClassArm,
    Subject,
    ClassSubject,
)


class AcademicSessionForm(forms.ModelForm):
    class Meta:
        model = AcademicSession
        fields = "__all__"
        widgets = {
            "start_date": forms.TextInput(
                attrs={
                    "class": "form-control datepicker",
                    "placeholder": "Select start date",
                    "autocomplete": "off",
                }
            ),
            "end_date": forms.TextInput(
                attrs={
                    "class": "form-control datepicker",
                    "placeholder": "Select end date",
                    "autocomplete": "off",
                }
            ),
        }


class AcademicTermForm(forms.ModelForm):
    class Meta:
        model = AcademicTerm
        fields = "__all__"
        widgets = {
            "start_date": forms.TextInput(
                attrs={
                    "class": "form-control datepicker",
                    "placeholder": "Select start date",
                    "autocomplete": "off",
                }
            ),
            "end_date": forms.TextInput(
                attrs={
                    "class": "form-control datepicker",
                    "placeholder": "Select end date",
                    "autocomplete": "off",
                }
            ),
        }



class AcademicClassForm(forms.ModelForm):
    class Meta:
        model = AcademicClass
        fields = "__all__"


class ClassArmForm(forms.ModelForm):
    class Meta:
        model = ClassArm
        fields = "__all__"


class SubjectForm(forms.ModelForm):
    class Meta:
        model = Subject
        fields = "__all__"


class ClassSubjectForm(forms.ModelForm):
    class Meta:
        model = ClassSubject
        fields = "__all__"


for form in (
    AcademicSessionForm,
    AcademicTermForm,
    AcademicClassForm,
    ClassArmForm,
    SubjectForm,
    ClassSubjectForm,
):
    for field in form.base_fields.values():

        if isinstance(field.widget, forms.Select):
            field.widget.attrs["class"] = "form-select"

        elif isinstance(field.widget, forms.CheckboxInput):
            field.widget.attrs["class"] = "form-check-input"

        else:
            field.widget.attrs["class"] = "form-control"








class BulkClassSubjectForm(forms.Form):
    academic_class = forms.ModelChoiceField(
        queryset=AcademicClass.objects.all(),
        widget=forms.Select(attrs={'class': 'form-select'}),
        empty_label="-- Select Academic Class --",
        required=True,
    )
    subjects = forms.ModelMultipleChoiceField(
        queryset=Subject.objects.all(),
        widget=forms.CheckboxSelectMultiple(attrs={'class': 'form-check-input'}),
        required=True,
        help_text="Select all subjects you want to assign to this class."
    )
    is_compulsory = forms.BooleanField(
        required=False,
        initial=True,
        widget=forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        help_text="Check if these subjects should be compulsory for all students in this class."
    )
    active = forms.BooleanField(
        required=False,
        initial=True,
        widget=forms.CheckboxInput(attrs={'class': 'form-check-input'}),
    )
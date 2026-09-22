from django import forms
from django.forms import inlineformset_factory
from .models import PromotionCriteria, CoreSubjectCriterion

class PromotionCriteriaForm(forms.ModelForm):
    class Meta:
        model = PromotionCriteria
        fields = [
            'minimum_overall_average',
            'minimum_total_subjects_passed',
            'general_subject_pass_mark',
        ]
        widgets = {
            'minimum_overall_average': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'minimum_total_subjects_passed': forms.NumberInput(attrs={'class': 'form-control'}),
            'general_subject_pass_mark': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
        }

CoreSubjectFormSet = inlineformset_factory(
    PromotionCriteria,
    CoreSubjectCriterion,
    fields=['subject', 'pass_mark'],
    extra=1,
    can_delete=True,
    widgets={
        'subject': forms.Select(attrs={'class': 'form-select'}),
        'pass_mark': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
    }
)






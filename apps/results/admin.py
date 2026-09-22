from django.contrib import admin

from .models import (
    AssessmentType,
    ResultSheet,
    Result,
)




admin.site.register(AssessmentType)
admin.site.register(ResultSheet)
admin.site.register(Result)




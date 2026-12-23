"""
URL configuration for config project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.0/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import include, path
from django.conf import settings
from django.conf.urls.static import static

from django.views.generic import TemplateView
from django.contrib.auth.decorators import login_required

from django.urls import re_path
from django.views.generic import TemplateView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("staff/", include("apps.staff.urls")),
    
    path("students/", include("apps.students.urls")),
    path("results/", include("apps.results.urls")),
    path("academics/", include("apps.academics.urls")),
    path( "accounts/", include("apps.accounts.urls"),),
    path("reports/", include("apps.reports.urls")),
    path( "finance/", include("apps.finance.urls"),),
    path( "attendance/", include("apps.attendance.urls"),),
    path( "promotions/", include("apps.promotions.urls"),),
    path("messages/", include("apps.communications.urls")),
    path("dashboard/", include("apps.dashboard.urls")),

    

    path("core/", include("core.urls")),
    path("react-test/", login_required(TemplateView.as_view(template_name="react_test.html"))),
    re_path(r"^app/", TemplateView.as_view(template_name="app.html"), name="app"),
    path("api/auth/", include("apps.accounts.api_urls")),
    path("api/students/", include("apps.students.api_urls")),
    path("api/attendance/", include("apps.attendance.api_urls")),
    
    path("api/staff/", include("apps.staff.api_urls")),
    path("api/promotions/", include("apps.promotions.api_urls")),
    path("api/communications/", include("apps.communications.api_urls")),
    path("api/results/", include("apps.results.api_urls")),
    path("api/academics/", include("apps.academics.api_urls")),
    path("api/finance/", include("apps.finance.api_urls")),
    path("api/reports/", include("apps.reports.api_urls")),
    path("api/dashboard/", include("apps.dashboard.api_urls")),
    path("api/staff-attendance/", include("apps.staff_attendance.api_urls")),

]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    
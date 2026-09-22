import os
from django.core.wsgi import get_wsgi_application

# Replace 'school_management' with your actual inner config folder name if different
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'school_management.settings')

application = get_wsgi_application()

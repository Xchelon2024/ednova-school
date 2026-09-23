import os
from django.core.wsgi import get_wsgi_application

# Replace 'school_management' with your actual inner config folder name if different
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'school_management.settings')

<<<<<<< HEAD
application = get_wsgi_application()
=======
application = get_wsgi_application()
>>>>>>> 044c991790de5be346da6474c07f1064a6a627be


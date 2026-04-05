"""
ASGI config for edu_tasks project.
"""
import os

from django.core.asgi import get_asgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'edu_tasks.settings')
application = get_asgi_application()

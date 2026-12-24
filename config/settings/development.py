from .base import *

DEBUG = True
# In thư ra log của container, không gửi thật.
EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"

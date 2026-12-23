from .base import *

# Băm nhanh để test không mất thời gian vào PBKDF2.
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]

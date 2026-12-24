from .base import *

# Máy bận vì chạy test song song thì mở kết nối có thể lâu hơn 3 giây.
DATABASES["default"]["OPTIONS"] = {"connect_timeout": 15}

# Băm nhanh để test không mất thời gian vào PBKDF2.
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]

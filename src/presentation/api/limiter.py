"""Limite le nombre d'essais de connexion (protection contre les mots de passe devinés)"""

import os

from slowapi import Limiter
from slowapi.util import get_remote_address

LOGIN_RATE_LIMIT = os.getenv("LOGIN_RATE_LIMIT") or "10/minute"

limiter = Limiter(key_func=get_remote_address)
"""Module-level SlowAPI limiter — import here, not from main.py."""

from slowapi import Limiter
from slowapi.util import get_remote_address

limiter = Limiter(key_func=get_remote_address)

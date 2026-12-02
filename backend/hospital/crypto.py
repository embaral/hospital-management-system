"""Encryption of sensitive columns, so the database only ever stores ciphertext.

Encrypted: who the patient is (national ID, names) and free-text medical data
(diagnosis, visit notes, timeline text). The fields encrypt on save and decrypt on
load, so the rest of the code and the API work with plain values.

Keys come from settings (environment variables):
- FIELD_ENCRYPTION_KEYS: Fernet keys, newest first. Older keys still decrypt, so a key
  can be rotated by adding a new one in front.
- BLIND_INDEX_KEY: secret for national_id_hash. Ciphertext is different every time,
  so lookups and the uniqueness rule use this keyed hash instead.

Never log the keys or decrypted values.
"""

import hashlib
import hmac
import json
from functools import cache

from cryptography.fernet import Fernet, MultiFernet
from django.conf import settings
from django.db import models


@cache
def _fernet() -> MultiFernet:
    return MultiFernet([Fernet(key) for key in settings.FIELD_ENCRYPTION_KEYS])


def encrypt(text: str) -> str:
    return _fernet().encrypt(text.encode()).decode()


def decrypt(token: str) -> str:
    return _fernet().decrypt(token.encode()).decode()


def blind_index(value: str) -> str:
    return hmac.new(settings.BLIND_INDEX_KEY.encode(), value.encode(), hashlib.sha256).hexdigest()


class EncryptedTextField(models.TextField):
    """Text stored encrypted. Can't be searched or sorted in the database."""

    def get_prep_value(self, value):
        value = super().get_prep_value(value)
        return None if value is None else encrypt(value)

    def from_db_value(self, value, expression, connection):
        return None if value is None else decrypt(value)


class EncryptedJSONField(models.TextField):
    """A dict stored as encrypted JSON text."""

    def get_prep_value(self, value):
        return None if value is None else encrypt(json.dumps(value))

    def from_db_value(self, value, expression, connection):
        return None if value is None else json.loads(decrypt(value))

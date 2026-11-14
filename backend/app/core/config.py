import json
import os
from pathlib import Path

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql+psycopg://medguard@localhost/medguard")
UPLOAD_DIR = Path(os.getenv("UPLOAD_DIR", "./private-uploads")).resolve()
MAX_UPLOAD_BYTES = int(os.getenv("MAX_UPLOAD_BYTES", str(25 * 1024 * 1024)))


def operator_keys() -> dict[str, str]:
    keys = json.loads(os.getenv("DEMO_OPERATORS", "{}"))
    if not isinstance(keys, dict) or any(
        not isinstance(key, str)
        or len(key) < 24
        or not isinstance(owner, str)
        or not 1 <= len(owner) <= 80
        for key, owner in keys.items()
    ):
        raise ValueError("DEMO_OPERATORS deve mapear chaves de 24+ caracteres para operadores.")
    return keys

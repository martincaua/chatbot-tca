import os
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt

ALGORITMO = "HS256"
MINUTOS_DE_VALIDADE = 60


# ---------- Senhas ----------

def hash_senha(senha: str) -> str:
    """Transforma a senha em um hash irreversível (com 'sal' aleatório embutido)."""
    return bcrypt.hashpw(senha.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verificar_senha(senha: str, senha_hash: str) -> bool:
    """Confere se a senha digitada corresponde ao hash guardado no banco."""
    try:
        return bcrypt.checkpw(senha.encode("utf-8"), senha_hash.encode("utf-8"))
    except ValueError:  # ex.: senha com mais de 72 bytes
        return False


# ---------- Tokens de login (JWT) ----------

def _chave_secreta() -> str:
    chave = os.getenv("SECRET_KEY")
    if not chave:
        raise RuntimeError(
            "SECRET_KEY não definida. Adicione SECRET_KEY=... ao arquivo .env."
        )
    return chave


def criar_token(user_id: int) -> str:
    """Cria um token assinado que identifica o usuário e expira em 60 minutos."""
    expira = datetime.now(timezone.utc) + timedelta(minutes=MINUTOS_DE_VALIDADE)
    payload = {"sub": str(user_id), "exp": expira}
    return jwt.encode(payload, _chave_secreta(), algorithm=ALGORITMO)


def decodificar_token(token: str) -> int | None:
    """Devolve o id do usuário se o token for válido e não tiver expirado; senão None."""
    try:
        payload = jwt.decode(token, _chave_secreta(), algorithms=[ALGORITMO])
        return int(payload["sub"])
    except (jwt.PyJWTError, KeyError, ValueError):
        return None

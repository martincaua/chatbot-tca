from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from database import get_db
from models import User
from security import decodificar_token

# Diz ao FastAPI onde o token é obtido (aparece como botão "Authorize" no /docs)
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")


def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Devolve o usuário logado a partir do token enviado no cabeçalho Authorization.

    Uso em qualquer rota protegida:
        def minha_rota(usuario: User = Depends(get_current_user)): ...
    """
    erro = HTTPException(
        status.HTTP_401_UNAUTHORIZED,
        "Token inválido ou expirado.",
        headers={"WWW-Authenticate": "Bearer"},
    )
    user_id = decodificar_token(token)
    if user_id is None:
        raise erro

    usuario = db.get(User, user_id)
    if usuario is None:  # token válido, mas o usuário não existe mais
        raise erro
    return usuario

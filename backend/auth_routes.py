from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from database import get_db
from dependencies import get_current_user
from models import User
from schemas import Token, UserCreate, UserOut
from security import criar_token, hash_senha, verificar_senha

router = APIRouter(prefix="/auth", tags=["autenticação"])


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def registrar(dados: UserCreate, db: Session = Depends(get_db)):
    username = dados.username.lower()
    email = dados.email.lower()

    if db.query(User).filter(User.username == username).first():
        raise HTTPException(status.HTTP_409_CONFLICT, "Username já está em uso.")
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status.HTTP_409_CONFLICT, "E-mail já está cadastrado.")

    usuario = User(
        nome_completo=dados.nome_completo.strip(),
        username=username,
        email=email,
        senha_hash=hash_senha(dados.senha),
        descricao=dados.descricao,
    )
    db.add(usuario)
    db.commit()
    db.refresh(usuario)
    return usuario


@router.post("/login", response_model=Token)
def login(form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    # O campo "username" do formulário aceita o username ou o e-mail
    identificador = form.username.strip().lower()
    campo = User.email if "@" in identificador else User.username
    usuario = db.query(User).filter(campo == identificador).first()

    # Mesma mensagem para usuário inexistente e senha errada (não revela qual deles falhou)
    if not usuario or not verificar_senha(form.password, usuario.senha_hash):
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "Username ou senha incorretos.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return Token(access_token=criar_token(usuario.id))


@router.get("/me", response_model=UserOut)
def meus_dados(usuario: User = Depends(get_current_user)):
    """Devolve os dados do usuário logado (serve também para testar o token)."""
    return usuario

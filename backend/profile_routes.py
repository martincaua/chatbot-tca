import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from database import get_db
from dependencies import get_current_user
from models import User
from schemas import UserOut, UserUpdate

router = APIRouter(prefix="/users", tags=["perfil"])

# Pasta só das imagens de perfil. Os PDFs dos usuários NÃO devem ficar aqui,
# porque esta pasta é servida publicamente em /media/perfil.
PASTA_PERFIL = Path(__file__).resolve().parent / "uploads" / "perfil"
PASTA_PERFIL.mkdir(parents=True, exist_ok=True)
URL_BASE = "/media/perfil"

TAMANHO_MAXIMO = 2 * 1024 * 1024  # 2 MB


def _detectar_tipo(conteudo: bytes) -> str | None:
    """Descobre o formato pelos primeiros bytes do arquivo (não confia no nome nem no cabeçalho)."""
    if conteudo.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if conteudo.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if conteudo[:4] == b"RIFF" and conteudo[8:12] == b"WEBP":
        return "webp"
    return None


def _apagar_imagem_antiga(usuario: User) -> None:
    if usuario.imagem_perfil:
        # Path(...).name garante que só mexemos em arquivos dentro de PASTA_PERFIL
        (PASTA_PERFIL / Path(usuario.imagem_perfil).name).unlink(missing_ok=True)


@router.get("/me", response_model=UserOut)
def ver_perfil(usuario: User = Depends(get_current_user)):
    return usuario


@router.patch("/me", response_model=UserOut)
def editar_perfil(
    dados: UserUpdate,
    usuario: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    # exclude_unset: só altera os campos que vieram na requisição
    for campo, valor in dados.model_dump(exclude_unset=True).items():
        setattr(usuario, campo, valor)
    db.commit()
    db.refresh(usuario)
    return usuario


@router.post("/me/imagem", response_model=UserOut)
def enviar_imagem(
    arquivo: UploadFile,
    usuario: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    # Lê no máximo TAMANHO_MAXIMO + 1 bytes: se passar disso, o arquivo é grande demais
    conteudo = arquivo.file.read(TAMANHO_MAXIMO + 1)
    if len(conteudo) > TAMANHO_MAXIMO:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "Imagem maior que 2 MB.")

    tipo = _detectar_tipo(conteudo)
    if tipo is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Formato inválido. Envie PNG, JPG ou WEBP.")

    # Nome gerado por nós (nunca o nome enviado pelo usuário) e difícil de adivinhar
    nome = f"{usuario.id}_{uuid.uuid4().hex}.{tipo}"
    (PASTA_PERFIL / nome).write_bytes(conteudo)

    _apagar_imagem_antiga(usuario)
    usuario.imagem_perfil = f"{URL_BASE}/{nome}"
    db.commit()
    db.refresh(usuario)
    return usuario


@router.delete("/me/imagem", response_model=UserOut)
def remover_imagem(
    usuario: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _apagar_imagem_antiga(usuario)
    usuario.imagem_perfil = None
    db.commit()
    db.refresh(usuario)
    return usuario

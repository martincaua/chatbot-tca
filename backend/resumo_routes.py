from typing import List, Optional
from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session
from database import get_db
from dependencies import get_current_user
from models import User
from arquivo_service import obter_arquivo_do_usuario, obter_arquivos_do_usuario
from resumo_schemas import ResumoIndividualIn, ResumoIntegradoIn, ResumoOut
from resumo_service import (
    gerar_resumo_individual, gerar_resumo_integrado, listar_resumos, obter_resumo_do_usuario,
)

router = APIRouter(prefix="/resumos", tags=["resumos"])


@router.post("/individual", response_model=ResumoOut)
def resumir_individual(
    corpo: ResumoIndividualIn,
    usuario: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """RF-004. Se já existe resumo do arquivo, devolve o salvo (use regenerar=true para refazer)."""
    arquivo = obter_arquivo_do_usuario(db, usuario.id, corpo.arquivo_id)
    return gerar_resumo_individual(db, usuario.id, arquivo, corpo.regenerar)


@router.post("/integrado", response_model=ResumoOut)
def resumir_integrado(
    corpo: ResumoIntegradoIn,
    usuario: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """RF-005. 2 a 10 arquivos do usuário; 404 se algum não for dele."""
    arquivos = obter_arquivos_do_usuario(db, usuario.id, corpo.arquivo_ids)
    return gerar_resumo_integrado(db, usuario.id, arquivos)


@router.get("", response_model=List[ResumoOut])
def listar(
    tipo: Optional[str] = Query(None, pattern="^(individual|integrado)$"),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    usuario: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return listar_resumos(db, usuario.id, tipo, limit, offset)


@router.get("/{resumo_id}", response_model=ResumoOut)
def detalhar(
    resumo_id: int,
    usuario: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return obter_resumo_do_usuario(db, usuario.id, resumo_id)


@router.delete("/{resumo_id}", status_code=status.HTTP_204_NO_CONTENT)
def remover(
    resumo_id: int,
    usuario: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    resumo = obter_resumo_do_usuario(db, usuario.id, resumo_id)
    db.delete(resumo)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)

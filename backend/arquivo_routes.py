import logging
from typing import List
from fastapi import APIRouter, Depends, File, Query, UploadFile, status
from fastapi.responses import FileResponse, Response
from sqlalchemy.orm import Session
from database import get_db
from dependencies import get_current_user
from arquivo_models import Arquivo
from arquivo_schemas import ArquivoOut, SelecaoIn
from arquivo_service import (
    caminho_absoluto, obter_arquivo_do_usuario, obter_arquivos_do_usuario, salvar_pdf,
)
from models import User

log = logging.getLogger(__name__)
router = APIRouter(prefix="/arquivos", tags=["arquivos"])

@router.post("", response_model=ArquivoOut, status_code=status.HTTP_201_CREATED)
def enviar(
    arquivo: UploadFile = File(...),
    usuario: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    nome_armazenado, tamanho, sha = salvar_pdf(arquivo, usuario.id)
    registro = Arquivo(
        user_id=usuario.id,
        nome_original=(arquivo.filename or "documento.pdf").replace("\\", "/").split("/")[-1][:255],
        nome_armazenado=nome_armazenado,
        tamanho_bytes=tamanho,
        sha256=sha,
    )
    try:
        db.add(registro)
        db.commit()
    except Exception:
        db.rollback()
        caminho_absoluto(registro).unlink(missing_ok=True)   # não deixa arquivo órfão
        raise
    db.refresh(registro)
    return registro

@router.get("", response_model=List[ArquivoOut])
def listar(
    busca: str = Query(None, max_length=100, description="Filtra pelo nome do arquivo"),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    usuario: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    consulta = db.query(Arquivo).filter(Arquivo.user_id == usuario.id)
    if busca:
        consulta = consulta.filter(Arquivo.nome_original.ilike(f"%{busca}%"))
    return consulta.order_by(Arquivo.criado_em.desc(), Arquivo.id.desc()).offset(offset).limit(limit).all()

@router.post("/selecao", response_model=List[ArquivoOut])
def validar_selecao(
    corpo: SelecaoIn,
    usuario: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Confirma que todos os ids selecionados (1 ou vários) pertencem ao usuário."""
    return obter_arquivos_do_usuario(db, usuario.id, corpo.ids)

@router.get("/{arquivo_id}", response_model=ArquivoOut)
def detalhar(
    arquivo_id: int,
    usuario: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return obter_arquivo_do_usuario(db, usuario.id, arquivo_id)

@router.get("/{arquivo_id}/download")
def baixar(
    arquivo_id: int,
    usuario: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    #Entrega o PDF (inline, para visualizar no navegador). Só o dono acessa.
    arquivo = obter_arquivo_do_usuario(db, usuario.id, arquivo_id)
    caminho = caminho_absoluto(arquivo)
    if not caminho.is_file():
        return Response(status_code=status.HTTP_404_NOT_FOUND)
    return FileResponse(
        caminho,
        media_type="application/pdf",
        filename=arquivo.nome_original,
        content_disposition_type="inline",
        headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "private, no-store"},
    )

@router.delete("/{arquivo_id}", status_code=status.HTTP_204_NO_CONTENT)
def remover(
    arquivo_id: int,
    usuario: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    arquivo = obter_arquivo_do_usuario(db, usuario.id, arquivo_id)
    caminho = caminho_absoluto(arquivo)
    for resumo in [r for r in arquivo.resumos if r.tipo == "individual"]:
        db.delete(resumo)       # resumos integrados são mantidos
    db.delete(arquivo)
    db.commit()
    try:
        caminho.unlink(missing_ok=True)
    except OSError:
        log.exception("Falha ao apagar %s", caminho)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
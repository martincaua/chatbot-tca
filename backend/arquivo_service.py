import hashlib
import os
import uuid
from pathlib import Path
from typing import List, Optional
from fastapi import HTTPException, UploadFile, status
from sqlalchemy.orm import Session
from arquivo_models import Arquivo, Resumo

MAX_BYTES = 50 * 1024 * 1024        
CHUNK = 1024 * 1024
BASE_DIR = Path(__file__).resolve().parent

def upload_root() -> Path:
    return Path(os.getenv("PDF_STORAGE_DIR", BASE_DIR / "storage" / "pdfs")).resolve()

def caminho_absoluto(arquivo: Arquivo) -> Path:
    raiz = upload_root()
    caminho = (raiz / str(arquivo.user_id) / arquivo.nome_armazenado).resolve()
    if raiz not in caminho.parents:          # defesa extra contra path traversal
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Arquivo não encontrado")
    return caminho

def salvar_pdf(upload: UploadFile, user_id: int):
    nome = os.path.basename(upload.filename or "")
    if not nome.lower().endswith(".pdf"):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Envie um arquivo com extensão .pdf")

    pasta = upload_root() / str(user_id)
    pasta.mkdir(parents=True, exist_ok=True)
    nome_armazenado = f"{uuid.uuid4().hex}.pdf"
    temporario = pasta / f".{nome_armazenado}.tmp"
    destino = pasta / nome_armazenado

    tamanho = 0
    sha = hashlib.sha256()
    try:
        primeiro = upload.file.read(CHUNK)
        if not primeiro.startswith(b"%PDF-"):    # valida pelo conteúdo, não só pelo nome
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "O arquivo não é um PDF válido")
        with open(temporario, "wb") as saida:
            bloco = primeiro
            while bloco:
                tamanho += len(bloco)
                if tamanho > MAX_BYTES:
                    raise HTTPException(
                        413,
                        "O arquivo excede o limite de 50 MB",
                    )
                sha.update(bloco)
                saida.write(bloco)
                bloco = upload.file.read(CHUNK)
        os.replace(temporario, destino)
    except BaseException:
        temporario.unlink(missing_ok=True)
        raise
    return nome_armazenado, tamanho, sha.hexdigest()

def obter_arquivo_do_usuario(db: Session, user_id: int, arquivo_id: int) -> Arquivo:
    #404 tanto se não existe quanto se é de outro usuário (não revela existência)
    arquivo = (
        db.query(Arquivo)
        .filter(Arquivo.id == arquivo_id, Arquivo.user_id == user_id)
        .first()
    )
    if arquivo is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Arquivo não encontrado")
    return arquivo

def obter_arquivos_do_usuario(db: Session, user_id: int, ids: List[int]) -> List[Arquivo]:
    #Seleção múltipla: todos precisam pertencer ao usuário, senão 404. Mantém a ordem pedida.
    ids_unicos = list(dict.fromkeys(ids))
    encontrados = (
        db.query(Arquivo)
        .filter(Arquivo.user_id == user_id, Arquivo.id.in_(ids_unicos))
        .all()
    )
    por_id = {a.id: a for a in encontrados}
    if len(por_id) != len(ids_unicos):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Arquivo(s) não encontrado(s)")
    return [por_id[i] for i in ids_unicos]

def salvar_resumo(
    db: Session,
    user_id: int,
    tipo: str,
    conteudo: str,
    arquivos: List[Arquivo],
    modelo: Optional[str] = None,
    tempo_s: Optional[float] = None,
) -> Resumo:
    resumo = Resumo(
        user_id=user_id, tipo=tipo, conteudo=conteudo,
        modelo=modelo, tempo_geracao_s=tempo_s, arquivos=arquivos,
    )
    db.add(resumo)
    db.commit()
    db.refresh(resumo)
    return resumo
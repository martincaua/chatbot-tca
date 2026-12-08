"""Extração de texto de PDFs e divisão em partes (RF-004/RF-005)."""
import os
import re
from pathlib import Path
from typing import List, Tuple

from fastapi import HTTPException
from pypdf import PdfReader

# Tamanho de cada parte enviada ao LLM (caracteres). Ajustável pelo .env.
CHUNK_CHARS = int(os.getenv("RESUMO_CHUNK_CHARS", "12000"))
# Máximo de páginas lidas por PDF; acima disso lê páginas espaçadas (limita o tempo).
MAX_PAGINAS = int(os.getenv("RESUMO_MAX_PAGINAS", "80"))
# Abaixo disso o PDF é tratado como "sem texto" (ex.: digitalizado).
MIN_CHARS_UTEIS = 50


def _espacados(total: int, k: int) -> List[int]:
    """Até k índices de 0..total-1 espaçados por igual, incluindo o primeiro e o último."""
    if total <= k:
        return list(range(total))
    if k <= 1:
        return [0]
    return sorted({round(i * (total - 1) / (k - 1)) for i in range(k)})


def _limpar(texto: str) -> str:
    texto = texto.replace("\x00", "")
    texto = re.sub(r"[ \t]+\n", "\n", texto)
    return re.sub(r"\n{3,}", "\n\n", texto).strip()


def extrair_texto(caminho: Path) -> Tuple[str, bool]:
    """Devolve (texto, amostrado). amostrado=True se páginas foram puladas."""
    try:
        leitor = PdfReader(str(caminho))
        if leitor.is_encrypted and not leitor.decrypt(""):
            raise HTTPException(
                422, "O PDF é protegido por senha."
            )
        total = len(leitor.pages)
        indices = _espacados(total, MAX_PAGINAS)
        paginas = []
        for i in indices:
            try:
                paginas.append(leitor.pages[i].extract_text() or "")
            except Exception:       # uma página ruim não derruba o documento
                continue
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(
            422, "Não foi possível ler o PDF."
        )

    texto = _limpar("\n\n".join(paginas))
    if len(texto) < MIN_CHARS_UTEIS:
        raise HTTPException(
            422,
            "O PDF não tem texto extraível (provavelmente é digitalizado).",
        )
    return texto, len(indices) < total


def dividir_em_partes(texto: str, tamanho: int | None = None) -> List[str]:
    """Divide em partes de no máximo `tamanho` caracteres, preferindo cortar entre parágrafos."""
    tamanho = tamanho or CHUNK_CHARS
    partes: List[str] = []
    atual = ""
    for par in re.split(r"\n\s*\n", texto):
        par = par.strip()
        while len(par) > tamanho:               # parágrafo maior que a parte: corta
            corte = par.rfind(" ", 0, tamanho)
            if corte < tamanho // 2:
                corte = tamanho
            if atual:
                partes.append(atual)
                atual = ""
            partes.append(par[:corte].strip())
            par = par[corte:].strip()
        if not par:
            continue
        if atual and len(atual) + 2 + len(par) > tamanho:
            partes.append(atual)
            atual = par
        else:
            atual = f"{atual}\n\n{par}" if atual else par
    if atual:
        partes.append(atual)
    return partes


def selecionar_partes(partes: List[str], maximo: int) -> Tuple[List[str], bool]:
    """Se houver partes demais, escolhe `maximo` espaçadas (em ordem). Devolve (partes, cortou)."""
    if len(partes) <= maximo:
        return partes, False
    return [partes[i] for i in _espacados(len(partes), maximo)], True

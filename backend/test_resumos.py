"""Testes de extração de PDF, resumo individual e resumo integrado (Pessoa 3).

Rodar:  cd backend && pytest test_resumos.py -v
O LLM é substituído por um falso; banco e pasta de PDFs são temporários.
Autenticação é substituída por um usuário de teste (já coberta nos testes da Pessoa 1).
"""
import threading
import time
from types import SimpleNamespace

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import arquivo_models  # noqa: F401  (registra as tabelas)
import models  # noqa: F401
import llm_service
import pdf_service
import resumo_service
from arquivo_routes import router as arquivo_router
from database import Base, get_db
from dependencies import get_current_user
from resumo_routes import router as resumo_router


# ---------------------------------------------------------------- utilitários
def pdf_com_texto(paginas):
    """Gera um PDF válido (uma lista de textos = uma página cada), sem bibliotecas extras."""
    objs = [b"<< /Type /Catalog /Pages 2 0 R >>", None,
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    kids = []
    for texto in paginas:
        linhas = [texto[i:i + 90] for i in range(0, len(texto), 90)] or [""]
        cont = "BT /F1 10 Tf 12 TL 40 800 Td " + " ".join(
            "(%s) Tj T*" % l.replace("\\", " ").replace("(", " ").replace(")", " ") for l in linhas
        ) + " ET"
        cont_b = cont.encode("latin-1", "replace")
        pagina_id = len(objs) + 1
        objs.append(
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
            b"/Resources << /Font << /F1 3 0 R >> >> /Contents %d 0 R >>" % (pagina_id + 1)
        )
        objs.append(b"<< /Length %d >>\nstream\n" % len(cont_b) + cont_b + b"\nendstream")
        kids.append(b"%d 0 R" % pagina_id)
    objs[1] = b"<< /Type /Pages /Kids [" + b" ".join(kids) + b"] /Count %d >>" % len(kids)
    saida = bytearray(b"%PDF-1.4\n")
    offsets = []
    for n, o in enumerate(objs, 1):
        offsets.append(len(saida))
        saida += b"%d 0 obj\n" % n + o + b"\nendobj\n"
    xref = len(saida)
    saida += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1)
    for off in offsets:
        saida += b"%010d 00000 n \n" % off
    saida += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objs) + 1, xref)
    return bytes(saida)


def texto_longo(prefixo, paginas=1, linhas=30):
    """Texto com palavras distintas por página para conferir o que foi extraído."""
    return [" ".join(f"{prefixo}pag{p}lin{l}" for l in range(linhas)) for p in range(paginas)]


# ------------------------------------------------------------------ fixtures
@pytest.fixture()
def ambiente(tmp_path, monkeypatch):
    monkeypatch.setenv("PDF_STORAGE_DIR", str(tmp_path / "pdfs"))
    engine = create_engine(
        f"sqlite:///{tmp_path / 'teste.db'}", connect_args={"check_same_thread": False}
    )
    Base.metadata.create_all(bind=engine)
    Sessao = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    def _db():
        db = Sessao()
        try:
            yield db
        finally:
            db.close()

    usuario = {"id": 1}
    app = FastAPI()
    app.include_router(arquivo_router)
    app.include_router(resumo_router)
    app.dependency_overrides[get_db] = _db
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(id=usuario["id"])

    chamadas = []          # prompts recebidos pelo LLM falso
    trava = threading.Lock()

    def llm_falso(historico, system_prompt=None, max_tokens=1500, temperature=0.7,
                  timeout=None, prazo=None):
        with trava:
            chamadas.append(historico[-1]["content"])
            n = len(chamadas)
        time.sleep(llm_falso.atraso)
        return f"RESUMO{n}", "modelo-falso"

    llm_falso.atraso = 0
    monkeypatch.setattr(llm_service, "gerar_completo", llm_falso)

    client = TestClient(app)
    return SimpleNamespace(client=client, usuario=usuario, chamadas=chamadas, llm=llm_falso)


def enviar_pdf(amb, nome, paginas):
    r = amb.client.post(
        "/arquivos", files={"arquivo": (nome, pdf_com_texto(paginas), "application/pdf")}
    )
    assert r.status_code == 201, r.text
    return r.json()["id"]


# ------------------------------------------------------------ extração de PDF
def test_extrai_texto_de_todas_as_paginas(tmp_path):
    caminho = tmp_path / "a.pdf"
    caminho.write_bytes(pdf_com_texto(["Primeira pagina do relatorio sobre redes " * 3,
                                       "Segunda pagina com outras ideias importantes " * 3]))
    texto, amostrado = pdf_service.extrair_texto(caminho)
    assert "Primeira pagina" in texto and "Segunda pagina" in texto
    assert amostrado is False


def test_pdf_sem_texto_gera_422(tmp_path):
    caminho = tmp_path / "vazio.pdf"
    caminho.write_bytes(pdf_com_texto([""]))
    with pytest.raises(HTTPException) as e:
        pdf_service.extrair_texto(caminho)
    assert e.value.status_code == 422


def test_pdf_corrompido_gera_422(tmp_path):
    caminho = tmp_path / "ruim.pdf"
    caminho.write_bytes(b"%PDF-1.4\nisto nao e um pdf de verdade")
    with pytest.raises(HTTPException) as e:
        pdf_service.extrair_texto(caminho)
    assert e.value.status_code == 422


def test_pdf_com_muitas_paginas_e_amostrado(tmp_path, monkeypatch):
    monkeypatch.setattr(pdf_service, "MAX_PAGINAS", 4)
    caminho = tmp_path / "grande.pdf"
    caminho.write_bytes(pdf_com_texto(texto_longo("g", paginas=20, linhas=5)))
    texto, amostrado = pdf_service.extrair_texto(caminho)
    assert amostrado is True
    assert "gpag0lin0" in texto and "gpag19lin0" in texto       # primeira e última páginas
    assert "gpag5lin0" not in texto or "gpag6lin0" not in texto  # nem todas foram lidas


def test_dividir_em_partes_respeita_tamanho_e_conteudo():
    paragrafos = [f"paragrafo{i} " * 20 for i in range(30)]
    texto = "\n\n".join(p.strip() for p in paragrafos)
    partes = pdf_service.dividir_em_partes(texto, tamanho=500)
    assert len(partes) > 1
    assert all(len(p) <= 500 for p in partes)
    assert " ".join(partes).split() == texto.split()          # nada perdido nem repetido


def test_dividir_corta_paragrafo_gigante():
    texto = "palavra " * 1000
    partes = pdf_service.dividir_em_partes(texto, tamanho=300)
    assert all(len(p) <= 300 for p in partes)
    assert " ".join(partes).split() == texto.split()


def test_selecionar_partes_espaca_e_mantem_ordem():
    partes = [f"p{i}" for i in range(20)]
    escolhidas, cortou = pdf_service.selecionar_partes(partes, 4)
    assert cortou is True
    assert escolhidas[0] == "p0" and escolhidas[-1] == "p19" and len(escolhidas) == 4
    assert escolhidas == sorted(escolhidas, key=lambda x: int(x[1:]))
    assert pdf_service.selecionar_partes(partes, 50) == (partes, False)


# ------------------------------------------------------------ resumo individual
def test_resumo_individual_gera_e_salva(ambiente):
    aid = enviar_pdf(ambiente, "relatorio.pdf", texto_longo("a", paginas=2))
    r = ambiente.client.post("/resumos/individual", json={"arquivo_id": aid})
    assert r.status_code == 200, r.text
    dados = r.json()
    assert dados["tipo"] == "individual"
    assert dados["conteudo"] == "RESUMO1"
    assert dados["modelo"] == "modelo-falso"
    assert dados["tempo_geracao_s"] is not None and dados["dentro_da_meta"] is True
    assert [a["id"] for a in dados["arquivos"]] == [aid]
    assert len(ambiente.chamadas) == 1                     # PDF pequeno: uma única chamada
    assert "apag0lin0" in ambiente.chamadas[0]             # o texto do PDF chegou ao LLM
    # fica salvo e acessível
    assert ambiente.client.get(f"/resumos/{dados['id']}").json()["conteudo"] == "RESUMO1"
    assert len(ambiente.client.get("/resumos?tipo=individual").json()) == 1


def test_resumo_individual_reaproveita_o_salvo_e_regenera(ambiente):
    aid = enviar_pdf(ambiente, "a.pdf", texto_longo("a"))
    primeiro = ambiente.client.post("/resumos/individual", json={"arquivo_id": aid}).json()
    segundo = ambiente.client.post("/resumos/individual", json={"arquivo_id": aid}).json()
    assert segundo["id"] == primeiro["id"] and len(ambiente.chamadas) == 1
    novo = ambiente.client.post(
        "/resumos/individual", json={"arquivo_id": aid, "regenerar": True}
    ).json()
    assert len(ambiente.chamadas) == 2 and novo["id"] != primeiro["id"]
    assert len(ambiente.client.get("/resumos").json()) == 1       # o antigo foi substituído


def test_pdf_grande_e_dividido_em_partes(ambiente, monkeypatch):
    monkeypatch.setattr(pdf_service, "CHUNK_CHARS", 800)
    monkeypatch.setattr(resumo_service, "MAX_CHARS_TOTAL", 3200)   # até 4 partes
    aid = enviar_pdf(ambiente, "grande.pdf", texto_longo("g", paginas=6, linhas=40))
    r = ambiente.client.post("/resumos/individual", json={"arquivo_id": aid})
    assert r.status_code == 200, r.text
    # 4 resumos parciais + 1 para unir
    assert len(ambiente.chamadas) == 5
    assert all("Trecho" in c for c in ambiente.chamadas[:4])
    assert "resumos parciais" in ambiente.chamadas[4]
    assert "Observação" in r.json()["conteudo"]                    # avisa que foi amostrado


def test_individual_pdf_sem_texto_nao_chama_llm(ambiente):
    aid = enviar_pdf(ambiente, "scan.pdf", [""])
    r = ambiente.client.post("/resumos/individual", json={"arquivo_id": aid})
    assert r.status_code == 422
    assert ambiente.chamadas == []


def test_individual_de_outro_usuario_404(ambiente):
    aid = enviar_pdf(ambiente, "a.pdf", texto_longo("a"))
    ambiente.usuario["id"] = 2
    r = ambiente.client.post("/resumos/individual", json={"arquivo_id": aid})
    assert r.status_code == 404 and ambiente.chamadas == []


# ------------------------------------------------------------ resumo integrado
def test_resumo_integrado_junta_varios_pdfs(ambiente):
    a = enviar_pdf(ambiente, "alfa.pdf", texto_longo("a"))
    b = enviar_pdf(ambiente, "beta.pdf", texto_longo("b"))
    r = ambiente.client.post("/resumos/integrado", json={"arquivo_ids": [a, b]})
    assert r.status_code == 200, r.text
    dados = r.json()
    assert dados["tipo"] == "integrado"
    assert sorted(x["id"] for x in dados["arquivos"]) == sorted([a, b])
    assert len(ambiente.chamadas) == 3                  # 1 por documento + 1 consolidação
    final = ambiente.chamadas[-1]
    assert "alfa.pdf" in final and "beta.pdf" in final   # a consolidação recebe os dois
    assert dados["conteudo"] == "RESUMO3"
    assert len(ambiente.client.get("/resumos?tipo=integrado").json()) == 1


def test_integrado_com_arquivo_de_outro_usuario_404(ambiente):
    a = enviar_pdf(ambiente, "meu.pdf", texto_longo("a"))
    ambiente.usuario["id"] = 2
    b = enviar_pdf(ambiente, "dele.pdf", texto_longo("b"))
    ambiente.usuario["id"] = 1
    r = ambiente.client.post("/resumos/integrado", json={"arquivo_ids": [a, b]})
    assert r.status_code == 404 and ambiente.chamadas == []


def test_integrado_exige_dois_arquivos(ambiente):
    a = enviar_pdf(ambiente, "a.pdf", texto_longo("a"))
    assert ambiente.client.post("/resumos/integrado", json={"arquivo_ids": [a]}).status_code == 422
    assert ambiente.client.post("/resumos/integrado", json={"arquivo_ids": [a, a]}).status_code == 400
    assert ambiente.chamadas == []


# ------------------------------------------------------------ erros e tempo
def test_falha_do_llm_gera_502_e_nao_salva(ambiente, monkeypatch):
    def quebra(*a, **k):
        raise RuntimeError("todos os modelos falharam")
    monkeypatch.setattr(llm_service, "gerar_completo", quebra)
    aid = enviar_pdf(ambiente, "a.pdf", texto_longo("a"))
    r = ambiente.client.post("/resumos/individual", json={"arquivo_id": aid})
    assert r.status_code == 502
    assert ambiente.client.get("/resumos").json() == []


def test_timeout_do_llm_gera_504(ambiente, monkeypatch):
    def estoura(*a, **k):
        raise TimeoutError("prazo")
    monkeypatch.setattr(llm_service, "gerar_completo", estoura)
    aid = enviar_pdf(ambiente, "a.pdf", texto_longo("a"))
    assert ambiente.client.post("/resumos/individual", json={"arquivo_id": aid}).status_code == 504
    assert ambiente.client.get("/resumos").json() == []


def test_parciais_rodam_em_paralelo_dentro_da_meta(ambiente, monkeypatch):
    monkeypatch.setattr(pdf_service, "CHUNK_CHARS", 800)
    monkeypatch.setattr(resumo_service, "MAX_CHARS_TOTAL", 4000)   # 5 partes
    ambiente.llm.atraso = 0.3
    aid = enviar_pdf(ambiente, "grande.pdf", texto_longo("g", paginas=8, linhas=40))
    r = ambiente.client.post("/resumos/individual", json={"arquivo_id": aid}).json()
    assert len(ambiente.chamadas) == 6
    # em série seriam 6 x 0,3 = 1,8 s; em paralelo (5 + 1) ficam perto de 0,6 s
    assert r["tempo_geracao_s"] < 1.5
    assert r["dentro_da_meta"] is True


def test_mock_do_llm_funciona_para_resumo(monkeypatch):
    monkeypatch.setenv("LLM_MOCK", "1")
    monkeypatch.setattr(llm_service.time, "sleep", lambda s: None)
    texto, modelo = llm_service.gerar_completo([{"role": "user", "content": "x" * 5000}])
    assert modelo == "mock" and len(texto) < 400
    
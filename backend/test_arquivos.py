"""Testes da Pessoa 2. Rodar na pasta backend:  pytest test_arquivos.py -v
Usa banco SQLite e pasta temporários: não mexe em app.db nem em storage/.
"""
import io
import os
import tempfile

# Tudo temporário: nada de app.db nem de backend/storage. Precisa vir ANTES dos imports do projeto.
_tmp = tempfile.mkdtemp()
os.environ["PDF_STORAGE_DIR"] = os.path.join(_tmp, "pdfs")
os.environ["DATABASE_URL"] = f"sqlite:///{os.path.join(_tmp, 'teste.db')}"
os.environ.setdefault("SECRET_KEY", "chave-de-teste")

import pytest
from fastapi.testclient import TestClient
import arquivo_models
import arquivo_service
from database import Base, SessionLocal, engine
from main import app

@pytest.fixture(autouse=True)
def banco():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield

Sessao = SessionLocal
client = TestClient(app)
PDF = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF"

def logar(nome):
    client.post("/auth/register", json={
        "nome_completo": f"Usuario {nome}", "username": nome,
        "email": f"{nome}@teste.com", "senha": "senha12345",
    })
    r = client.post("/auth/login", data={"username": nome, "password": "senha12345"})
    return {"Authorization": f"Bearer {r.json()['access_token']}"}

def enviar(h, conteudo=PDF, nome="a.pdf"):
    return client.post("/arquivos", headers=h, files={"arquivo": (nome, io.BytesIO(conteudo), "application/pdf")})

def test_exige_login():
    assert client.get("/arquivos").status_code == 401
    assert client.post("/arquivos", files={"arquivo": ("a.pdf", PDF)}).status_code == 401

def test_upload_listagem_download():
    h = logar("ana")
    r = enviar(h, nome="relatorio.pdf")
    assert r.status_code == 201 and r.json()["nome_original"] == "relatorio.pdf"
    lista = client.get("/arquivos", headers=h).json()
    assert len(lista) == 1
    d = client.get(f"/arquivos/{lista[0]['id']}/download", headers=h)
    assert d.status_code == 200 and d.content == PDF
    assert "inline" in d.headers["content-disposition"]

def test_rejeita_extensao_e_conteudo_invalidos():
    h = logar("ana")
    assert enviar(h, nome="a.txt").status_code == 400
    assert enviar(h, conteudo=b"nao sou pdf", nome="a.pdf").status_code == 400
    assert client.get("/arquivos", headers=h).json() == []

def test_limite_50mb(monkeypatch):
    monkeypatch.setattr(arquivo_service, "MAX_BYTES", 1024)
    h = logar("ana")
    assert enviar(h, conteudo=PDF + b"0" * 2048).status_code == 413
    assert enviar(h).status_code == 201
    pasta = arquivo_service.upload_root()
    assert not [p for p in pasta.rglob(".*.tmp")]   # sem temporários sobrando

def test_usuario_nao_acessa_arquivo_de_outro():
    ana, beto = logar("ana"), logar("beto")
    fid = enviar(ana).json()["id"]
    assert client.get("/arquivos", headers=beto).json() == []
    assert client.get(f"/arquivos/{fid}", headers=beto).status_code == 404
    assert client.get(f"/arquivos/{fid}/download", headers=beto).status_code == 404
    assert client.delete(f"/arquivos/{fid}", headers=beto).status_code == 404
    assert client.post("/arquivos/selecao", headers=beto, json={"ids": [fid]}).status_code == 404
    assert client.get(f"/arquivos/{fid}", headers=ana).status_code == 200

def test_selecao_multipla():
    h = logar("ana")
    ids = [enviar(h, nome=f"{i}.pdf").json()["id"] for i in range(3)]
    r = client.post("/arquivos/selecao", headers=h, json={"ids": [ids[2], ids[0]]})
    assert [a["id"] for a in r.json()] == [ids[2], ids[0]]
    assert client.post("/arquivos/selecao", headers=h, json={"ids": [ids[0], 9999]}).status_code == 404
    assert client.post("/arquivos/selecao", headers=h, json={"ids": []}).status_code == 422

def test_remover_apaga_do_disco_e_resumo_individual():
    h = logar("ana")
    fid = enviar(h).json()["id"]
    db = Sessao()
    arq = arquivo_service.obter_arquivo_do_usuario(db, 1, fid)
    caminho = arquivo_service.caminho_absoluto(arq)
    assert caminho.is_file()
    arquivo_service.salvar_resumo(db, 1, "individual", "resumo", [arq])
    db.close()
    assert client.delete(f"/arquivos/{fid}", headers=h).status_code == 204
    assert not caminho.exists()
    db = Sessao()
    assert db.query(arquivo_models.Resumo).count() == 0
    db.close()
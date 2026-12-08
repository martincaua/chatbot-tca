from datetime import datetime, timezone
from sqlalchemy import (
    Column, DateTime, Float, ForeignKey, Integer, String, Table, Text, Index,
)
from sqlalchemy.orm import relationship
from database import Base  # mesma Base usada por models.User

def _agora():
    return datetime.now(timezone.utc)
# Liga resumos a arquivos. Um resumo individual tem 1 linha aqui;
# um resumo integrado tem N linhas (um por arquivo selecionado).
resumo_arquivos = Table(
    "resumo_arquivos",
    Base.metadata,
    Column("resumo_id", Integer, ForeignKey("resumos.id", ondelete="CASCADE"), primary_key=True),
    Column("arquivo_id", Integer, ForeignKey("arquivos.id", ondelete="CASCADE"), primary_key=True),
)

class Arquivo(Base):
    __tablename__ = "arquivos"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    nome_original = Column(String(255), nullable=False)      # só para exibição
    nome_armazenado = Column(String(64), nullable=False, unique=True)  # uuid gerado pelo sistema
    tamanho_bytes = Column(Integer, nullable=False)
    sha256 = Column(String(64), nullable=False)
    criado_em = Column(DateTime(timezone=True), default=_agora, nullable=False)

    resumos = relationship("Resumo", secondary=resumo_arquivos, back_populates="arquivos")

    __table_args__ = (Index("ix_arquivos_user_criado", "user_id", "criado_em"),)

class Resumo(Base):
    __tablename__ = "resumos"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    tipo = Column(String(20), nullable=False)                # "individual" | "integrado"
    conteudo = Column(Text, nullable=False)
    modelo = Column(String(100), nullable=True)              # LLM usado (preenchido pela Pessoa 3)
    tempo_geracao_s = Column(Float, nullable=True)           # para a meta < 30 s
    criado_em = Column(DateTime(timezone=True), default=_agora, nullable=False)
    arquivos = relationship("Arquivo", secondary=resumo_arquivos, back_populates="resumos")
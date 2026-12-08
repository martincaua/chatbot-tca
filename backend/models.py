from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, Integer, String, Text

from database import Base


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)

    # Campos obrigatórios (RF-001)
    nome_completo = Column(String(150), nullable=False)
    username = Column(String(50), unique=True, index=True, nullable=False)
    email = Column(String(255), unique=True, index=True, nullable=False)
    senha_hash = Column(String(255), nullable=False)  # nunca guardar a senha pura

    # Campos opcionais
    imagem_perfil = Column(String(255), nullable=True)  # caminho do arquivo da imagem
    descricao = Column(Text, nullable=True)

    # Data de criação automática
    criado_em = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class UserCreate(BaseModel):
    nome_completo: str = Field(min_length=2, max_length=150)
    username: str = Field(min_length=3, max_length=50, pattern=r"^[A-Za-z0-9_]+$")
    email: EmailStr
    senha: str = Field(min_length=8, max_length=72)
    descricao: str | None = None

    @field_validator("senha")
    @classmethod
    def senha_cabe_no_bcrypt(cls, v: str) -> str:
        # O bcrypt só considera os primeiros 72 BYTES (acentos ocupam mais de 1)
        if len(v.encode("utf-8")) > 72:
            raise ValueError("A senha é longa demais (máximo de 72 bytes).")
        return v


class UserOut(BaseModel):
    """O que a API devolve sobre um usuário. Repare: não existe senha aqui."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    nome_completo: str
    username: str
    email: EmailStr
    imagem_perfil: str | None = None
    descricao: str | None = None
    criado_em: datetime


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserUpdate(BaseModel):
    """Campos que o usuário pode editar no próprio perfil (todos opcionais)."""

    model_config = ConfigDict(extra="forbid")  # rejeita campos como email, username, senha

    nome_completo: str | None = Field(default=None, min_length=2, max_length=150)
    descricao: str | None = Field(default=None, max_length=500)

    @field_validator("nome_completo")
    @classmethod
    def nome_nao_pode_ser_nulo(cls, v):
        if v is None:
            raise ValueError("O nome completo não pode ser removido.")
        v = v.strip()
        if len(v) < 2:
            raise ValueError("O nome completo precisa ter pelo menos 2 caracteres.")
        return v

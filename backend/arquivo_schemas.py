from datetime import datetime
from typing import List
from pydantic import BaseModel, ConfigDict, Field

class ArquivoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    nome_original: str
    tamanho_bytes: int
    criado_em: datetime

class SelecaoIn(BaseModel):
    ids: List[int] = Field(min_length=1, max_length=50)
from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, ConfigDict, Field, computed_field
from arquivo_schemas import ArquivoOut

META_TEMPO_S = 30.0     # meta do enunciado: resumo em menos de 30 s


class ResumoIndividualIn(BaseModel):
    arquivo_id: int
    regenerar: bool = False     # True ignora o resumo já salvo e gera outro


class ResumoIntegradoIn(BaseModel):
    arquivo_ids: List[int] = Field(min_length=2, max_length=10)


class ResumoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    tipo: str
    conteudo: str
    modelo: Optional[str] = None
    tempo_geracao_s: Optional[float] = None
    criado_em: datetime
    arquivos: List[ArquivoOut]

    @computed_field
    @property
    def dentro_da_meta(self) -> Optional[bool]:
        if self.tempo_geracao_s is None:
            return None
        return self.tempo_geracao_s < META_TEMPO_S
    
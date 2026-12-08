
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

load_dotenv()

from routes import router
from auth_routes import router as auth_router
from profile_routes import PASTA_PERFIL, router as profile_router
from database import Base, engine
import models  # noqa: F401  (registra os modelos para o create_all)
import arquivo_models  # noqa: F401  (tabelas arquivos, resumos e resumo_arquivos)
from arquivo_routes import router as arquivo_router
from resumo_routes import router as resumo_router

app = FastAPI(title="Chatbot Multiusuário", version="1.0")

# Cria as tabelas que ainda não existem
Base.metadata.create_all(bind=engine)

# Localiza os arquivos da interface na pasta frontend
FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"
FRONTEND_INDEX = FRONTEND_DIR / "index.html"


# Página inicial
@app.get("/", include_in_schema=False)
def pagina_inicial():
    return FileResponse(FRONTEND_INDEX)


# Configuração de CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Rotas da aplicação
app.include_router(router)
app.include_router(auth_router)
app.include_router(profile_router)
app.include_router(arquivo_router)
app.include_router(resumo_router)

# Disponibiliza páginas HTML, CSS e JavaScript
app.mount("/frontend", StaticFiles(directory=FRONTEND_DIR), name="frontend")

# Disponibiliza imagens de perfil
app.mount("/media/perfil", StaticFiles(directory=PASTA_PERFIL), name="media_perfil")


@app.get("/health")
async def health():
    return {"status": "ok"}

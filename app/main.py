from fastapi import FastAPI, Request, Form, UploadFile, File
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
import sqlite3, os, shutil
from statistics import mean
from datetime import datetime

app = FastAPI()

# Garante que as pastas existam mesmo em deploy limpo (Render)
os.makedirs("app/static/fotos", exist_ok=True)

# Configuração de templates e arquivos estáticos
app.mount("/static", StaticFiles(directory="app/static"), name="static")
templates = Jinja2Templates(directory="app/templates")

# Banco de dados
DB_FILE = "app/umidade.db"
if not os.path.exists(DB_FILE):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute('''CREATE TABLE planos (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    nome TEXT,
                    data TEXT
                )''')
    c.execute('''CREATE TABLE amostras (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    plano_id INTEGER,
                    valor INTEGER,
                    foto TEXT,
                    FOREIGN KEY(plano_id) REFERENCES planos(id)
                )''')
    conn.commit()
    conn.close()

@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT id, nome, data FROM planos ORDER BY id DESC")
    planos = c.fetchall()
    conn.close()
    return templates.TemplateResponse("index.html", {"request": request, "planos": planos})

@app.post("/novo_plano", response_class=HTMLResponse)
async def novo_plano(
    request: Request,
    nome: str = Form(...),
    valores: list[int] = Form(...),
    fotos: list[UploadFile] = File(...)
):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    data = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    c.execute("INSERT INTO planos (nome, data) VALUES (?, ?)", (nome, data))
    plano_id = c.lastrowid

    plano_dir = f"app/static/fotos/plano_{plano_id}"
    os.makedirs(plano_dir, exist_ok=True)

    for i, valor in enumerate(valores):
        caminho_foto = None
        if i < len(fotos):
            file_path = os.path.join(plano_dir, fotos[i].filename)
            with open(file_path, "wb") as f:
                shutil.copyfileobj(fotos[i].file, f)
            caminho_foto = file_path
        c.execute("INSERT INTO amostras (plano_id, valor, foto) VALUES (?, ?, ?)", (plano_id, valor, caminho_foto))

    conn.commit()
    conn.close()

    return templates.TemplateResponse("relatorio.html", {
        "request": request,
        "nome": nome,
        "valores": valores,
        "media": mean(valores)
    })

@app.get("/relatorio/{plano_id}", response_class=HTMLResponse)
async def relatorio(request: Request, plano_id: int):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT nome FROM planos WHERE id=?", (plano_id,))
    nome = c.fetchone()[0]
    c.execute("SELECT valor FROM amostras WHERE plano_id=?", (plano_id,))
    valores = [row[0] for row in c.fetchall()]
    conn.close()

    return templates.TemplateResponse("relatorio.html", {
        "request": request,
        "nome": nome,
        "valores": valores,
        "media": mean(valores)
    })

@app.get("/excluir/{plano_id}")
async def excluir(plano_id: int):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("DELETE FROM amostras WHERE plano_id=?", (plano_id,))
    c.execute("DELETE FROM planos WHERE id=?", (plano_id,))
    conn.commit()
    conn.close()

    plano_dir = f"app/static/fotos/plano_{plano_id}"
    if os.path.exists(plano_dir):
        shutil.rmtree(plano_dir)

    return {"status": "plano excluido"}

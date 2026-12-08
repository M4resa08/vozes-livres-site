
from flask import Flask, render_template, session
import uuid
import os

app = Flask(__name__)

# Configuração da sessão
app.secret_key = os.environ.get(
    "SECRET_KEY",
    "chave-temporaria-para-desenvolvimento-do-vozes-livres"
)


# Página inicial
@app.route("/")
def inicio():
    return render_template("index.html")


# Entrada anônima do estudante
@app.route("/acolhido")
def acolhido():
    if "codigo_anonimo" not in session:
        session["codigo_anonimo"] = str(uuid.uuid4())[:8].upper()

    codigo = session["codigo_anonimo"]

    return render_template(
        "acolhido.html",
        codigo=codigo
    )


# Página de cadastro do ouvinte
@app.route("/cadastro-ouvinte")
def cadastro_ouvinte():
    return render_template("cadastro_ouvinte.html")


# Executar o sistema
if __name__ == "__main__":
    app.run(debug=True)

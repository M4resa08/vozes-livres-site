
from flask import (
    Flask,
    render_template,
    request,
    redirect,
    url_for,
    session,
    flash
)

from werkzeug.security import generate_password_hash, check_password_hash
from database import conectar, criar_tabelas

import os
import uuid
import secrets
import re
import random
import sqlite3


app = Flask(__name__)

app.secret_key = os.environ.get(
    "SECRET_KEY",
    "chave-temporaria-apenas-para-desenvolvimento"
)

criar_tabelas()


def obter_token():
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_hex(16)

    return session["csrf_token"]


app.jinja_env.globals["obter_token"] = obter_token


def verificar_token():
    token_enviado = request.form.get("csrf_token")
    token_salvo = session.get("csrf_token")

    return (
        token_enviado is not None
        and token_salvo is not None
        and secrets.compare_digest(token_enviado, token_salvo)
    )


@app.route("/")
def inicio():
    return render_template("index.html")


@app.route("/acolhido")
def acolhido():
    if "codigo_anonimo" not in session:
        session["codigo_anonimo"] = str(uuid.uuid4())[:8].upper()

    return render_template(
        "acolhido.html",
        codigo=session["codigo_anonimo"]
    )


@app.route("/cadastro-ouvinte", methods=["GET", "POST"])
def cadastro_ouvinte():

    if request.method == "POST":

        if not verificar_token():
            flash("Não foi possível validar o formulário. Tente novamente.", "erro")
            return redirect(url_for("cadastro_ouvinte"))

        identificador = request.form.get(
            "identificador", ""
        ).strip().lower()

        senha = request.form.get("senha", "")
        confirmar_senha = request.form.get("confirmar_senha", "")

        if not re.fullmatch(r"[a-z0-9_-]{4,20}", identificador):
            flash(
                "Use de 4 a 20 caracteres no identificador. "
                "São permitidas letras sem acento, números, hífen e underline.",
                "erro"
            )
            return redirect(url_for("cadastro_ouvinte"))

        if len(senha) < 8:
            flash("A senha precisa ter pelo menos 8 caracteres.", "erro")
            return redirect(url_for("cadastro_ouvinte"))

        if senha != confirmar_senha:
            flash("As senhas não são iguais.", "erro")
            return redirect(url_for("cadastro_ouvinte"))

        conexao = conectar()
        cursor = conexao.cursor()

        usuario_existente = cursor.execute(
            "SELECT id FROM usuarios WHERE identificador = ?",
            (identificador,)
        ).fetchone()

        if usuario_existente:
            conexao.close()
            flash("Esse identificador já está sendo utilizado.", "erro")
            return redirect(url_for("cadastro_ouvinte"))

        personagens = cursor.execute("""
            SELECT id
            FROM personagens
            WHERE ativo = 1
        """).fetchall()

        personagem_id = None

        if personagens:
            personagem_id = random.choice(personagens)["id"]

        codigo = str(uuid.uuid4())
        senha_hash = generate_password_hash(senha)

        try:
            cursor.execute("""
                INSERT INTO usuarios (
                    codigo,
                    identificador,
                    senha_hash,
                    papel,
                    personagem_id
                )
                VALUES (?, ?, ?, 'ouvinte', ?)
            """, (
                codigo,
                identificador,
                senha_hash,
                personagem_id
            ))

            usuario_id = cursor.lastrowid

            cursor.execute("""
                INSERT INTO perfis_ouvintes (usuario_id)
                VALUES (?)
            """, (usuario_id,))

            conexao.commit()

        except sqlite3.IntegrityError:
            conexao.rollback()
            conexao.close()

            flash("Não foi possível criar a conta. Tente outro identificador.", "erro")
            return redirect(url_for("cadastro_ouvinte"))

        conexao.close()

        session.clear()
        session["usuario_id"] = usuario_id
        session["papel"] = "ouvinte"
        session["codigo_usuario"] = codigo

        return redirect(url_for("ouvinte"))

    return render_template("cadastro_ouvinte.html")


@app.route("/login-ouvinte", methods=["GET", "POST"])
def login_ouvinte():

    if request.method == "POST":

        if not verificar_token():
            flash("Não foi possível validar o formulário. Tente novamente.", "erro")
            return redirect(url_for("login_ouvinte"))

        identificador = request.form.get(
            "identificador", ""
        ).strip().lower()

        senha = request.form.get("senha", "")

        conexao = conectar()

        usuario = conexao.execute("""
            SELECT *
            FROM usuarios
            WHERE identificador = ?
            AND papel = 'ouvinte'
        """, (identificador,)).fetchone()

        conexao.close()

        if usuario and check_password_hash(usuario["senha_hash"], senha):

            session.clear()
            session["usuario_id"] = usuario["id"]
            session["papel"] = "ouvinte"
            session["codigo_usuario"] = usuario["codigo"]

            return redirect(url_for("ouvinte"))

        flash("Identificador ou senha incorretos.", "erro")

    return render_template("login_ouvinte.html")


@app.route("/ouvinte")
def ouvinte():

    if session.get("papel") != "ouvinte":
        return redirect(url_for("login_ouvinte"))

    conexao = conectar()

    usuario = conexao.execute("""
        SELECT
            usuarios.identificador,
            usuarios.codigo,
            personagens.nome AS personagem_nome,
            personagens.imagem AS personagem_imagem,
            perfis_ouvintes.pontos,
            perfis_ouvintes.media,
            perfis_ouvintes.status
        FROM usuarios
        LEFT JOIN personagens
            ON usuarios.personagem_id = personagens.id
        LEFT JOIN perfis_ouvintes
            ON usuarios.id = perfis_ouvintes.usuario_id
        WHERE usuarios.id = ?
    """, (session["usuario_id"],)).fetchone()

    conexao.close()

    if usuario is None:
        session.clear()
        return redirect(url_for("login_ouvinte"))

    return render_template("ouvinte.html", usuario=usuario)


@app.route("/sair", methods=["POST"])
def sair():

    if not verificar_token():
        flash("Não foi possível validar a saída.", "erro")
        return redirect(url_for("ouvinte"))

    session.clear()

    return redirect(url_for("inicio"))


if __name__ == "__main__":
    app.run(debug=True)

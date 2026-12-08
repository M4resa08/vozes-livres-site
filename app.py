
from flask import (
    Flask,
    render_template,
    request,
    redirect,
    url_for,
    session,
    flash
)

from werkzeug.security import (
    generate_password_hash,
    check_password_hash
)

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


# TOKEN DE SEGURANÇA DOS FORMULÁRIOS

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


# PÁGINA INICIAL

@app.route("/")
def inicio():
    return render_template("index.html")


# ENTRADA ANÔNIMA DO ESTUDANTE

@app.route("/acolhido", methods=["GET", "POST"])
def acolhido():

    # Se houver uma sessão de ouvinte neste navegador,
    # ela será encerrada antes da entrada como estudante.
    if session.get("papel") == "ouvinte":
        session.clear()

    if "codigo_anonimo" not in session:
        session["codigo_anonimo"] = str(uuid.uuid4())[:8].upper()

    codigo = session["codigo_anonimo"]

    if request.method == "POST":

        if not verificar_token():
            flash("Não foi possível validar o formulário.", "erro")
            return redirect(url_for("acolhido"))

        sentimento = request.form.get("sentimento", "")

        sentimentos_permitidos = [
            "Tristeza",
            "Ansiedade",
            "Preocupação",
            "Solidão",
            "Cansaço",
            "Confusão",
            "Alegria",
            "Outro"
        ]

        if sentimento not in sentimentos_permitidos:
            flash("Escolha uma opção válida.", "erro")
            return redirect(url_for("acolhido"))

        conexao = conectar()

        # Impede que o mesmo código entre várias vezes
        # na fila enquanto já possui uma solicitação pendente.
        solicitacao = conexao.execute("""
            SELECT id
            FROM fila_espera
            WHERE codigo_anonimo = ?
            AND status IN ('aguardando', 'atendido')
            ORDER BY id DESC
            LIMIT 1
        """, (codigo,)).fetchone()

        if solicitacao:
            conexao.close()

            if solicitacao["id"]:
                session["fila_id"] = solicitacao["id"]

            return redirect(url_for("fila_espera"))

        cursor = conexao.cursor()

        cursor.execute("""
            INSERT INTO fila_espera (
                codigo_anonimo,
                sentimento
            )
            VALUES (?, ?)
        """, (codigo, sentimento))

        fila_id = cursor.lastrowid

        conexao.commit()
        conexao.close()

        session["fila_id"] = fila_id

        return redirect(url_for("fila_espera"))

    return render_template(
        "acolhido.html",
        codigo=codigo
    )


# FILA DE ESPERA DO ESTUDANTE

@app.route("/fila-espera")
def fila_espera():

    fila_id = session.get("fila_id")

    if not fila_id:
        return redirect(url_for("acolhido"))

    conexao = conectar()

    solicitacao = conexao.execute("""
        SELECT *
        FROM fila_espera
        WHERE id = ?
        AND codigo_anonimo = ?
    """, (
        fila_id,
        session.get("codigo_anonimo")
    )).fetchone()

    if solicitacao is None:
        conexao.close()
        session.pop("fila_id", None)
        return redirect(url_for("acolhido"))

    posicao = None

    if solicitacao["status"] == "aguardando":
        posicao = conexao.execute("""
            SELECT COUNT(*) AS quantidade
            FROM fila_espera
            WHERE status = 'aguardando'
            AND id <= ?
        """, (fila_id,)).fetchone()["quantidade"]

    conexao.close()

    return render_template(
        "fila_espera.html",
        solicitacao=solicitacao,
        posicao=posicao
    )


# CANCELAR A ESPERA

@app.route("/cancelar-fila", methods=["POST"])
def cancelar_fila():

    if not verificar_token():
        flash("Não foi possível validar a solicitação.", "erro")
        return redirect(url_for("fila_espera"))

    fila_id = session.get("fila_id")

    if fila_id:
        conexao = conectar()

        conexao.execute("""
            UPDATE fila_espera
            SET status = 'cancelado'
            WHERE id = ?
            AND codigo_anonimo = ?
            AND status = 'aguardando'
        """, (
            fila_id,
            session.get("codigo_anonimo")
        ))

        conexao.commit()
        conexao.close()

    session.pop("fila_id", None)

    return redirect(url_for("acolhido"))


# CADASTRO DO OUVINTE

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
            flash("Use de 4 a 20 caracteres no identificador.", "erro")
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


# LOGIN DO OUVINTE

@app.route("/login-ouvinte", methods=["GET", "POST"])
def login_ouvinte():

    if request.method == "POST":

        if not verificar_token():
            flash("Não foi possível validar o formulário.", "erro")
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


# PAINEL DO OUVINTE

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
            perfis_ouvintes.status,
            perfis_ouvintes.disponivel
        FROM usuarios
        LEFT JOIN personagens
            ON usuarios.personagem_id = personagens.id
        LEFT JOIN perfis_ouvintes
            ON usuarios.id = perfis_ouvintes.usuario_id
        WHERE usuarios.id = ?
    """, (session["usuario_id"],)).fetchone()

    fila = conexao.execute("""
        SELECT
            id,
            codigo_anonimo,
            sentimento,
            criado_em
        FROM fila_espera
        WHERE status = 'aguardando'
        ORDER BY id ASC
    """).fetchall()

    conexao.close()

    if usuario is None:
        session.clear()
        return redirect(url_for("login_ouvinte"))

    return render_template(
        "ouvinte.html",
        usuario=usuario,
        fila=fila
    )


# FICAR DISPONÍVEL OU INDISPONÍVEL

@app.route("/disponibilidade", methods=["POST"])
def disponibilidade():

    if session.get("papel") != "ouvinte":
        return redirect(url_for("login_ouvinte"))

    if not verificar_token():
        flash("Não foi possível validar a solicitação.", "erro")
        return redirect(url_for("ouvinte"))

    conexao = conectar()

    perfil = conexao.execute("""
        SELECT status, disponivel
        FROM perfis_ouvintes
        WHERE usuario_id = ?
    """, (session["usuario_id"],)).fetchone()

    if perfil is None or perfil["status"] != "ativo":
        conexao.close()
        flash("Sua conta não está habilitada para atender.", "erro")
        return redirect(url_for("ouvinte"))

    nova_disponibilidade = 0 if perfil["disponivel"] else 1

    conexao.execute("""
        UPDATE perfis_ouvintes
        SET disponivel = ?
        WHERE usuario_id = ?
    """, (
        nova_disponibilidade,
        session["usuario_id"]
    ))

    conexao.commit()
    conexao.close()

    return redirect(url_for("ouvinte"))


# ACEITAR UM ESTUDANTE DA FILA

@app.route("/atender/<int:fila_id>", methods=["POST"])
def atender(fila_id):

    if session.get("papel") != "ouvinte":
        return redirect(url_for("login_ouvinte"))

    if not verificar_token():
        flash("Não foi possível validar a solicitação.", "erro")
        return redirect(url_for("ouvinte"))

    conexao = conectar()

    try:
        # Evita que dois ouvintes aceitem a mesma solicitação.
        conexao.execute("BEGIN IMMEDIATE")

        perfil = conexao.execute("""
            SELECT status, disponivel
            FROM perfis_ouvintes
            WHERE usuario_id = ?
        """, (session["usuario_id"],)).fetchone()

        if (
            perfil is None
            or perfil["status"] != "ativo"
            or perfil["disponivel"] != 1
        ):
            conexao.rollback()
            flash("Você precisa estar disponível para atender.", "erro")
            return redirect(url_for("ouvinte"))

        solicitacao = conexao.execute("""
            SELECT id
            FROM fila_espera
            WHERE id = ?
            AND status = 'aguardando'
        """, (fila_id,)).fetchone()

        if solicitacao is None:
            conexao.rollback()
            flash("Essa solicitação já foi atendida ou cancelada.", "erro")
            return redirect(url_for("ouvinte"))

        conexao.execute("""
            UPDATE fila_espera
            SET status = 'atendido',
                ouvinte_id = ?
            WHERE id = ?
        """, (
            session["usuario_id"],
            fila_id
        ))

        conexao.execute("""
            UPDATE perfis_ouvintes
            SET disponivel = 0
            WHERE usuario_id = ?
        """, (session["usuario_id"],))

        conexao.commit()

        flash(
            "Estudante encaminhado para seu atendimento. "
            "A próxima etapa será abrir o chat.",
            "sucesso"
        )

    except sqlite3.Error:
        conexao.rollback()
        flash("Ocorreu um erro ao aceitar a solicitação.", "erro")

    finally:
        conexao.close()

    return redirect(url_for("ouvinte"))


# SAIR DA CONTA

@app.route("/sair", methods=["POST"])
def sair():

    if not verificar_token():
        flash("Não foi possível validar a saída.", "erro")
        return redirect(url_for("ouvinte"))

    conexao = conectar()

    if session.get("papel") == "ouvinte":
        conexao.execute("""
            UPDATE perfis_ouvintes
            SET disponivel = 0
            WHERE usuario_id = ?
        """, (session.get("usuario_id"),))

        conexao.commit()

    conexao.close()

    session.clear()

    return redirect(url_for("inicio"))


if __name__ == "__main__":
    app.run(debug=True)

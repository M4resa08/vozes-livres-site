
from flask import (
    Flask,
    render_template,
    request,
    redirect,
    url_for,
    session,
    flash,
    jsonify
)

from werkzeug.security import (
    generate_password_hash,
    check_password_hash
)
from werkzeug.utils import secure_filename

from database import conectar, criar_tabelas
from moderacao import analisar_mensagem

import os
import uuid
import secrets
import re
import random
import sqlite3
from pathlib import Path

# Carregar variáveis do arquivo .env
caminho_env = Path(__file__).resolve().parent / ".env"

if caminho_env.exists():
    for linha in caminho_env.read_text().splitlines():
        linha = linha.strip()

        if linha and not linha.startswith("#") and "=" in linha:
            chave, valor = linha.split("=", 1)
            os.environ.setdefault(chave.strip(), valor.strip().strip('"').strip("'"))

app = Flask(__name__)

app.secret_key = os.environ.get("SECRET_KEY")
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024  # 5 MB por arquivo

PASTA_PERSONAGENS = Path(app.root_path) / "static" / "uploads" / "personagens"
PASTA_PERSONAGENS.mkdir(parents=True, exist_ok=True)
EXTENSOES_IMAGEM = {"png", "jpg", "jpeg", "webp", "gif"}

if not app.secret_key:
    raise RuntimeError(
        "A variável de ambiente SECRET_KEY não foi configurada."
    )

criar_tabelas()


# --------------------------------------------------
# SEGURANÇA DOS FORMULÁRIOS
# --------------------------------------------------

def obter_token():
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_hex(16)

    return session["csrf_token"]


app.jinja_env.globals["obter_token"] = obter_token


def verificar_token():
    token_enviado = (
        request.form.get("csrf_token")
        or request.headers.get("X-CSRF-Token")
    )

    token_salvo = session.get("csrf_token")

    return (
        token_enviado is not None
        and token_salvo is not None
        and secrets.compare_digest(token_enviado, token_salvo)
    )


# --------------------------------------------------
# VERIFICAÇÃO DE ACESSO À CONVERSA
# --------------------------------------------------

def obter_conversa_autorizada(conversa_id):
    conexao = conectar()

    conversa = conexao.execute("""
        SELECT *
        FROM conversas
        WHERE id = ?
    """, (conversa_id,)).fetchone()

    conexao.close()

    if conversa is None:
        return None, None

    if (
        session.get("papel") == "estudante"
        and session.get("codigo_anonimo") == conversa["codigo_anonimo"]
    ):
        return conversa, "estudante"

    if (
        session.get("papel") == "ouvinte"
        and session.get("usuario_id") == conversa["ouvinte_id"]
    ):
        return conversa, "ouvinte"

    return None, None


# --------------------------------------------------
# VERIFICAR SE O OUVINTE ESTÁ ATIVO
# --------------------------------------------------

def ouvinte_esta_ativo(usuario_id):
    conexao = conectar()

    perfil = conexao.execute("""
        SELECT status
        FROM perfis_ouvintes
        WHERE usuario_id = ?
    """, (usuario_id,)).fetchone()

    conexao.close()

    return perfil is not None and perfil["status"] == "ativo"


# --------------------------------------------------
# VERIFICAR ACESSO ADMINISTRATIVO
# --------------------------------------------------

def sortear_personagem(conexao):
    personagens = conexao.execute("""
        SELECT id
        FROM personagens
        WHERE ativo = 1
    """).fetchall()
    return random.choice(personagens)["id"] if personagens else None


def extensao_permitida(nome_arquivo):
    return "." in nome_arquivo and nome_arquivo.rsplit(".", 1)[1].lower() in EXTENSOES_IMAGEM


def administrador_logado():
    return session.get("papel") == "administrador"


# --------------------------------------------------
# PÁGINA INICIAL
# --------------------------------------------------

@app.route("/")
def inicio():
    return render_template("index.html")


# --------------------------------------------------
# ESPAÇO DE CONSCIENTIZAÇÃO
# --------------------------------------------------

@app.route("/conscientizacao")
def conscientizacao():
    return render_template("conscientizacao.html")


# --------------------------------------------------
# FORMAÇÃO DE OUVINTES
# --------------------------------------------------

@app.route("/formacao")
def formacao():

    if session.get("papel") != "ouvinte":
        flash(
            "Entre na sua conta de ouvinte para acessar a formação.",
            "aviso"
        )
        return redirect(url_for("login_ouvinte"))

    usuario_id = session.get("usuario_id")

    if not ouvinte_esta_ativo(usuario_id):
        session.clear()

        flash(
            "Sua conta não está habilitada para acessar a formação.",
            "erro"
        )

        return redirect(url_for("login_ouvinte"))

    return render_template("formacao.html")


# --------------------------------------------------
# ENTRADA ANÔNIMA DO ESTUDANTE
# --------------------------------------------------

@app.route("/acolhido", methods=["GET", "POST"])
def acolhido():

    if session.get("papel") in ["ouvinte", "administrador"]:
        session.clear()

    if "codigo_anonimo" not in session:
        session["codigo_anonimo"] = str(uuid.uuid4())[:8].upper()

    session["papel"] = "estudante"

    codigo = session["codigo_anonimo"]

    conexao_personagem = conectar()
    personagem_sessao = session.get("personagem_id")
    personagem_ativo = None
    if personagem_sessao:
        personagem_ativo = conexao_personagem.execute("""
            SELECT id FROM personagens WHERE id = ? AND ativo = 1
        """, (personagem_sessao,)).fetchone()
    if not personagem_ativo:
        session["personagem_id"] = sortear_personagem(conexao_personagem)
    conexao_personagem.close()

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

        solicitacao = conexao.execute("""
            SELECT id, status, conversa_id, personagem_id
            FROM fila_espera
            WHERE codigo_anonimo = ?
            AND status IN ('aguardando', 'atendido')
            ORDER BY id DESC
            LIMIT 1
        """, (codigo,)).fetchone()

        if solicitacao:
            conexao.close()

            session["fila_id"] = solicitacao["id"]
            if solicitacao["personagem_id"]:
                session["personagem_id"] = solicitacao["personagem_id"]

            if solicitacao["conversa_id"]:
                return redirect(url_for(
                    "chat",
                    conversa_id=solicitacao["conversa_id"]
                ))

            return redirect(url_for("fila_espera"))

        cursor = conexao.cursor()

        cursor.execute("""
            INSERT INTO fila_espera (
                codigo_anonimo,
                sentimento,
                personagem_id
            )
            VALUES (?, ?, ?)
        """, (codigo, sentimento, session.get("personagem_id")))

        fila_id = cursor.lastrowid

        conexao.commit()
        conexao.close()

        session["fila_id"] = fila_id

        return redirect(url_for("fila_espera"))

    return render_template(
        "acolhido.html",
        codigo=codigo,
        token=obter_token()
    )


# --------------------------------------------------
# FILA DE ESPERA DO ESTUDANTE
# --------------------------------------------------

@app.route("/fila-espera")
def fila_espera():

    if session.get("papel") != "estudante":
        return redirect(url_for("acolhido"))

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

    if solicitacao["conversa_id"]:
        conversa_id = solicitacao["conversa_id"]
        conexao.close()

        return redirect(url_for(
            "chat",
            conversa_id=conversa_id
        ))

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
        posicao=posicao,
        token=obter_token()
    )


# --------------------------------------------------
# CANCELAR A ESPERA
# --------------------------------------------------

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


# --------------------------------------------------
# CADASTRO DO OUVINTE
# --------------------------------------------------

@app.route("/cadastro-ouvinte", methods=["GET", "POST"])
def cadastro_ouvinte():

    if request.method == "POST":

        if not verificar_token():
            flash(
                "Não foi possível validar o formulário. Tente novamente.",
                "erro"
            )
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

            flash(
                "Não foi possível criar a conta. Tente outro identificador.",
                "erro"
            )
            return redirect(url_for("cadastro_ouvinte"))

        conexao.close()

        session.clear()
        session["usuario_id"] = usuario_id
        session["papel"] = "ouvinte"
        session["codigo_usuario"] = codigo

        return redirect(url_for("ouvinte"))

    return render_template(
        "cadastro_ouvinte.html",
        token=obter_token()
    )


# --------------------------------------------------
# LOGIN DO OUVINTE
# --------------------------------------------------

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
            SELECT
                usuarios.*,
                perfis_ouvintes.status AS status_ouvinte
            FROM usuarios
            LEFT JOIN perfis_ouvintes
                ON usuarios.id = perfis_ouvintes.usuario_id
            WHERE usuarios.identificador = ?
            AND usuarios.papel = 'ouvinte'
        """, (identificador,)).fetchone()

        conexao.close()

        if usuario and check_password_hash(usuario["senha_hash"], senha):

            if usuario["status_ouvinte"] != "ativo":
                flash(
                    "Sua conta está suspensa ou indisponível. Entre em contato com a equipe.",
                    "erro"
                )
                return redirect(url_for("login_ouvinte"))

            session.clear()
            session["usuario_id"] = usuario["id"]
            session["papel"] = "ouvinte"
            session["codigo_usuario"] = usuario["codigo"]

            return redirect(url_for("ouvinte"))

        flash("Identificador ou senha incorretos.", "erro")

    return render_template(
        "login_ouvinte.html",
        token=obter_token()
    )


# --------------------------------------------------
# PAINEL DO OUVINTE
# --------------------------------------------------

@app.route("/ouvinte")
def ouvinte():

    if session.get("papel") != "ouvinte":
        return redirect(url_for("login_ouvinte"))

    conexao = conectar()

    usuario = conexao.execute("""
        SELECT
            usuarios.identificador,
            usuarios.codigo,
            usuarios.personagem_id,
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

    if usuario is None:
        conexao.close()
        session.clear()
        return redirect(url_for("login_ouvinte"))

    if usuario["status"] != "ativo":
        conexao.close()
        session.clear()
        flash("Sua conta não está habilitada para acessar o painel.", "erro")
        return redirect(url_for("login_ouvinte"))

    # Contas criadas antes do cadastro de personagens podem estar sem imagem.
    # Nesse caso, atribui um personagem ativo e busca seus dados novamente.
    if not usuario["personagem_id"] or not usuario["personagem_imagem"]:
        novo_personagem_id = sortear_personagem(conexao)
        if novo_personagem_id is not None:
            conexao.execute("""
                UPDATE usuarios
                SET personagem_id = ?
                WHERE id = ? AND papel = 'ouvinte'
            """, (novo_personagem_id, session["usuario_id"]))
            usuario = conexao.execute("""
                SELECT
                    usuarios.identificador,
                    usuarios.codigo,
                    usuarios.personagem_id,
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
            conexao.commit()

    fila = conexao.execute("""
        SELECT
            fila_espera.id,
            fila_espera.codigo_anonimo,
            fila_espera.sentimento,
            fila_espera.criado_em,
            personagens.nome AS personagem_nome,
            personagens.imagem AS personagem_imagem
        FROM fila_espera
        LEFT JOIN personagens ON fila_espera.personagem_id = personagens.id
        WHERE fila_espera.status = 'aguardando'
        ORDER BY fila_espera.id ASC
    """).fetchall()

    conversa_ativa = conexao.execute("""
        SELECT id
        FROM conversas
        WHERE ouvinte_id = ?
        AND status = 'ativa'
        ORDER BY id DESC
        LIMIT 1
    """, (session["usuario_id"],)).fetchone()

    conexao.close()

    if conversa_ativa:
        return redirect(url_for(
            "chat",
            conversa_id=conversa_ativa["id"]
        ))

    return render_template(
        "ouvinte.html",
        usuario=usuario,
        fila=fila,
        token=obter_token()
    )

# --------------------------------------------------
# FICAR DISPONÍVEL OU INDISPONÍVEL
# --------------------------------------------------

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

    conversa_ativa = conexao.execute("""
        SELECT id
        FROM conversas
        WHERE ouvinte_id = ?
        AND status = 'ativa'
        LIMIT 1
    """, (session["usuario_id"],)).fetchone()

    if perfil is None or perfil["status"] != "ativo":
        conexao.close()
        flash("Sua conta não está habilitada para atender.", "erro")
        return redirect(url_for("ouvinte"))

    if conversa_ativa:
        conexao.close()
        flash("Encerre o atendimento atual antes de alterar sua disponibilidade.", "erro")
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


# --------------------------------------------------
# ACEITAR ESTUDANTE E CRIAR CONVERSA
# --------------------------------------------------

@app.route("/atender/<int:fila_id>", methods=["POST"])
def atender(fila_id):

    if session.get("papel") != "ouvinte":
        return redirect(url_for("login_ouvinte"))

    if not verificar_token():
        flash("Não foi possível validar a solicitação.", "erro")
        return redirect(url_for("ouvinte"))

    conexao = conectar()

    try:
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

        atendimento_existente = conexao.execute("""
            SELECT id
            FROM conversas
            WHERE ouvinte_id = ?
            AND status = 'ativa'
            LIMIT 1
        """, (session["usuario_id"],)).fetchone()

        if atendimento_existente:
            conexao.rollback()
            return redirect(url_for(
                "chat",
                conversa_id=atendimento_existente["id"]
            ))

        solicitacao = conexao.execute("""
            SELECT id, codigo_anonimo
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

        cursor = conexao.execute("""
            INSERT INTO conversas (
                fila_id,
                codigo_anonimo,
                ouvinte_id,
                status
            )
            VALUES (?, ?, ?, 'ativa')
        """, (
            fila_id,
            solicitacao["codigo_anonimo"],
            session["usuario_id"]
        ))

        conversa_id = cursor.lastrowid

        conexao.execute("""
            UPDATE fila_espera
            SET conversa_id = ?
            WHERE id = ?
        """, (
            conversa_id,
            fila_id
        ))

        conexao.execute("""
            UPDATE perfis_ouvintes
            SET disponivel = 0
            WHERE usuario_id = ?
        """, (session["usuario_id"],))

        conexao.commit()

        return redirect(url_for(
            "chat",
            conversa_id=conversa_id
        ))

    except sqlite3.Error:
        conexao.rollback()
        flash("Ocorreu um erro ao iniciar a conversa.", "erro")
        return redirect(url_for("ouvinte"))

    finally:
        conexao.close()


# --------------------------------------------------
# SALA DE CHAT
# --------------------------------------------------

@app.route("/chat/<int:conversa_id>")
def chat(conversa_id):

    conversa, papel = obter_conversa_autorizada(conversa_id)

    if conversa is None:
        flash("Você não tem acesso a essa conversa.", "erro")

        if session.get("papel") == "ouvinte":
            return redirect(url_for("ouvinte"))

        return redirect(url_for("acolhido"))

    if papel == "ouvinte" and not ouvinte_esta_ativo(conversa["ouvinte_id"]):
        flash("Sua conta não está habilitada para atendimento.", "erro")
        session.clear()
        return redirect(url_for("login_ouvinte"))

    if conversa["status"] != "ativa":

        if papel == "ouvinte":
            return redirect(url_for("ouvinte"))

        return redirect(url_for(
            "avaliar",
            conversa_id=conversa_id
        ))

    conexao = conectar()

    ouvinte = conexao.execute("""
        SELECT personagens.nome, personagens.imagem
        FROM usuarios
        LEFT JOIN personagens ON usuarios.personagem_id = personagens.id
        WHERE usuarios.id = ?
    """, (conversa["ouvinte_id"],)).fetchone()

    estudante = conexao.execute("""
        SELECT personagens.nome, personagens.imagem
        FROM fila_espera
        LEFT JOIN personagens ON fila_espera.personagem_id = personagens.id
        WHERE fila_espera.id = ?
    """, (conversa["fila_id"],)).fetchone()

    conexao.close()

    personagem_proprio = estudante if papel == "estudante" else ouvinte
    personagem_outro = ouvinte if papel == "estudante" else estudante

    return render_template(
        "chat.html",
        conversa=conversa,
        papel=papel,
        personagem_proprio=personagem_proprio,
        personagem_outro=personagem_outro,
        nome_personagem=(personagem_outro["nome"] if personagem_outro else None),
        token=obter_token()
    )


# --------------------------------------------------
# BUSCAR MENSAGENS
# --------------------------------------------------

@app.route("/mensagens/<int:conversa_id>")
def buscar_mensagens(conversa_id):

    conversa, papel = obter_conversa_autorizada(conversa_id)

    if conversa is None:
        return jsonify({
            "erro": "Acesso não autorizado."
        }), 403

    if papel == "ouvinte" and not ouvinte_esta_ativo(conversa["ouvinte_id"]):
        return jsonify({
            "erro": "Sua conta não está habilitada."
        }), 403

    if conversa["status"] != "ativa":
        return jsonify({
            "mensagens": [],
            "status": conversa["status"]
        })

    conexao = conectar()

    mensagens = conexao.execute("""
        SELECT
            id,
            remetente,
            conteudo,
            criada_em
        FROM mensagens
        WHERE conversa_id = ?
        ORDER BY id ASC
    """, (conversa_id,)).fetchall()

    conexao.close()

    return jsonify({
        "mensagens": [
            {
                "id": mensagem["id"],
                "remetente": mensagem["remetente"],
                "conteudo": mensagem["conteudo"],
                "criada_em": mensagem["criada_em"]
            }
            for mensagem in mensagens
        ],
        "status": conversa["status"]
    })


# --------------------------------------------------
# ENVIAR MENSAGEM COM MODERAÇÃO POR IA
# --------------------------------------------------

@app.route("/enviar-mensagem/<int:conversa_id>", methods=["POST"])
def enviar_mensagem(conversa_id):

    if not verificar_token():
        return jsonify({
            "erro": "Não foi possível validar sua solicitação."
        }), 400

    conversa, papel = obter_conversa_autorizada(conversa_id)

    if conversa is None:
        return jsonify({
            "erro": "Acesso não autorizado."
        }), 403

    if papel == "ouvinte" and not ouvinte_esta_ativo(conversa["ouvinte_id"]):
        return jsonify({
            "erro": "Sua conta não está habilitada."
        }), 403

    if conversa["status"] != "ativa":
        return jsonify({
            "erro": "Esta conversa já foi encerrada."
        }), 400

    dados = request.get_json(silent=True) or {}
    conteudo = str(dados.get("conteudo", "")).strip()

    if not conteudo:
        return jsonify({
            "erro": "Digite uma mensagem."
        }), 400

    if len(conteudo) > 2000:
        return jsonify({
            "erro": "A mensagem deve ter no máximo 2.000 caracteres."
        }), 400

    analise = analisar_mensagem(conteudo)

    if not analise["permitida"]:

        if analise["motivo"] == "indisponivel":
            return jsonify({
                "erro": (
                    "Não foi possível verificar sua mensagem neste momento. "
                    "Verifique sua conexão e tente novamente."
                )
            }), 503

        return jsonify({
            "erro": (
                "Sua mensagem contém linguagem ofensiva e não foi enviada. "
                "Mantenha o respeito durante a conversa."
            )
        }), 400

    conexao = conectar()

    status_atual = conexao.execute("""
        SELECT status
        FROM conversas
        WHERE id = ?
    """, (conversa_id,)).fetchone()

    if status_atual is None or status_atual["status"] != "ativa":
        conexao.close()
        return jsonify({
            "erro": "Esta conversa já foi encerrada."
        }), 400

    conexao.execute("""
        INSERT INTO mensagens (
            conversa_id,
            remetente,
            conteudo
        )
        VALUES (?, ?, ?)
    """, (
        conversa_id,
        papel,
        conteudo
    ))

    conexao.commit()
    conexao.close()

    return jsonify({
        "sucesso": True,
        "risco": analise["risco"],
        "aviso_risco": (
            "Percebemos que sua mensagem pode indicar sofrimento intenso. "
            "Você não precisa enfrentar isso sozinho(a). "
            "O CVV oferece apoio emocional gratuito pelo telefone 188, "
            "24 horas por dia. Acesse também https://cvv.org.br. "
            "Se houver perigo imediato, procure um serviço de emergência "
            "ou alguém de confiança que possa estar com você."
        ) if analise["risco"] else None
    })


# --------------------------------------------------
# DENUNCIAR OUVINTE
# --------------------------------------------------

@app.route("/denunciar/<int:conversa_id>", methods=["GET", "POST"])
def denunciar(conversa_id):

    conversa, papel = obter_conversa_autorizada(conversa_id)

    if conversa is None or papel != "estudante":
        flash("Você não tem autorização para denunciar esta conversa.", "erro")
        return redirect(url_for("inicio"))

    motivos_permitidos = [
        "Desrespeito ou ofensas",
        "Comportamento inadequado",
        "Assédio ou constrangimento",
        "Quebra de confidencialidade",
        "Abuso de confiança",
        "Outro motivo"
    ]

    conexao = conectar()

    denuncia_existente = conexao.execute("""
        SELECT id
        FROM denuncias
        WHERE conversa_id = ?
    """, (conversa_id,)).fetchone()

    conexao.close()

    if denuncia_existente:
        return render_template(
            "denuncia_enviada.html",
            mensagem="Esta conversa já possui uma denúncia registrada."
        )

    if request.method == "POST":

        if not verificar_token():
            flash("Não foi possível validar o formulário.", "erro")
            return redirect(url_for(
                "denunciar",
                conversa_id=conversa_id
            ))

        motivo = request.form.get("motivo", "").strip()
        descricao = request.form.get("descricao", "").strip()

        if motivo not in motivos_permitidos:
            flash("Selecione um motivo válido.", "erro")
            return redirect(url_for(
                "denunciar",
                conversa_id=conversa_id
            ))

        if len(descricao) > 1000:
            flash("A explicação deve ter no máximo 1.000 caracteres.", "erro")
            return redirect(url_for(
                "denunciar",
                conversa_id=conversa_id
            ))

        conexao = conectar()

        try:
            conexao.execute("BEGIN IMMEDIATE")

            conversa_atual = conexao.execute("""
                SELECT *
                FROM conversas
                WHERE id = ?
                AND codigo_anonimo = ?
            """, (
                conversa_id,
                session.get("codigo_anonimo")
            )).fetchone()

            if conversa_atual is None:
                conexao.rollback()
                flash("Não foi possível localizar esta conversa.", "erro")
                return redirect(url_for("inicio"))

            existente = conexao.execute("""
                SELECT id
                FROM denuncias
                WHERE conversa_id = ?
            """, (conversa_id,)).fetchone()

            if existente:
                conexao.rollback()
                return render_template(
                    "denuncia_enviada.html",
                    mensagem="Esta conversa já possui uma denúncia registrada."
                )

            conexao.execute("""
                INSERT INTO denuncias (
                    conversa_id,
                    ouvinte_id,
                    motivo,
                    descricao
                )
                VALUES (?, ?, ?, ?)
            """, (
                conversa_id,
                conversa_atual["ouvinte_id"],
                motivo,
                descricao if descricao else None
            ))

            conexao.execute("""
                UPDATE conversas
                SET status = 'encerrada',
                    encerrada_em = CURRENT_TIMESTAMP
                WHERE id = ?
                AND status = 'ativa'
            """, (conversa_id,))

            conexao.execute("""
                DELETE FROM mensagens
                WHERE conversa_id = ?
            """, (conversa_id,))

            conexao.execute("""
                UPDATE fila_espera
                SET status = 'finalizado'
                WHERE id = ?
            """, (conversa_atual["fila_id"],))

            conexao.execute("""
                UPDATE perfis_ouvintes
                SET disponivel = CASE
                    WHEN status = 'ativo' THEN 1
                    ELSE 0
                END
                WHERE usuario_id = ?
            """, (conversa_atual["ouvinte_id"],))

            conexao.commit()

        except sqlite3.IntegrityError:
            conexao.rollback()
            return render_template(
                "denuncia_enviada.html",
                mensagem="Esta conversa já possui uma denúncia registrada."
            )

        except sqlite3.Error:
            conexao.rollback()
            flash("Não foi possível registrar sua denúncia.", "erro")
            return redirect(url_for(
                "denunciar",
                conversa_id=conversa_id
            ))

        finally:
            conexao.close()

        return render_template(
            "denuncia_enviada.html",
            mensagem="Sua denúncia foi registrada e será analisada pela equipe. O atendimento foi encerrado."
        )

    return render_template(
        "denunciar.html",
        conversa_id=conversa_id,
        motivos=motivos_permitidos,
        token=obter_token()
    )


# --------------------------------------------------
# AVALIAÇÃO DO ATENDIMENTO
# --------------------------------------------------

@app.route("/avaliar/<int:conversa_id>", methods=["GET", "POST"])
def avaliar(conversa_id):

    conversa, papel = obter_conversa_autorizada(conversa_id)

    if conversa is None or papel != "estudante":
        flash("Você não tem autorização para avaliar esta conversa.", "erro")
        return redirect(url_for("inicio"))

    if conversa["status"] == "ativa":
        flash("A conversa ainda não foi encerrada.", "aviso")
        return redirect(url_for(
            "chat",
            conversa_id=conversa_id
        ))

    conexao = conectar()

    avaliacao_existente = conexao.execute("""
        SELECT id
        FROM avaliacoes
        WHERE conversa_id = ?
    """, (conversa_id,)).fetchone()

    conexao.close()

    if avaliacao_existente:
        return render_template(
            "avaliacao_enviada.html",
            conversa_id=conversa_id,
            token=obter_token()
        )

    if request.method == "POST":

        if not verificar_token():
            flash("Não foi possível validar o formulário.", "erro")
            return redirect(url_for(
                "avaliar",
                conversa_id=conversa_id
            ))

        try:
            nota = int(request.form.get("nota", ""))
        except (ValueError, TypeError):
            nota = 0

        comentario = request.form.get(
            "comentario", ""
        ).strip()

        if nota not in [1, 2, 3, 4, 5]:
            flash("Escolha uma nota de 1 a 5 estrelas.", "erro")
            return redirect(url_for(
                "avaliar",
                conversa_id=conversa_id
            ))

        if len(comentario) > 500:
            flash("O comentário deve ter no máximo 500 caracteres.", "erro")
            return redirect(url_for(
                "avaliar",
                conversa_id=conversa_id
            ))

        conexao = conectar()

        try:
            conexao.execute("BEGIN IMMEDIATE")

            conversa_atual = conexao.execute("""
                SELECT status, ouvinte_id
                FROM conversas
                WHERE id = ?
            """, (conversa_id,)).fetchone()

            if (
                conversa_atual is None
                or conversa_atual["status"] != "encerrada"
            ):
                conexao.rollback()
                flash("Não foi possível concluir a avaliação.", "erro")
                return redirect(url_for("inicio"))

            existente = conexao.execute("""
                SELECT id
                FROM avaliacoes
                WHERE conversa_id = ?
            """, (conversa_id,)).fetchone()

            if existente:
                conexao.rollback()
                return render_template(
                    "avaliacao_enviada.html",
                    conversa_id=conversa_id,
                    token=obter_token()
                )

            conexao.execute("""
                INSERT INTO avaliacoes (
                    conversa_id,
                    ouvinte_id,
                    nota,
                    comentario
                )
                VALUES (?, ?, ?, ?)
            """, (
                conversa_id,
                conversa_atual["ouvinte_id"],
                nota,
                comentario if comentario else None
            ))

            resultado = conexao.execute("""
                SELECT
                    COALESCE(SUM(nota), 0) AS total_pontos,
                    COALESCE(AVG(nota), 0) AS media
                FROM avaliacoes
                WHERE ouvinte_id = ?
            """, (conversa_atual["ouvinte_id"],)).fetchone()

            conexao.execute("""
                UPDATE perfis_ouvintes
                SET pontos = ?,
                    media = ?
                WHERE usuario_id = ?
            """, (
                resultado["total_pontos"],
                resultado["media"],
                conversa_atual["ouvinte_id"]
            ))

            conexao.commit()

        except sqlite3.IntegrityError:
            conexao.rollback()
            flash("Esta conversa já recebeu uma avaliação.", "aviso")
            return redirect(url_for("inicio"))

        except sqlite3.Error:
            conexao.rollback()
            flash("Ocorreu um erro ao salvar sua avaliação.", "erro")
            return redirect(url_for(
                "avaliar",
                conversa_id=conversa_id
            ))

        finally:
            conexao.close()

        return render_template(
            "avaliacao_enviada.html",
            conversa_id=conversa_id,
            token=obter_token()
        )

    return render_template(
        "avaliar.html",
        conversa_id=conversa_id,
        token=obter_token()
    )


# --------------------------------------------------
# ENCERRAR CONVERSA E APAGAR MENSAGENS
# --------------------------------------------------

@app.route("/encerrar-conversa/<int:conversa_id>", methods=["POST"])
def encerrar_conversa(conversa_id):

    if not verificar_token():
        flash("Não foi possível validar o encerramento.", "erro")
        return redirect(url_for("inicio"))

    conversa, papel = obter_conversa_autorizada(conversa_id)

    if conversa is None:
        flash("Você não tem acesso a essa conversa.", "erro")
        return redirect(url_for("inicio"))

    conexao = conectar()

    try:
        conexao.execute("BEGIN IMMEDIATE")

        resultado = conexao.execute("""
            UPDATE conversas
            SET status = 'encerrada',
                encerrada_em = CURRENT_TIMESTAMP
            WHERE id = ?
            AND status = 'ativa'
        """, (conversa_id,))

        if resultado.rowcount == 0:
            conexao.rollback()

            if papel == "ouvinte":
                return redirect(url_for("ouvinte"))

            return redirect(url_for(
                "avaliar",
                conversa_id=conversa_id
            ))

        conexao.execute("""
            DELETE FROM mensagens
            WHERE conversa_id = ?
        """, (conversa_id,))

        conexao.execute("""
            UPDATE fila_espera
            SET status = 'finalizado'
            WHERE id = ?
        """, (conversa["fila_id"],))

        conexao.execute("""
            UPDATE perfis_ouvintes
            SET disponivel = CASE
                WHEN status = 'ativo' THEN 1
                ELSE 0
            END
            WHERE usuario_id = ?
        """, (conversa["ouvinte_id"],))

        conexao.commit()

    except sqlite3.Error:
        conexao.rollback()
        flash("Não foi possível encerrar a conversa.", "erro")
        return redirect(url_for(
            "chat",
            conversa_id=conversa_id
        ))

    finally:
        conexao.close()

    if papel == "ouvinte":
        flash(
            "Atendimento encerrado! As mensagens foram apagadas e você está disponível novamente.",
            "sucesso"
        )
        return redirect(url_for("ouvinte"))

    return redirect(url_for(
        "avaliar",
        conversa_id=conversa_id
    ))


# --------------------------------------------------
# LOGIN DO ADMINISTRADOR
# --------------------------------------------------

@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():

    if administrador_logado():
        return redirect(url_for("admin_painel"))

    if request.method == "POST":

        if not verificar_token():
            flash("Não foi possível validar o formulário.", "erro")
            return redirect(url_for("admin_login"))

        usuario = request.form.get("usuario", "").strip()
        senha = request.form.get("senha", "")

        conexao = conectar()

        administrador = conexao.execute("""
            SELECT *
            FROM administradores
            WHERE usuario = ?
        """, (usuario,)).fetchone()

        conexao.close()

        if (
            administrador
            and check_password_hash(administrador["senha_hash"], senha)
        ):
            session.clear()
            session["papel"] = "administrador"
            session["administrador_id"] = administrador["id"]

            return redirect(url_for("admin_painel"))

        flash("Usuário ou senha incorretos.", "erro")

    return render_template(
        "admin_login.html",
        token=obter_token()
    )


# --------------------------------------------------
# PAINEL ADMINISTRATIVO
# --------------------------------------------------

@app.route("/admin/painel")
def admin_painel():

    if not administrador_logado():
        return redirect(url_for("admin_login"))

    conexao = conectar()

    denuncias = conexao.execute("""
        SELECT
            denuncias.id,
            denuncias.motivo,
            denuncias.status,
            denuncias.criada_em,
            usuarios.identificador AS ouvinte
        FROM denuncias
        INNER JOIN usuarios
            ON denuncias.ouvinte_id = usuarios.id
        ORDER BY
            CASE
                WHEN denuncias.status = 'pendente' THEN 0
                ELSE 1
            END,
            denuncias.id DESC
    """).fetchall()

    ouvintes = conexao.execute("""
        SELECT
            usuarios.id,
            usuarios.identificador,
            perfis_ouvintes.status,
            perfis_ouvintes.pontos,
            perfis_ouvintes.media
        FROM usuarios
        INNER JOIN perfis_ouvintes
            ON usuarios.id = perfis_ouvintes.usuario_id
        WHERE usuarios.papel = 'ouvinte'
        ORDER BY usuarios.identificador
    """).fetchall()

    conexao.close()

    return render_template(
        "admin_painel.html",
        denuncias=denuncias,
        ouvintes=ouvintes,
        token=obter_token()
    )


# --------------------------------------------------
# VISUALIZAR DENÚNCIA
# --------------------------------------------------

@app.route("/admin/denuncia/<int:denuncia_id>")
def admin_denuncia(denuncia_id):

    if not administrador_logado():
        return redirect(url_for("admin_login"))

    conexao = conectar()

    denuncia = conexao.execute("""
        SELECT
            denuncias.*,
            usuarios.identificador AS ouvinte
        FROM denuncias
        INNER JOIN usuarios
            ON denuncias.ouvinte_id = usuarios.id
        WHERE denuncias.id = ?
    """, (denuncia_id,)).fetchone()

    conexao.close()

    if denuncia is None:
        flash("Denúncia não encontrada.", "erro")
        return redirect(url_for("admin_painel"))

    return render_template(
        "admin_denuncia.html",
        denuncia=denuncia,
        token=obter_token()
    )


# --------------------------------------------------
# ANALISAR DENÚNCIA
# --------------------------------------------------

@app.route(
    "/admin/denuncia/<int:denuncia_id>/decidir",
    methods=["POST"]
)
def admin_decidir_denuncia(denuncia_id):

    if not administrador_logado():
        return redirect(url_for("admin_login"))

    if not verificar_token():
        flash("Não foi possível validar a decisão.", "erro")
        return redirect(url_for("admin_painel"))

    acao = request.form.get("acao", "")
    observacao = request.form.get("observacao", "").strip()

    if acao not in ["suspender", "rejeitar"]:
        flash("Selecione uma decisão válida.", "erro")
        return redirect(url_for(
            "admin_denuncia",
            denuncia_id=denuncia_id
        ))

    if len(observacao) > 1000:
        flash("A observação deve ter no máximo 1.000 caracteres.", "erro")
        return redirect(url_for(
            "admin_denuncia",
            denuncia_id=denuncia_id
        ))

    conexao = conectar()

    try:
        conexao.execute("BEGIN IMMEDIATE")

        denuncia = conexao.execute("""
            SELECT *
            FROM denuncias
            WHERE id = ?
        """, (denuncia_id,)).fetchone()

        if denuncia is None:
            conexao.rollback()
            flash("Denúncia não encontrada.", "erro")
            return redirect(url_for("admin_painel"))

        if denuncia["status"] != "pendente":
            conexao.rollback()
            flash("Esta denúncia já foi analisada.", "aviso")
            return redirect(url_for("admin_painel"))

        if acao == "suspender":

            conexao.execute("""
                UPDATE perfis_ouvintes
                SET status = 'suspenso',
                    disponivel = 0
                WHERE usuario_id = ?
            """, (denuncia["ouvinte_id"],))

            conversas_ativas = conexao.execute("""
                SELECT id, fila_id
                FROM conversas
                WHERE ouvinte_id = ?
                AND status = 'ativa'
            """, (denuncia["ouvinte_id"],)).fetchall()

            for conversa in conversas_ativas:

                conexao.execute("""
                    UPDATE conversas
                    SET status = 'encerrada',
                        encerrada_em = CURRENT_TIMESTAMP
                    WHERE id = ?
                """, (conversa["id"],))

                conexao.execute("""
                    DELETE FROM mensagens
                    WHERE conversa_id = ?
                """, (conversa["id"],))

                conexao.execute("""
                    UPDATE fila_espera
                    SET status = 'finalizado'
                    WHERE id = ?
                """, (conversa["fila_id"],))

            novo_status = "procedente"

        else:
            novo_status = "improcedente"

        conexao.execute("""
            UPDATE denuncias
            SET status = ?,
                observacao_admin = ?,
                administrador_id = ?,
                analisada_em = CURRENT_TIMESTAMP
            WHERE id = ?
        """, (
            novo_status,
            observacao if observacao else None,
            session["administrador_id"],
            denuncia_id
        ))

        conexao.commit()

        if acao == "suspender":
            flash("Denúncia analisada. O ouvinte foi suspenso.", "sucesso")
        else:
            flash("Denúncia analisada e considerada improcedente.", "sucesso")

    except sqlite3.Error:
        conexao.rollback()
        flash("Ocorreu um erro ao analisar a denúncia.", "erro")

    finally:
        conexao.close()

    return redirect(url_for("admin_painel"))


# --------------------------------------------------
# REATIVAR OUVINTE
# --------------------------------------------------

@app.route(
    "/admin/ouvinte/<int:usuario_id>/reativar",
    methods=["POST"]
)
def admin_reativar_ouvinte(usuario_id):

    if not administrador_logado():
        return redirect(url_for("admin_login"))

    if not verificar_token():
        flash("Não foi possível validar a solicitação.", "erro")
        return redirect(url_for("admin_painel"))

    conexao = conectar()

    resultado = conexao.execute("""
        UPDATE perfis_ouvintes
        SET status = 'ativo',
            disponivel = 0
        WHERE usuario_id = ?
    """, (usuario_id,))

    conexao.commit()
    conexao.close()

    if resultado.rowcount:
        flash(
            "O ouvinte foi reativado e está indisponível até escolher ficar disponível.",
            "sucesso"
        )
    else:
        flash("O perfil do ouvinte não foi encontrado.", "erro")

    return redirect(url_for("admin_painel"))


# --------------------------------------------------
# GERENCIAR PERSONAGENS
# --------------------------------------------------

@app.route("/admin/personagens", methods=["GET", "POST"])
def admin_personagens():
    if not administrador_logado():
        return redirect(url_for("admin_login"))

    if request.method == "POST":
        if not verificar_token():
            flash("Não foi possível validar o formulário.", "erro")
            return redirect(url_for("admin_personagens"))

        nome = request.form.get("nome", "").strip()
        arquivo = request.files.get("imagem")
        if not nome or len(nome) > 80:
            flash("Informe um nome de até 80 caracteres.", "erro")
            return redirect(url_for("admin_personagens"))
        if not arquivo or not arquivo.filename:
            flash("Selecione uma imagem para o personagem.", "erro")
            return redirect(url_for("admin_personagens"))
        if not extensao_permitida(arquivo.filename):
            flash("Formato inválido. Use PNG, JPG, JPEG, WEBP ou GIF.", "erro")
            return redirect(url_for("admin_personagens"))

        nome_seguro = secure_filename(arquivo.filename)
        extensao = nome_seguro.rsplit(".", 1)[1].lower()
        nome_arquivo = f"{secrets.token_hex(12)}.{extensao}"
        caminho = PASTA_PERSONAGENS / nome_arquivo
        arquivo.save(caminho)

        conexao = conectar()
        conexao.execute("""
            INSERT INTO personagens (nome, imagem, ativo)
            VALUES (?, ?, 1)
        """, (nome, f"uploads/personagens/{nome_arquivo}"))
        conexao.commit()
        conexao.close()
        flash("Personagem cadastrado com sucesso.", "sucesso")
        return redirect(url_for("admin_personagens"))

    conexao = conectar()
    personagens = conexao.execute("""
        SELECT id, nome, imagem, ativo
        FROM personagens
        ORDER BY nome COLLATE NOCASE
    """).fetchall()
    conexao.close()
    return render_template("admin_personagens.html", personagens=personagens, token=obter_token())


@app.route("/admin/personagem/<int:personagem_id>/alternar", methods=["POST"])
def admin_alternar_personagem(personagem_id):
    if not administrador_logado():
        return redirect(url_for("admin_login"))
    if not verificar_token():
        flash("Não foi possível validar a alteração.", "erro")
        return redirect(url_for("admin_personagens"))

    conexao = conectar()
    personagem = conexao.execute(
        "SELECT ativo FROM personagens WHERE id = ?", (personagem_id,)
    ).fetchone()
    if personagem is None:
        conexao.close()
        flash("Personagem não encontrado.", "erro")
        return redirect(url_for("admin_personagens"))

    novo_status = 0 if personagem["ativo"] else 1
    conexao.execute(
        "UPDATE personagens SET ativo = ? WHERE id = ?",
        (novo_status, personagem_id)
    )
    conexao.commit()
    conexao.close()
    flash("Personagem atualizado. A alteração vale para novos sorteios.", "sucesso")
    return redirect(url_for("admin_personagens"))


# --------------------------------------------------
# TROCAR PERSONAGEM DO USUÁRIO
# --------------------------------------------------

@app.route("/trocar-personagem", methods=["POST"])
def trocar_personagem():
    if not verificar_token():
        flash("Não foi possível validar a solicitação.", "erro")
        return redirect(url_for("inicio"))

    conexao = conectar()
    personagem_id = sortear_personagem(conexao)
    if personagem_id is None:
        conexao.close()
        flash("Ainda não existem personagens ativos cadastrados.", "aviso")
        return redirect(url_for("ouvinte" if session.get("papel") == "ouvinte" else "acolhido"))

    papel = session.get("papel")
    if papel == "ouvinte":
        usuario_id = session.get("usuario_id")
        if not usuario_id:
            conexao.close()
            return redirect(url_for("login_ouvinte"))
        conexao.execute(
            "UPDATE usuarios SET personagem_id = ? WHERE id = ? AND papel = 'ouvinte'",
            (personagem_id, usuario_id)
        )
        destino = "ouvinte"
    elif papel == "estudante":
        codigo = session.get("codigo_anonimo")
        fila_id = session.get("fila_id")
        if fila_id:
            conexao.execute("""
                UPDATE fila_espera
                SET personagem_id = ?
                WHERE id = ? AND codigo_anonimo = ?
                AND status IN ('aguardando', 'atendido')
            """, (personagem_id, fila_id, codigo))
        session["personagem_id"] = personagem_id
        destino = "chat" if fila_id and conexao.execute(
            "SELECT conversa_id FROM fila_espera WHERE id = ? AND codigo_anonimo = ?",
            (fila_id, codigo)
        ).fetchone() and conexao.execute(
            "SELECT conversa_id FROM fila_espera WHERE id = ? AND codigo_anonimo = ?",
            (fila_id, codigo)
        ).fetchone()["conversa_id"] else "fila_espera"
    else:
        conexao.close()
        return redirect(url_for("acolhido"))

    conexao.commit()
    conexao.close()
    flash("Seu personagem foi trocado. Sua conversa e seu acesso continuam iguais.", "sucesso")
    if destino == "chat":
        conexao2 = conectar()
        fila = conexao2.execute(
            "SELECT conversa_id FROM fila_espera WHERE id = ?", (session.get("fila_id"),)
        ).fetchone()
        conexao2.close()
        if fila and fila["conversa_id"]:
            return redirect(url_for("chat", conversa_id=fila["conversa_id"]))
    return redirect(url_for(destino))


# --------------------------------------------------
# SAIR DO ADMINISTRADOR
# --------------------------------------------------

@app.route("/admin/sair", methods=["POST"])
def admin_sair():

    if not administrador_logado():
        return redirect(url_for("admin_login"))

    if not verificar_token():
        flash("Não foi possível validar a saída.", "erro")
        return redirect(url_for("admin_painel"))

    session.clear()

    return redirect(url_for("inicio"))


# --------------------------------------------------
# SAIR DA CONTA
# --------------------------------------------------

@app.route("/sair", methods=["POST"])
def sair():

    if not verificar_token():
        flash("Não foi possível validar a saída.", "erro")
        return redirect(url_for("ouvinte"))

    if session.get("papel") == "ouvinte":
        conexao = conectar()

        conversa_ativa = conexao.execute("""
            SELECT id
            FROM conversas
            WHERE ouvinte_id = ?
            AND status = 'ativa'
            LIMIT 1
        """, (session.get("usuario_id"),)).fetchone()

        if conversa_ativa:
            conexao.close()
            flash("Encerre o atendimento antes de sair da conta.", "erro")
            return redirect(url_for(
                "chat",
                conversa_id=conversa_ativa["id"]
            ))

        conexao.execute("""
            UPDATE perfis_ouvintes
            SET disponivel = 0
            WHERE usuario_id = ?
        """, (session.get("usuario_id"),))

        conexao.commit()
        conexao.close()

    session.clear()

    return redirect(url_for("inicio"))


@app.errorhandler(413)
def arquivo_muito_grande(_erro):
    flash("A imagem deve ter no máximo 5 MB.", "erro")
    return redirect(url_for("admin_personagens"))


if __name__ == "__main__":
    app.run(debug=False)



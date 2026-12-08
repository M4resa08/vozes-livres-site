
import sqlite3
import os

CAMINHO_BANCO = os.path.join(
    os.path.dirname(__file__),
    "instance",
    "vozes_livres.db"
)


def conectar():
    os.makedirs(os.path.dirname(CAMINHO_BANCO), exist_ok=True)

    conexao = sqlite3.connect(
        CAMINHO_BANCO,
        timeout=10
    )

    conexao.row_factory = sqlite3.Row
    conexao.execute("PRAGMA foreign_keys = ON")

    return conexao


def criar_tabelas():
    conexao = conectar()
    cursor = conexao.cursor()

    # --------------------------------------------------
    # PERSONAGENS
    # --------------------------------------------------

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS personagens (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome TEXT NOT NULL,
            imagem TEXT,
            ativo INTEGER NOT NULL DEFAULT 1
        )
    """)

    # --------------------------------------------------
    # USUÁRIOS
    # --------------------------------------------------

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS usuarios (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            codigo TEXT NOT NULL UNIQUE,
            identificador TEXT NOT NULL UNIQUE,
            senha_hash TEXT NOT NULL,
            papel TEXT NOT NULL,
            personagem_id INTEGER,
            criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (personagem_id)
                REFERENCES personagens(id)
        )
    """)

    # --------------------------------------------------
    # PERFIS DOS OUVINTES
    # --------------------------------------------------

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS perfis_ouvintes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            usuario_id INTEGER NOT NULL UNIQUE,
            pontos INTEGER NOT NULL DEFAULT 0,
            media REAL NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'ativo',
            disponivel INTEGER NOT NULL DEFAULT 0,
            FOREIGN KEY (usuario_id)
                REFERENCES usuarios(id) ON DELETE CASCADE
        )
    """)

    colunas_perfil = cursor.execute(
        "PRAGMA table_info(perfis_ouvintes)"
    ).fetchall()

    nomes_perfil = [
        coluna["name"] for coluna in colunas_perfil
    ]

    if "disponivel" not in nomes_perfil:
        cursor.execute("""
            ALTER TABLE perfis_ouvintes
            ADD COLUMN disponivel INTEGER NOT NULL DEFAULT 0
        """)

    # --------------------------------------------------
    # FILA DE ESPERA
    # --------------------------------------------------

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS fila_espera (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            codigo_anonimo TEXT NOT NULL,
            sentimento TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'aguardando',
            ouvinte_id INTEGER,
            criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (ouvinte_id)
                REFERENCES usuarios(id)
        )
    """)

    colunas_fila = cursor.execute(
        "PRAGMA table_info(fila_espera)"
    ).fetchall()

    nomes_fila = [
        coluna["name"] for coluna in colunas_fila
    ]

    if "conversa_id" not in nomes_fila:
        cursor.execute("""
            ALTER TABLE fila_espera
            ADD COLUMN conversa_id INTEGER
        """)

    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_fila_status
        ON fila_espera(status, id)
    """)

    # --------------------------------------------------
    # CONVERSAS
    # --------------------------------------------------

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS conversas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            fila_id INTEGER NOT NULL UNIQUE,
            codigo_anonimo TEXT NOT NULL,
            ouvinte_id INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'ativa',
            criada_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            encerrada_em TIMESTAMP,
            FOREIGN KEY (fila_id)
                REFERENCES fila_espera(id),
            FOREIGN KEY (ouvinte_id)
                REFERENCES usuarios(id)
        )
    """)

    # --------------------------------------------------
    # MENSAGENS
    # --------------------------------------------------

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS mensagens (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            conversa_id INTEGER NOT NULL,
            remetente TEXT NOT NULL,
            conteudo TEXT NOT NULL,
            criada_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (conversa_id)
                REFERENCES conversas(id) ON DELETE CASCADE
        )
    """)

    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_mensagens_conversa
        ON mensagens(conversa_id, id)
    """)

    # --------------------------------------------------
    # AVALIAÇÕES
    # --------------------------------------------------

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS avaliacoes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            conversa_id INTEGER NOT NULL UNIQUE,
            ouvinte_id INTEGER NOT NULL,
            nota INTEGER NOT NULL CHECK (nota BETWEEN 1 AND 5),
            comentario TEXT,
            criada_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (conversa_id)
                REFERENCES conversas(id),
            FOREIGN KEY (ouvinte_id)
                REFERENCES usuarios(id)
        )
    """)

    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_avaliacoes_ouvinte
        ON avaliacoes(ouvinte_id)
    """)

    # --------------------------------------------------
    # ADMINISTRADORES
    # --------------------------------------------------

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS administradores (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            usuario TEXT NOT NULL UNIQUE,
            senha_hash TEXT NOT NULL,
            criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # --------------------------------------------------
    # DENÚNCIAS
    # --------------------------------------------------

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS denuncias (
            id INTEGER PRIMARY KEY AUTOINCREMENT,

            conversa_id INTEGER NOT NULL UNIQUE,

            ouvinte_id INTEGER NOT NULL,

            motivo TEXT NOT NULL,

            descricao TEXT,

            status TEXT NOT NULL DEFAULT 'pendente',

            observacao_admin TEXT,

            administrador_id INTEGER,

            criada_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

            analisada_em TIMESTAMP,

            FOREIGN KEY (conversa_id)
                REFERENCES conversas(id),

            FOREIGN KEY (ouvinte_id)
                REFERENCES usuarios(id),

            FOREIGN KEY (administrador_id)
                REFERENCES administradores(id)
        )
    """)

    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_denuncias_status
        ON denuncias(status, id)
    """)

    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_denuncias_ouvinte
        ON denuncias(ouvinte_id)
    """)

    conexao.commit()
    conexao.close()


if __name__ == "__main__":
    criar_tabelas()
    print("Banco de dados atualizado com sucesso!")

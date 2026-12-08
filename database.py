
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

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS personagens (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome TEXT NOT NULL,
            imagem TEXT,
            ativo INTEGER NOT NULL DEFAULT 1
        )
    """)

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

    # Atualiza bancos que já foram criados anteriormente
    colunas = cursor.execute(
        "PRAGMA table_info(perfis_ouvintes)"
    ).fetchall()

    nomes_colunas = [coluna["name"] for coluna in colunas]

    if "disponivel" not in nomes_colunas:
        cursor.execute("""
            ALTER TABLE perfis_ouvintes
            ADD COLUMN disponivel INTEGER NOT NULL DEFAULT 0
        """)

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

    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_fila_status
        ON fila_espera(status, id)
    """)

    conexao.commit()
    conexao.close()


if __name__ == "__main__":
    criar_tabelas()
    print("Banco de dados atualizado com sucesso!")

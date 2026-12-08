
import sqlite3
import os

CAMINHO_BANCO = os.path.join(
    os.path.dirname(__file__),
    "instance",
    "vozes_livres.db"
)


def conectar():
    os.makedirs(os.path.dirname(CAMINHO_BANCO), exist_ok=True)

    conexao = sqlite3.connect(CAMINHO_BANCO)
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
            FOREIGN KEY (usuario_id)
                REFERENCES usuarios(id) ON DELETE CASCADE
        )
    """)

    conexao.commit()
    conexao.close()


if __name__ == "__main__":
    criar_tabelas()
    print("Banco de dados do Vozes Livres criado com sucesso!")

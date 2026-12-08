
from getpass import getpass
from werkzeug.security import generate_password_hash
from database import conectar


def criar_admin():
    print("\n===== CADASTRO DE ADMINISTRADOR =====\n")

    usuario = input("Digite o nome de usuário: ").strip()

    if not usuario:
        print("O nome de usuário não pode ficar vazio.")
        return

    senha = getpass("Digite a senha: ")
    confirmar_senha = getpass("Confirme a senha: ")

    if not senha:
        print("A senha não pode ficar vazia.")
        return

    if senha != confirmar_senha:
        print("As senhas não correspondem.")
        return

    conexao = conectar()
    cursor = conexao.cursor()

    try:
        cursor.execute(
            "SELECT id FROM administradores WHERE usuario = ?",
            (usuario,)
        )

        if cursor.fetchone():
            print("Esse administrador já está cadastrado.")
            return

        senha_hash = generate_password_hash(senha)

        cursor.execute("""
            INSERT INTO administradores (usuario, senha_hash)
            VALUES (?, ?)
        """, (usuario, senha_hash))

        conexao.commit()

        print("\nAdministrador cadastrado com sucesso!")

    except Exception as erro:
        print(f"Erro ao cadastrar administrador: {erro}")

    finally:
        conexao.close()


if __name__ == "__main__":
    criar_admin()


import re
import unicodedata


def normalizar_texto(texto):
    texto = texto.lower().strip()

    texto = unicodedata.normalize(
        "NFD",
        texto
    )

    texto = "".join(
        caractere
        for caractere in texto
        if unicodedata.category(caractere) != "Mn"
    )

    return texto


PALAVRAS_OFENSIVAS = [
    "idiota",
    "burro",
    "imbecil",
    "retardado",
    "lixo",
    "vai se ferrar",
    "filho da puta",
    "arrombado",
    "desgracado"
]


SINAIS_DE_RISCO = [
    "suicidio",
    "quero morrer",
    "quero me matar",
    "me matar",
    "tirar minha vida",
    "nao quero viver",
    "me machucar",
    "me cortar",
    "acabar com tudo"
]


def contem_termo(texto, termos):
    for termo in termos:
        padrao = r"\b" + re.escape(termo) + r"\b"

        if re.search(padrao, texto):
            return True

    return False


def analisar_mensagem(mensagem):
    texto = normalizar_texto(mensagem)

    risco = contem_termo(
        texto,
        SINAIS_DE_RISCO
    )

    ofensiva = contem_termo(
        texto,
        PALAVRAS_OFENSIVAS
    )

    if ofensiva:
        return {
            "permitida": False,
            "risco": risco,
            "motivo": "ofensiva"
        }

    return {
        "permitida": True,
        "risco": risco,
        "motivo": None
    }

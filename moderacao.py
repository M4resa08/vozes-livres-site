
import re
import unicodedata


# --------------------------------------------------
# NORMALIZAÇÃO DO TEXTO
# --------------------------------------------------

SUBSTITUICOES = str.maketrans({
    "0": "o",
    "1": "i",
    "3": "e",
    "4": "a",
    "5": "s",
    "7": "t",
    "@": "a",
    "$": "s"
})


def normalizar_texto(texto):
    texto = str(texto).lower().strip()

    # Remove acentos
    texto = unicodedata.normalize("NFKD", texto)

    texto = "".join(
        caractere
        for caractere in texto
        if unicodedata.category(caractere) != "Mn"
    )

    # Substitui números e símbolos usados no lugar de letras
    texto = texto.translate(SUBSTITUICOES)

    # Remove caracteres invisíveis e de formatação
    texto = "".join(
        caractere
        for caractere in texto
        if unicodedata.category(caractere)[0] != "C"
    )

    # Reduz repetições exageradas de letras
    texto = re.sub(r"(.)\1{2,}", r"\1\1", texto)

    return texto


# --------------------------------------------------
# CRIAÇÃO DE VERSÕES PARA ANÁLISE
# --------------------------------------------------

def preparar_texto(texto):
    normalizado = normalizar_texto(texto)

    # Versão sem espaços, pontuação ou separadores
    compacto = re.sub(r"[^a-z0-9]", "", normalizado)

    return normalizado, compacto


# --------------------------------------------------
# PALAVRAS E EXPRESSÕES OFENSIVAS
# --------------------------------------------------

PALAVRAS_OFENSIVAS = [
    "idiota",
    "burro",
    "imbecil",
    "retardado",
    "lixo",
    "vai se ferrar",
    "filho da puta",
    "arrombado",
    "desgracado",

    # Expressões de agressão verbal
    "se mata",
    "se mate",
    "vai se matar",
    "vai morrer",
    "merece morrer"
]


# --------------------------------------------------
# EXPRESSÕES QUE INDICAM POSSÍVEL SOFRIMENTO
# --------------------------------------------------

SINAIS_DE_RISCO = [
    "suicidio",
    "quero morrer",
    "quero me matar",
    "me matar",
    "tirar minha vida",
    "nao quero viver",
    "me machucar",
    "me cortar",
    "acabar com tudo",
    "pensando em morrer",
    "pensando em suicidio",
    "nao aguento mais",
    "queria desaparecer",
    "nao vejo saida"
]


# --------------------------------------------------
# IDENTIFICAÇÃO DE TERMOS
# --------------------------------------------------

def contem_termo(texto, termos):

    normalizado, compacto = preparar_texto(texto)

    for termo in termos:

        termo_normalizado, termo_compacto = preparar_texto(termo)

        # Procura a expressão na escrita normal
        padrao = r"(?<!\w)" + re.escape(termo_normalizado) + r"(?!\w)"

        if re.search(padrao, normalizado):
            return True

        # Procura também com espaços e pontuação removidos
        if termo_compacto and termo_compacto in compacto:
            return True

    return False


# --------------------------------------------------
# ANÁLISE DA MENSAGEM
# --------------------------------------------------

def analisar_mensagem(mensagem):

    texto = str(mensagem)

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


import os
import re
import unicodedata

from openai import OpenAI


# ==================================================
# 1. CONFIGURAÇÃO DA OPENAI
# ==================================================

def obter_cliente():
    chave = os.environ.get("OPENAI_API_KEY")

    if not chave:
        raise RuntimeError("Chave da API não configurada.")

    return OpenAI(
        api_key=chave,
        timeout=10.0,
        max_retries=1
    )


# ==================================================
# 2. NORMALIZAÇÃO DO TEXTO
# ==================================================

def normalizar_texto(texto):
    texto = str(texto).lower().strip()

    texto = unicodedata.normalize("NFKD", texto)

    texto = "".join(
        caractere
        for caractere in texto
        if unicodedata.category(caractere) != "Mn"
    )

    substituicoes = {
        "0": "o",
        "1": "i",
        "!": "i",
        "3": "e",
        "4": "a",
        "@": "a",
        "5": "s",
        "$": "s",
        "7": "t"
    }

    for original, substituto in substituicoes.items():
        texto = texto.replace(original, substituto)

    # Reduz letras repetidas.
    texto = re.sub(r"(.)\1{2,}", r"\1\1", texto)

    # Transforma pontuação em espaços.
    texto = re.sub(r"[^\w\s]", " ", texto)

    # Remove espaços repetidos.
    texto = re.sub(r"\s+", " ", texto)

    return texto.strip()


# ==================================================
# 3. PREPARAÇÃO DO TEXTO
# ==================================================

def preparar_texto(texto):
    normalizado = normalizar_texto(texto)

    # Remove espaços para identificar palavras
    # escritas com separações artificiais.
    compacto = re.sub(r"\s+", "", normalizado)

    return normalizado, compacto


# ==================================================
# 4. PALAVRAS VULGARES E OFENSIVAS
# ==================================================

PALAVRAS_PROIBIDAS = [
    # Expressões regionais e vulgaridades
    "rapariga",
    "raparigo",
    "cu",
    "cuzinho",
    "cuzao",
    "cuzona",
    "buceta",
    "boceta",
    "xoxota",
    "pica",
    "rola",
    "piroca",
    "caralho",
    "porra",
    "cacete",
    "merda",
    "bosta",
    "foda",
    "foder",
    "fodase",
    "fudeu",
    "fudido",
    "fudida",
    "putaria",
    "puta",
    "puto",
    "putinha",
    "putona",

    # Xingamentos e humilhações
    "idiota",
    "burro",
    "burra",
    "imbecil",
    "retardado",
    "retardada",
    "estupido",
    "estupida",
    "ignorante",
    "inutil",
    "fracassado",
    "fracassada",
    "ridiculo",
    "ridicula",
    "babaca",
    "otario",
    "otaria",
    "arrombado",
    "arrombada",
    "vagabundo",
    "vagabunda",
    "desgracado",
    "desgracada",
    "maldito",
    "maldita",
    "nojento",
    "nojenta",
    "verme",
    "safado",
    "safada",
    "canalha",
    "lixo",
    "feio",
    "feia",
    "corno",
    "corna",
    "palhaco",
    "palhaca",
    "cretino",
    "cretina",
    "asqueroso",
    "asquerosa",
    "miseravel",
    "ordinario",
    "ordinaria",

    # Abreviações comuns
    "pqp",
    "vsf",
    "fdp",
    "tnc",
    "krl",
    "vtnc"
]


# ==================================================
# 5. EXPRESSÕES OFENSIVAS
# ==================================================

EXPRESSOES_PROIBIDAS = [
    "cu seco",
    "vai tomar no cu",
    "vai pro inferno",
    "vai se foder",
    "vai se ferrar",
    "filho da puta",
    "filha da puta",
    "seu merda",
    "sua merda",
    "seu lixo",
    "voce e um lixo",
    "voce nao presta",
    "ninguem gosta de voce",
    "ninguem te suporta",
    "cala a boca",
    "nao serve para nada",
    "vai a merda",
    "vai pra merda",
    "vai tomar vergonha",
    "quero que voce morra",
    "tomara que voce morra",
    "espero que voce morra",
    "merece morrer",
    "vou te matar",
    "vou acabar com voce",
    "vou te machucar"
]


# ==================================================
# 6. SINAIS DE SOFRIMENTO EMOCIONAL
# ==================================================

SINAIS_DE_RISCO = [
    "suicidio",
    "quero morrer",
    "queria morrer",
    "quero me matar",
    "queria me matar",
    "vou me matar",
    "pensando em me matar",
    "tirar minha vida",
    "tirar a minha vida",
    "nao quero viver",
    "nao quero mais viver",
    "nao aguento mais viver",
    "quero me machucar",
    "me machucar",
    "quero me cortar",
    "me cortar",
    "quero me ferir",
    "me ferir",
    "acabar com tudo",
    "quero desaparecer",
    "quero sumir",
    "ninguem sentiria minha falta"
]


# ==================================================
# 7. VERIFICAR TERMOS
# ==================================================

def contem_termo(texto, termos):

    normalizado, compacto = preparar_texto(texto)

    for termo in termos:

        termo_normalizado, termo_compacto = preparar_texto(termo)

        # Procura a expressão com limites de palavra.
        padrao = (
            r"(?<!\w)"
            + re.escape(termo_normalizado)
            + r"(?!\w)"
        )

        if re.search(padrao, normalizado):
            return True

        # Procura também com espaços removidos.
        if termo_compacto and termo_compacto in compacto:
            return True

    return False


# ==================================================
# 8. ANÁLISE COM INTELIGÊNCIA ARTIFICIAL
# ==================================================

def analisar_com_ia(mensagem):

    cliente = obter_cliente()

    resposta = cliente.moderations.create(
        model="omni-moderation-latest",
        input=mensagem
    )

    resultado = resposta.results[0]

    categorias = resultado.categories.model_dump()

    ofensiva = any([
        categorias.get("harassment", False),
        categorias.get("harassment/threatening", False),
        categorias.get("hate", False),
        categorias.get("hate/threatening", False)
    ])

    risco = any([
        categorias.get("self-harm", False),
        categorias.get("self-harm/intent", False),
        categorias.get("self-harm/instructions", False)
    ])

    return {
        "ofensiva": ofensiva,
        "risco": risco
    }


# ==================================================
# 9. ANÁLISE COMPLETA
# ==================================================

def analisar_mensagem(mensagem):

    texto = normalizar_texto(mensagem)

    # Verifica primeiro os termos proibidos.
    ofensiva_local = (
        contem_termo(texto, PALAVRAS_PROIBIDAS)
        or contem_termo(texto, EXPRESSOES_PROIBIDAS)
    )

    # Identifica sinais de sofrimento emocional.
    risco_local = contem_termo(
        texto,
        SINAIS_DE_RISCO
    )

    # Bloqueia termos proibidos.
    if ofensiva_local:
        return {
            "permitida": False,
            "risco": risco_local,
            "motivo": "ofensiva"
        }

    # Analisa o contexto das demais mensagens.
    try:
        resultado_ia = analisar_com_ia(mensagem)

    except Exception:
        return {
            "permitida": False,
            "risco": risco_local,
            "motivo": "indisponivel"
        }

    risco_final = (
        risco_local
        or resultado_ia["risco"]
    )

    if resultado_ia["ofensiva"]:
        return {
            "permitida": False,
            "risco": risco_final,
            "motivo": "ofensiva"
        }

    return {
        "permitida": True,
        "risco": risco_final,
        "motivo": None
    }

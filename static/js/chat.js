
const paginaChat = document.getElementById("pagina-chat");

if (!paginaChat) {
    console.error("Elemento pagina-chat não encontrado.");
    throw new Error("Não foi possível inicializar o chat.");
}

const configuracao = {
    conversaId: Number(paginaChat.dataset.conversaId),
    papel: paginaChat.dataset.papel,
    token: paginaChat.dataset.token,
    urlMensagens: paginaChat.dataset.urlMensagens,
    urlEnviar: paginaChat.dataset.urlEnviar,
    urlAvaliar: paginaChat.dataset.urlAvaliar,

    personagemProprio: {
        nome: paginaChat.dataset.personagemProprioNome,
        imagem: paginaChat.dataset.personagemProprioImagem
    },

    personagemOutro: {
        nome: paginaChat.dataset.personagemOutroNome,
        imagem: paginaChat.dataset.personagemOutroImagem
    }
};

const areaMensagens = document.getElementById("mensagens");
const formulario = document.getElementById("formulario-mensagem");
const campoMensagem = document.getElementById("campo-mensagem");
const botaoEnviar = document.getElementById("botao-enviar");
const carregando = document.getElementById("carregando");
const alertaRisco = document.getElementById("alerta-risco");

let ultimaMensagem = 0;
let conversaEncerrada = false;


// ==========================================
// LER RESPOSTA DO SERVIDOR
// ==========================================

async function lerRespostaJson(resposta) {
    const texto = await resposta.text();

    if (!texto) {
        return {};
    }

    try {
        return JSON.parse(texto);
    } catch (erro) {
        console.error(
            "O servidor não retornou um JSON válido:",
            texto
        );

        return {};
    }
}


// ==========================================
// AVISO PERSONALIZADO
// ==========================================

function adicionarEstilosAviso() {
    if (document.getElementById("estilos-aviso-chat")) {
        return;
    }

    const estilo = document.createElement("style");
    estilo.id = "estilos-aviso-chat";

    estilo.textContent = `
        .aviso-chat-fundo {
            position: fixed;
            inset: 0;
            z-index: 9999;
            display: flex;
            align-items: center;
            justify-content: center;
            padding: 20px;
            background: rgba(25, 43, 34, 0.42);
            backdrop-filter: blur(4px);
            animation: aparecerFundoChat 0.2s ease;
        }

        .aviso-chat-cartao {
            width: 100%;
            max-width: 420px;
            padding: 28px;
            border: 1px solid #D6E5DA;
            border-radius: 20px;
            background: #FFFFFF;
            box-shadow: 0 15px 45px rgba(30, 65, 47, 0.18);
            font-family: 'DM Sans', sans-serif;
            animation: aparecerCartaoChat 0.25s ease;
        }

        .aviso-chat-topo {
            display: flex;
            align-items: center;
            gap: 13px;
            margin-bottom: 17px;
        }

        .aviso-chat-icone {
            width: 45px;
            height: 45px;
            flex-shrink: 0;
            display: flex;
            align-items: center;
            justify-content: center;
            border-radius: 50%;
            background: #E8F3ED;
            color: #28664F;
            font-size: 23px;
        }

        .aviso-chat-titulo {
            margin: 0;
            color: #28664F;
            font-size: 19px;
            font-weight: 700;
            line-height: 1.35;
        }

        .aviso-chat-texto {
            margin: 0;
            color: #40564A;
            font-size: 14px;
            line-height: 1.7;
        }

        .aviso-chat-rodape {
            display: flex;
            justify-content: flex-end;
            margin-top: 25px;
        }

        .aviso-chat-botao {
            min-width: 105px;
            padding: 11px 22px;
            border: none;
            border-radius: 10px;
            background: #28664F;
            color: #FFFFFF;
            font-family: inherit;
            font-size: 14px;
            font-weight: 600;
            cursor: pointer;
            transition: background 0.2s ease, transform 0.2s ease;
        }

        .aviso-chat-botao:hover {
            background: #1D503D;
            transform: translateY(-1px);
        }

        .aviso-chat-botao:focus-visible {
            outline: 3px solid #A7CFB5;
            outline-offset: 3px;
        }

        @keyframes aparecerFundoChat {
            from { opacity: 0; }
            to { opacity: 1; }
        }

        @keyframes aparecerCartaoChat {
            from {
                opacity: 0;
                transform: translateY(10px) scale(0.98);
            }
            to {
                opacity: 1;
                transform: translateY(0) scale(1);
            }
        }

        @media (max-width: 480px) {
            .aviso-chat-cartao {
                padding: 23px;
            }

            .aviso-chat-titulo {
                font-size: 17px;
            }
        }
    `;

    document.head.appendChild(estilo);
}


function mostrarAviso(texto) {
    adicionarEstilosAviso();

    const avisoAnterior = document.getElementById("aviso-chat-fundo");

    if (avisoAnterior) {
        avisoAnterior.remove();
    }

    const fundo = document.createElement("div");
    fundo.id = "aviso-chat-fundo";
    fundo.className = "aviso-chat-fundo";
    fundo.setAttribute("role", "presentation");

    const cartao = document.createElement("div");
    cartao.className = "aviso-chat-cartao";
    cartao.setAttribute("role", "alertdialog");
    cartao.setAttribute("aria-modal", "true");
    cartao.setAttribute("aria-labelledby", "aviso-chat-titulo");
    cartao.setAttribute("aria-describedby", "aviso-chat-texto");

    const topo = document.createElement("div");
    topo.className = "aviso-chat-topo";

    const icone = document.createElement("div");
    icone.className = "aviso-chat-icone";
    icone.textContent = "!";
    icone.setAttribute("aria-hidden", "true");

    const titulo = document.createElement("h2");
    titulo.id = "aviso-chat-titulo";
    titulo.className = "aviso-chat-titulo";
    titulo.textContent = "Atenção: mensagem não enviada";

    topo.appendChild(icone);
    topo.appendChild(titulo);

    const paragrafo = document.createElement("p");
    paragrafo.id = "aviso-chat-texto";
    paragrafo.className = "aviso-chat-texto";
    paragrafo.textContent = texto;

    const rodape = document.createElement("div");
    rodape.className = "aviso-chat-rodape";

    const botaoFechar = document.createElement("button");
    botaoFechar.type = "button";
    botaoFechar.className = "aviso-chat-botao";
    botaoFechar.textContent = "Entendi";

    function fecharAviso() {
        fundo.remove();
        document.removeEventListener("keydown", fecharComEsc);
        campoMensagem.focus();
    }

    function fecharComEsc(evento) {
        if (evento.key === "Escape") {
            fecharAviso();
        }
    }

    botaoFechar.addEventListener("click", fecharAviso);

    fundo.addEventListener("click", function(evento) {
        if (evento.target === fundo) {
            fecharAviso();
        }
    });

    fundo.appendChild(cartao);
    cartao.appendChild(topo);
    cartao.appendChild(paragrafo);
    cartao.appendChild(rodape);
    rodape.appendChild(botaoFechar);

    document.body.appendChild(fundo);

    document.addEventListener("keydown", fecharComEsc);

    botaoFechar.focus();
}


// ==========================================
// OBTER PERSONAGEM
// ==========================================

function obterPersonagem(remetente) {
    if (remetente === configuracao.papel) {
        return configuracao.personagemProprio;
    }

    return configuracao.personagemOutro;
}


// ==========================================
// CRIAR AVATAR
// ==========================================

function criarAvatar(personagem, classe) {
    if (!personagem || !personagem.imagem) {
        return null;
    }

    const imagem = document.createElement("img");

    imagem.src = personagem.imagem;
    imagem.alt = "";
    imagem.className = classe;
    imagem.loading = "lazy";

    return imagem;
}


// ==========================================
// CRIAR MENSAGENS
// ==========================================

function criarMensagem(mensagem) {

    const elemento = document.createElement("div");

    elemento.classList.add("mensagem");

    const mensagemMinha = mensagem.remetente === configuracao.papel;

    if (mensagemMinha) {
        elemento.classList.add("minha-mensagem");
    } else {
        elemento.classList.add("mensagem-recebida");
    }

    const personagem = obterPersonagem(mensagem.remetente);

    const cabecalhoMensagem = document.createElement("div");

    cabecalhoMensagem.classList.add("cabecalho-mensagem");

    const avatar = criarAvatar(personagem, "avatar-mensagem");

    if (avatar) {
        cabecalhoMensagem.appendChild(avatar);
    }

    const nome = document.createElement("span");

    nome.classList.add("remetente");
    nome.textContent = personagem.nome || "Perfil anônimo";

    cabecalhoMensagem.appendChild(nome);

    const conteudo = document.createElement("div");

    conteudo.classList.add("conteudo-mensagem");
    conteudo.textContent = mensagem.conteudo;

    const horario = document.createElement("span");

    horario.classList.add("horario");

    if (mensagem.criada_em) {
        horario.textContent = mensagem.criada_em;
    }

    elemento.appendChild(cabecalhoMensagem);
    elemento.appendChild(conteudo);
    elemento.appendChild(horario);

    return elemento;
}


// ==========================================
// ALERTA DE RISCO
// ==========================================

function mostrarAlertaRisco(texto) {

    alertaRisco.replaceChildren();

    const paragrafo = document.createElement("p");

    paragrafo.textContent = texto;

    const link = document.createElement("a");

    link.href = "https://cvv.org.br";
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    link.textContent = "Acessar o site do CVV";

    alertaRisco.appendChild(paragrafo);
    alertaRisco.appendChild(link);

    alertaRisco.hidden = false;
}


// ==========================================
// ENCERRAR CONVERSA
// ==========================================

function mostrarConversaEncerrada() {

    if (conversaEncerrada) {
        return;
    }

    conversaEncerrada = true;

    campoMensagem.disabled = true;
    botaoEnviar.disabled = true;

    formulario.classList.add("bloqueado");

    const aviso = document.createElement("div");

    aviso.classList.add("mensagem-sistema");

    if (configuracao.papel === "estudante") {
        aviso.textContent = "Esta conversa foi encerrada.";
    } else {
        aviso.textContent = "O atendimento foi encerrado. Você será encaminhado ao painel.";
    }

    areaMensagens.appendChild(aviso);

    setTimeout(function() {

        if (configuracao.papel === "ouvinte") {
            window.location.href = "/ouvinte";
        } else {
            window.location.href = configuracao.urlAvaliar;
        }

    }, 1500);
}


// ==========================================
// CARREGAR MENSAGENS
// ==========================================

async function carregarMensagens() {

    if (conversaEncerrada) {
        return;
    }

    try {

        const resposta = await fetch(
            configuracao.urlMensagens,
            {
                method: "GET",
                cache: "no-store"
            }
        );

        if (!resposta.ok) {
            console.error(
                "Erro HTTP ao carregar mensagens:",
                resposta.status
            );
            return;
        }

        const dados = await lerRespostaJson(resposta);

        carregando.hidden = true;

        if (dados.status !== "ativa") {
            mostrarConversaEncerrada();
            return;
        }

        const mensagens = dados.mensagens || [];

        for (const mensagem of mensagens) {

            if (mensagem.id > ultimaMensagem) {

                const elemento = criarMensagem(mensagem);

                areaMensagens.appendChild(elemento);

                ultimaMensagem = mensagem.id;
            }
        }

        areaMensagens.scrollTop = areaMensagens.scrollHeight;

    } catch (erro) {

        console.error("Erro ao carregar mensagens:", erro);

    }
}


// ==========================================
// ENVIAR MENSAGENS
// ==========================================

formulario.addEventListener("submit", async function(evento) {

    evento.preventDefault();

    if (conversaEncerrada) {
        return;
    }

    const conteudo = campoMensagem.value.trim();

    if (!conteudo) {
        return;
    }

    botaoEnviar.disabled = true;

    try {

        const resposta = await fetch(
            configuracao.urlEnviar,
            {
                method: "POST",

                headers: {
                    "Content-Type": "application/json",
                    "X-CSRF-Token": configuracao.token
                },

                body: JSON.stringify({
                    conteudo: conteudo
                })
            }
        );

        const dados = await lerRespostaJson(resposta);

        if (!resposta.ok) {

            console.error(
                "Erro ao enviar mensagem:",
                resposta.status,
                dados
            );

            let mensagemErro = dados.erro;

            if (!mensagemErro) {
                mensagemErro = `O servidor não conseguiu enviar a mensagem (erro HTTP ${resposta.status}).`;
            }

            mostrarAviso(mensagemErro);

            return;
        }

        if (dados.sucesso === false || dados.status === "erro") {

            mostrarAviso(
                dados.erro || "Não foi possível enviar sua mensagem."
            );

            return;
        }

        campoMensagem.value = "";

        if (dados.risco && dados.aviso_risco) {
            mostrarAlertaRisco(dados.aviso_risco);
        }

        await carregarMensagens();

    } catch (erro) {

        console.error("Erro de comunicação ao enviar mensagem:", erro);

        mostrarAviso(
            "Não foi possível estabelecer comunicação com o servidor. Verifique sua conexão e tente novamente."
        );

    } finally {

        if (!conversaEncerrada) {
            botaoEnviar.disabled = false;
        }
    }

});


// ==========================================
// INICIALIZAÇÃO
// ==========================================

carregarMensagens();

setInterval(carregarMensagens, 2000);

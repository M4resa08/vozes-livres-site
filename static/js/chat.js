
const paginaChat = document.getElementById("pagina-chat");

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


/* IDENTIFICA O PERSONAGEM DE CADA REMETENTE */

function obterPersonagem(remetente) {

    if (remetente === configuracao.papel) {
        return configuracao.personagemProprio;
    }

    return configuracao.personagemOutro;
}


/* CRIA A FOTO DO PERSONAGEM */

function criarAvatar(personagem, classe) {

    if (!personagem.imagem) {
        return null;
    }

    const imagem = document.createElement("img");

    imagem.src = personagem.imagem;
    imagem.alt = "Foto de " + personagem.nome;
    imagem.classList.add(classe);

    imagem.onerror = function() {
        imagem.remove();
    };

    return imagem;
}


/* CRIA UMA MENSAGEM */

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

    /* CABEÇALHO DA MENSAGEM */

    const cabecalhoMensagem = document.createElement("div");

    cabecalhoMensagem.classList.add("cabecalho-mensagem");

    /* FOTO */

    const avatar = criarAvatar(personagem, "avatar-mensagem");

    if (avatar) {
        cabecalhoMensagem.appendChild(avatar);
    }

    /* NOME DO PERSONAGEM */

    const nome = document.createElement("span");

    nome.classList.add("remetente");
    nome.textContent = personagem.nome || "Perfil anônimo";

    cabecalhoMensagem.appendChild(nome);

    /* CONTEÚDO */

    const conteudo = document.createElement("div");

    conteudo.classList.add("conteudo-mensagem");
    conteudo.textContent = mensagem.conteudo;

    /* HORÁRIO */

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


/* ALERTA DE RISCO */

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


/* ENCERRAMENTO DA CONVERSA */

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


/* CARREGAR MENSAGENS */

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
            return;
        }

        const dados = await resposta.json();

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


/* ENVIAR MENSAGEM */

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

        const dados = await resposta.json();

        if (!resposta.ok) {

            alert(dados.erro || "Não foi possível enviar a mensagem.");

            return;
        }

        campoMensagem.value = "";

        if (dados.risco && dados.aviso_risco) {
            mostrarAlertaRisco(dados.aviso_risco);
        }

        await carregarMensagens();

    } catch (erro) {

        console.error("Erro ao enviar mensagem:", erro);

        alert("Não foi possível enviar a mensagem. Tente novamente.");

    } finally {

        if (!conversaEncerrada) {

            botaoEnviar.disabled = false;

            campoMensagem.focus();
        }
    }

});


/* INICIALIZAÇÃO */

carregarMensagens();

setInterval(carregarMensagens, 2000);

(function () {
  "use strict";

  var raiz = document.documentElement;
  var botao = document.querySelector(".alternar-tema");
  var consultaEscuro = window.matchMedia ? window.matchMedia("(prefers-color-scheme: dark)") : null;
  var chave = "mandos-tema";

  function salvo() {
    try {
      var valor = window.localStorage.getItem(chave);
      return valor === "claro" || valor === "escuro" ? valor : null;
    } catch (erro) {
      return null;
    }
  }

  function efetivo() {
    var atributo = raiz.getAttribute("data-tema");
    if (atributo === "claro" || atributo === "escuro") {
      return atributo;
    }
    return consultaEscuro && consultaEscuro.matches ? "escuro" : "claro";
  }

  function atualizarBotao() {
    if (!botao) {
      return;
    }
    var proximo = efetivo() === "escuro" ? "claro" : "escuro";
    var rotulo = proximo === "claro"
      ? botao.getAttribute("data-rotulo-para-claro")
      : botao.getAttribute("data-rotulo-para-escuro");
    if (rotulo) {
      botao.setAttribute("aria-label", rotulo);
      botao.setAttribute("title", rotulo);
    }
  }

  function aplicar(tema) {
    if (tema === "claro" || tema === "escuro") {
      raiz.setAttribute("data-tema", tema);
    } else {
      raiz.removeAttribute("data-tema");
    }
    atualizarBotao();
  }

  if (botao) {
    botao.addEventListener("click", function () {
      var proximo = efetivo() === "escuro" ? "claro" : "escuro";
      try {
        window.localStorage.setItem(chave, proximo);
      } catch (erro) {
        /* sem armazenamento local: aplica só nesta página */
      }
      aplicar(proximo);
    });
  }

  if (consultaEscuro) {
    if (typeof consultaEscuro.addEventListener === "function") {
      consultaEscuro.addEventListener("change", function () {
        if (!salvo()) {
          atualizarBotao();
        }
      });
    } else if (typeof consultaEscuro.addListener === "function") {
      consultaEscuro.addListener(function () {
        if (!salvo()) {
          atualizarBotao();
        }
      });
    }
  }

  window.addEventListener("storage", function (evento) {
    if (evento.key !== chave) {
      return;
    }
    var valor = evento.newValue;
    aplicar(valor === "claro" || valor === "escuro" ? valor : null);
  });

  atualizarBotao();
})();

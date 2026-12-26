# SPDX-License-Identifier: MIT
"""Componentes GTK 3 reutilizáveis, neutros em relação ao tema do sistema."""

from __future__ import annotations

from typing import Callable, Iterable

from ._gtk import GLib, Gtk


def margens(
    widget: Gtk.Widget,
    *,
    horizontal: int = 0,
    vertical: int = 0,
    top: int | None = None,
    bottom: int | None = None,
    start: int | None = None,
    end: int | None = None,
) -> Gtk.Widget:
    widget.set_margin_top(vertical if top is None else top)
    widget.set_margin_bottom(vertical if bottom is None else bottom)
    widget.set_margin_start(horizontal if start is None else start)
    widget.set_margin_end(horizontal if end is None else end)
    return widget


def label(
    texto: str = "",
    *,
    negrito: bool = False,
    dim: bool = False,
    wrap: bool = True,
    selecionavel: bool = False,
    xalign: float = 0.0,
    max_largura: int | None = None,
) -> Gtk.Label:
    widget = Gtk.Label()
    widget.set_xalign(xalign)
    widget.set_line_wrap(wrap)
    widget.set_line_wrap_mode(Gtk.WrapMode.WORD_CHAR)
    widget.set_selectable(selecionavel)
    if max_largura:
        widget.set_max_width_chars(max_largura)
    if negrito:
        widget.set_markup(f"<b>{GLib.markup_escape_text(str(texto))}</b>")
    else:
        widget.set_text(str(texto))
    if dim:
        widget.get_style_context().add_class("dim-label")
    return widget


def titulo(texto: str) -> Gtk.Label:
    widget = label(texto, negrito=True)
    widget.get_style_context().add_class("title")
    return widget


def cabecalho(texto: str) -> Gtk.Label:
    widget = label(texto, negrito=True)
    widget.get_style_context().add_class("heading")
    return widget


def botao(
    texto: str,
    *,
    icone: str | None = None,
    sugerido: bool = False,
    destrutivo: bool = False,
    plano: bool = False,
    tooltip: str | None = None,
    ao_clicar: Callable | None = None,
    sensivel: bool = True,
) -> Gtk.Button:
    widget = Gtk.Button(label=texto)
    if icone:
        widget.set_image(Gtk.Image.new_from_icon_name(icone, Gtk.IconSize.BUTTON))
        widget.set_always_show_image(True)
    estilo = widget.get_style_context()
    if sugerido:
        estilo.add_class("suggested-action")
    if destrutivo:
        estilo.add_class("destructive-action")
    if plano:
        widget.set_relief(Gtk.ReliefStyle.NONE)
        estilo.add_class("flat")
    if tooltip:
        widget.set_tooltip_text(tooltip)
        widget.get_accessible().set_name(tooltip)
    widget.set_sensitive(sensivel)
    if ao_clicar is not None:
        widget.connect("clicked", lambda _b: ao_clicar())
    return widget


def botao_icone(
    icone: str,
    tooltip: str,
    ao_clicar: Callable | None = None,
    *,
    sensivel: bool = True,
) -> Gtk.Button:
    widget = Gtk.Button()
    widget.set_image(Gtk.Image.new_from_icon_name(icone, Gtk.IconSize.BUTTON))
    widget.set_relief(Gtk.ReliefStyle.NONE)
    widget.get_style_context().add_class("flat")
    widget.set_tooltip_text(tooltip)
    widget.get_accessible().set_name(tooltip)
    widget.set_sensitive(sensivel)
    if ao_clicar is not None:
        widget.connect("clicked", lambda _b: ao_clicar())
    return widget


def criar_combo(itens: Iterable[tuple[str, str]], ativo: str | None = None) -> Gtk.ComboBoxText:
    lista = list(itens)
    widget = Gtk.ComboBoxText()
    for _valor, rotulo in lista:
        widget.append_text(rotulo)
    if lista:
        indice = 0
        if ativo is not None:
            for i, (valor, _rotulo) in enumerate(lista):
                if valor == ativo:
                    indice = i
                    break
        widget.set_active(indice)
    return widget


def valor_combo(widget: Gtk.ComboBoxText, itens: Iterable[tuple[str, str]]) -> str:
    lista = list(itens)
    indice = widget.get_active()
    if 0 <= indice < len(lista):
        return lista[indice][0]
    return ""


def selecionar_combo(
    widget: Gtk.ComboBoxText,
    itens: Iterable[tuple[str, str]],
    valor: str | None,
    *,
    padrao: int = 0,
) -> None:
    lista = list(itens)
    indice = padrao
    if valor is not None:
        for i, (chave, _rotulo) in enumerate(lista):
            if chave == valor:
                indice = i
                break
    if lista:
        widget.set_active(min(max(indice, 0), len(lista) - 1))


def entry(
    *,
    placeholder: str = "",
    texto: str = "",
    largura: int | None = None,
    sensivel: bool = True,
) -> Gtk.Entry:
    widget = Gtk.Entry()
    if placeholder:
        widget.set_placeholder_text(placeholder)
    if texto:
        widget.set_text(str(texto))
    if largura:
        widget.set_width_chars(largura)
    widget.set_sensitive(sensivel)
    return widget


def caixa_texto(texto: str = "", *, altura: int = 90) -> tuple[Gtk.ScrolledWindow, Gtk.TextView]:
    view = Gtk.TextView()
    view.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
    view.set_accepts_tab(False)
    view.set_left_margin(8)
    view.set_right_margin(8)
    view.set_top_margin(6)
    view.set_bottom_margin(6)
    view.get_buffer().set_text(str(texto or ""))
    scroll = Gtk.ScrolledWindow()
    scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
    scroll.set_shadow_type(Gtk.ShadowType.IN)
    scroll.set_size_request(-1, altura)
    scroll.add(view)
    return scroll, view


def texto_caixa(view: Gtk.TextView) -> str:
    buffer = view.get_buffer()
    inicio, fim = buffer.get_bounds()
    return buffer.get_text(inicio, fim, True)


def definir_texto_caixa(view: Gtk.TextView, texto: str) -> None:
    view.get_buffer().set_text(str(texto or ""))


def scrolled(
    filho: Gtk.Widget | None = None,
    *,
    horizontal: Gtk.PolicyType = Gtk.PolicyType.NEVER,
    vertical: Gtk.PolicyType = Gtk.PolicyType.AUTOMATIC,
    sombra: Gtk.ShadowType = Gtk.ShadowType.NONE,
) -> Gtk.ScrolledWindow:
    widget = Gtk.ScrolledWindow()
    widget.set_policy(horizontal, vertical)
    widget.set_shadow_type(sombra)
    widget.set_hexpand(True)
    widget.set_vexpand(True)
    if filho is not None:
        widget.add(filho)
    return widget


def frame(titulo_frame: str | None, filho: Gtk.Widget) -> Gtk.Frame:
    widget = Gtk.Frame()
    if titulo_frame:
        widget.set_label(titulo_frame)
    widget.add(filho)
    return widget


def separador() -> Gtk.Separator:
    return Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL)


def limpar_container(container: Gtk.Container) -> None:
    for filho in list(container.get_children()):
        container.remove(filho)
        filho.destroy()


def escolher_arquivo(
    pai: Gtk.Window,
    titulo_dialogo: str,
    *,
    salvar: bool = False,
    pasta: bool = False,
    nome_inicial: str | None = None,
    pasta_inicial: str | None = None,
    filtros: list[tuple[str, list[str]]] | None = None,
) -> str | None:
    if pasta:
        acao = Gtk.FileChooserAction.SELECT_FOLDER
    elif salvar:
        acao = Gtk.FileChooserAction.SAVE
    else:
        acao = Gtk.FileChooserAction.OPEN
    dialogo = Gtk.FileChooserDialog(
        title=titulo_dialogo,
        transient_for=pai,
        action=acao,
    )
    dialogo.add_buttons(
        "Cancelar",
        Gtk.ResponseType.CANCEL,
        "Selecionar" if (pasta or not salvar) else "Salvar",
        Gtk.ResponseType.ACCEPT,
    )
    if salvar:
        dialogo.set_do_overwrite_confirmation(True)
        dialogo.set_current_name(nome_inicial or "arquivo")
    if pasta_inicial:
        try:
            dialogo.set_current_folder(pasta_inicial)
        except Exception:
            pass
    for nome_filtro, padroes in filtros or []:
        filtro = Gtk.FileFilter()
        filtro.set_name(nome_filtro)
        for padrao in padroes:
            filtro.add_pattern(padrao)
        dialogo.add_filter(filtro)
    resposta = dialogo.run()
    caminho = dialogo.get_filename() if resposta == Gtk.ResponseType.ACCEPT else None
    dialogo.destroy()
    return caminho


def confirmar(
    pai: Gtk.Window,
    titulo_dialogo: str,
    texto: str,
    *,
    texto_ok: str = "Confirmar",
    destrutivo: bool = False,
) -> bool:
    dialogo = Gtk.MessageDialog(
        transient_for=pai,
        modal=True,
        message_type=Gtk.MessageType.WARNING if destrutivo else Gtk.MessageType.QUESTION,
        buttons=Gtk.ButtonsType.NONE,
        text=titulo_dialogo,
    )
    dialogo.format_secondary_text(texto)
    dialogo.add_button("Cancelar", Gtk.ResponseType.CANCEL)
    botao_ok = dialogo.add_button(texto_ok, Gtk.ResponseType.OK)
    if destrutivo:
        botao_ok.get_style_context().add_class("destructive-action")
    else:
        botao_ok.get_style_context().add_class("suggested-action")
    dialogo.set_default_response(Gtk.ResponseType.CANCEL)
    resposta = dialogo.run()
    dialogo.destroy()
    return resposta == Gtk.ResponseType.OK


def mostrar_detalhes(
    pai: Gtk.Window,
    titulo_dialogo: str,
    texto: str,
    *,
    tipo: Gtk.MessageType = Gtk.MessageType.INFO,
) -> None:
    dialogo = Gtk.MessageDialog(
        transient_for=pai,
        modal=True,
        message_type=tipo,
        buttons=Gtk.ButtonsType.CLOSE,
        text=titulo_dialogo,
    )
    dialogo.format_secondary_text(texto)
    dialogo.run()
    dialogo.destroy()

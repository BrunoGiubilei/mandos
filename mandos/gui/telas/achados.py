# SPDX-License-Identifier: MIT
"""Aba de achados: filtros, detalhe e decisão humana por achado."""

from __future__ import annotations

from .._gtk import Gtk, Pango
from .. import controladores as ctl
from ..widgets import (
    botao,
    caixa_texto,
    criar_combo,
    definir_texto_caixa,
    entry,
    frame,
    label,
    margens,
    scrolled,
    selecionar_combo,
    texto_caixa,
    valor_combo,
)

_ITENS_DECISAO = [
    ("", "Selecione uma decisão…"),
    ("confirmado", "Confirmado"),
    ("risco_aceito", "Risco aceito"),
    ("falso_positivo", "Falso positivo"),
    ("pendente", "Pendente"),
]
_ITENS_SEVERIDADE_AJUSTADA = [
    ("manter", "Manter severidade original"),
    ("baixa", "Baixa"),
    ("media", "Média"),
    ("alta", "Alta"),
]


class TelaAchados(Gtk.Box):
    def __init__(self, janela) -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.janela = janela
        self.run: dict = {}
        self.gates: dict = {}
        self.achado_selecionado = ""
        self.form_achado_id = ""
        self._form_carregado: tuple[str, str, str] = ("", "manter", "")
        self._atualizando = False
        self._ids_por_linha: dict[int, str] = {}
        self._visiveis: list[dict] = []

        self._construir_filtros()
        self.paned = Gtk.Paned(orientation=Gtk.Orientation.HORIZONTAL)
        self.paned.set_position(390)

        self._construir_lista()
        self._construir_detalhe()
        self.pack_start(self.paned, True, True, 0)

    # ------------------------------------------------------------------ UI
    def _construir_filtros(self) -> None:
        barra = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        margens(barra, horizontal=12, vertical=10)
        barra.set_valign(Gtk.Align.START)

        self.entry_busca = entry(placeholder="Buscar por descrição, arquivo, regra…", largura=26)
        self.entry_busca.set_hexpand(True)
        self.entry_busca.connect("changed", lambda _e: self._ao_filtrar())
        barra.pack_start(self.entry_busca, True, True, 0)

        self.combo_severidade = criar_combo(
            [("", "Todas as severidades"), ("alta", "Alta"), ("media", "Média"), ("baixa", "Baixa")]
        )
        self.combo_severidade.set_tooltip_text("Filtrar por severidade")
        self.combo_severidade.connect("changed", lambda _c: self._ao_filtrar())
        barra.pack_start(self.combo_severidade, False, False, 0)

        self.combo_tipo = criar_combo([("", "Todos os tipos")])
        self.combo_tipo.set_tooltip_text("Filtrar por tipo de achado")
        self.combo_tipo.connect("changed", lambda _c: self._ao_filtrar())
        barra.pack_start(self.combo_tipo, False, False, 0)

        self.combo_estado = criar_combo(
            [
                ("", "Todos os estados"),
                ("pendente", "Pendente"),
                ("confirmado", "Confirmado"),
                ("risco_aceito", "Risco aceito"),
                ("falso_positivo", "Falso positivo"),
            ]
        )
        self.combo_estado.set_tooltip_text("Filtrar por decisão registrada")
        self.combo_estado.connect("changed", lambda _c: self._ao_filtrar())
        barra.pack_start(self.combo_estado, False, False, 0)
        self.pack_start(barra, False, False, 0)

    def _construir_lista(self) -> None:
        esquerda = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        margens(esquerda, start=10, end=6, bottom=10)
        self.label_contagem = label("", dim=True)
        esquerda.pack_start(self.label_contagem, False, False, 0)

        self.lista = Gtk.ListBox()
        self.lista.set_selection_mode(Gtk.SelectionMode.SINGLE)
        self.lista.set_activate_on_single_click(True)
        self.lista.connect("row-selected", self._ao_selecionar_linha)
        self.lista.set_valign(Gtk.Align.START)
        esquerda.pack_start(scrolled(self.lista, sombra=Gtk.ShadowType.IN), True, True, 0)
        self.paned.pack1(esquerda, resize=False, shrink=False)

    def _construir_detalhe(self) -> None:
        self.detalhe = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        margens(self.detalhe, horizontal=16, vertical=12)

        self.detalhe_vazio = label(
            "Selecione um achado na lista para ver os detalhes e registrar uma decisão.",
            dim=True,
        )
        self.detalhe.pack_start(self.detalhe_vazio, False, False, 0)

        self.form = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)

        self.lbl_titulo = label("", negrito=True)
        self.lbl_titulo.get_style_context().add_class("heading")
        self.form.pack_start(self.lbl_titulo, False, False, 0)
        self.lbl_meta = label("", dim=True, selecionavel=True)
        self.form.pack_start(self.lbl_meta, False, False, 0)
        self.lbl_descricao = label("", selecionavel=True, max_largura=78)
        self.form.pack_start(self.lbl_descricao, False, False, 0)
        self.lbl_arquivo = label("", selecionavel=True, max_largura=78)
        self.form.pack_start(self.lbl_arquivo, False, False, 0)
        self.lbl_regra = label("", dim=True, selecionavel=True, max_largura=78)
        self.form.pack_start(self.lbl_regra, False, False, 0)

        self.lbl_evidencia = label("", selecionavel=True, max_largura=78)
        evidencia_box = margens(self.lbl_evidencia, horizontal=10, vertical=8)
        self.form.pack_start(frame("Evidência", evidencia_box), False, False, 0)

        self.lbl_existente = label("", dim=True, max_largura=78)
        self.form.pack_start(self.lbl_existente, False, False, 0)

        formulario = Gtk.Grid(column_spacing=12, row_spacing=8)
        formulario.set_hexpand(True)
        formulario.attach(label("Decisão", negrito=True, wrap=False), 0, 0, 1, 1)
        self.combo_decisao = criar_combo(_ITENS_DECISAO)
        formulario.attach(self.combo_decisao, 1, 0, 1, 1)
        formulario.attach(label("Severidade", negrito=True, wrap=False), 0, 1, 1, 1)
        self.combo_severidade_ajustada = criar_combo(_ITENS_SEVERIDADE_AJUSTADA)
        formulario.attach(self.combo_severidade_ajustada, 1, 1, 1, 1)
        self.form.pack_start(formulario, False, False, 0)

        self.form.pack_start(label("Justificativa (obrigatória)", negrito=True), False, False, 0)
        scroll_just, self.texto_justificativa = caixa_texto("", altura=96)
        self.form.pack_start(scroll_just, False, False, 0)
        self.form.pack_start(
            label(
                "O nome usado é o da pessoa revisora informado no topo da execução. "
                "A decisão só é gravada ao clicar em “Salvar decisão”.",
                dim=True,
            ),
            False,
            False,
            0,
        )

        self.lbl_erro = label("", selecionavel=False)
        self.lbl_erro.get_style_context().add_class("error")
        self.lbl_erro.set_no_show_all(True)
        self.form.pack_start(self.lbl_erro, False, False, 0)

        self.botao_salvar = botao(
            "Salvar decisão",
            icone="document-save-symbolic",
            sugerido=True,
            ao_clicar=self._salvar,
        )
        linha_botao = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        linha_botao.pack_end(self.botao_salvar, False, False, 0)
        self.form.pack_start(linha_botao, False, False, 0)

        self.detalhe.pack_start(self.form, False, False, 0)
        direita = scrolled(self.detalhe)
        self.paned.pack2(direita, resize=True, shrink=False)

    # ------------------------------------------------------------- dados/UI
    def atualizar(self, run: dict, gates: dict) -> None:
        self.run = run
        self.gates = gates
        antigo = self.achado_selecionado

        self._atualizando = True
        tipo_atual = valor_combo(self.combo_tipo, self._itens_tipo())
        itens_tipo = [("", "Todos os tipos")] + [
            (t, t) for t in ctl.tipos_de_achado(run)
        ]
        self.combo_tipo.remove_all()
        for _valor, rotulo in itens_tipo:
            self.combo_tipo.append_text(rotulo)
        selecionar_combo(self.combo_tipo, itens_tipo, tipo_atual)
        self._atualizando = False

        self._reconstruir_lista()
        ids_visiveis = [str(a.get("id") or "") for a in self._visiveis]
        if antigo in ids_visiveis:
            alvo = antigo
        elif ids_visiveis:
            alvo = ids_visiveis[0]
        else:
            alvo = ""
        self._selecionar_achado(alvo, preservar=(alvo == antigo))

    def _itens_tipo(self) -> list[tuple[str, str]]:
        return [("", "Todos os tipos")] + [(t, t) for t in ctl.tipos_de_achado(self.run)]

    def _reconstruir_lista(self) -> None:
        self._atualizando = True
        for filho in list(self.lista.get_children()):
            self.lista.remove(filho)
            filho.destroy()
        self._ids_por_linha.clear()
        self._visiveis = ctl.filtrar_achados(
            self.run,
            severidade=valor_combo(self.combo_severidade, self._itens_severidade()),
            tipo=valor_combo(self.combo_tipo, self._itens_tipo()),
            estado=valor_combo(self.combo_estado, self._itens_estado()),
            busca=self.entry_busca.get_text(),
        )
        total = len((self.run.get("analise") or {}).get("achados") or [])
        if total == 0:
            self.label_contagem.set_text("Nenhum achado registrado pela análise.")
        elif len(self._visiveis) == total:
            self.label_contagem.set_text(f"{total} achado(s)")
        else:
            self.label_contagem.set_text(f"{len(self._visiveis)} de {total} achado(s)")

        for achado in self._visiveis:
            aid = str(achado.get("id") or "")
            linha = self._criar_linha(achado)
            self._ids_por_linha[id(linha)] = aid
            self.lista.add(linha)
        self.lista.show_all()
        self._atualizando = False

    def _criar_linha(self, achado: dict) -> Gtk.ListBoxRow:
        linha = Gtk.ListBoxRow()
        caixa = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        margens(caixa, horizontal=8, vertical=7)
        aid = str(achado.get("id") or "")
        severidade = str(achado.get("severidade") or "")
        rotulo_sev = ctl.ROTULOS_SEVERIDADE.get(severidade, severidade or "?")
        tipo = str(achado.get("tipo") or "achado")
        topo = label(f"{aid} · {rotulo_sev} · {tipo}", negrito=True, wrap=False)
        caixa.pack_start(topo, False, False, 0)

        descricao = label(str(achado.get("descricao") or ""), dim=True)
        descricao.set_line_wrap(False)
        descricao.set_ellipsize(Pango.EllipsizeMode.END)
        descricao.set_max_width_chars(48)
        descricao.set_tooltip_text(str(achado.get("descricao") or ""))
        caixa.pack_start(descricao, False, False, 0)

        local = f"{achado.get('arquivo') or '?'}:{achado.get('linha_inicial') or '?'}"
        decisao = ctl.rotulo_decisao_achado(self.run, aid)
        caixa.pack_start(label(f"{local} — {decisao}", dim=True, wrap=False), False, False, 0)
        linha.add(caixa)
        return linha

    def _itens_severidade(self) -> list[tuple[str, str]]:
        return [("", "Todas as severidades"), ("alta", "Alta"), ("media", "Média"), ("baixa", "Baixa")]

    def _itens_estado(self) -> list[tuple[str, str]]:
        return [
            ("", "Todos os estados"),
            ("pendente", "Pendente"),
            ("confirmado", "Confirmado"),
            ("risco_aceito", "Risco aceito"),
            ("falso_positivo", "Falso positivo"),
        ]

    def _ao_filtrar(self) -> None:
        if self._atualizando:
            return
        if not hasattr(self, "lista"):
            return
        antigo = self.achado_selecionado
        self._reconstruir_lista()
        ids = [str(a.get("id") or "") for a in self._visiveis]
        alvo = antigo if antigo in ids else (ids[0] if ids else "")
        self._selecionar_achado(alvo, preservar=(alvo == antigo))

    def _selecionar_achado(self, aid: str, *, preservar: bool) -> None:
        self.achado_selecionado = aid
        linha_alvo = None
        for linha in self.lista.get_children():
            if self._ids_por_linha.get(id(linha)) == aid:
                linha_alvo = linha
                break
        self._atualizando = True
        if linha_alvo is not None:
            self.lista.select_row(linha_alvo)
        else:
            self.lista.unselect_all()
        self._atualizando = False
        self._mostrar_detalhe(aid, preservar=preservar)

    def _ao_selecionar_linha(self, _lista, linha) -> None:
        if self._atualizando or linha is None:
            return
        aid = self._ids_por_linha.get(id(linha), "")
        if not aid:
            return
        self.achado_selecionado = aid
        self._mostrar_detalhe(aid, preservar=False)

    def _achar(self, aid: str) -> dict | None:
        for achado in ((self.run.get("analise") or {}).get("achados") or []):
            if isinstance(achado, dict) and str(achado.get("id") or "") == aid:
                return achado
        return None

    def _valores_form(self) -> tuple[str, str, str]:
        return (
            valor_combo(self.combo_decisao, _ITENS_DECISAO),
            valor_combo(self.combo_severidade_ajustada, _ITENS_SEVERIDADE_AJUSTADA),
            texto_caixa(self.texto_justificativa),
        )

    def _form_sujo(self) -> bool:
        return self._valores_form() != self._form_carregado

    def _mostrar_detalhe(self, aid: str, *, preservar: bool) -> None:
        achado = self._achar(aid) if aid else None
        if achado is None:
            self.form.hide()
            self.detalhe_vazio.show()
            self.form_achado_id = ""
            return
        self.detalhe_vazio.hide()
        self.form.show_all()
        self.lbl_erro.hide()

        self.lbl_titulo.set_text(
            f"{achado.get('id', '?')} · {achado.get('tipo') or 'achado'}"
        )
        severidade = str(achado.get("severidade") or "")
        self.lbl_meta.set_text(
            f"Severidade {ctl.ROTULOS_SEVERIDADE.get(severidade, severidade or '?')} · "
            f"{achado.get('arquivo') or '?'}:{achado.get('linha_inicial') or '?'}"
        )
        self.lbl_descricao.set_text(str(achado.get("descricao") or ""))
        self.lbl_arquivo.set_text(f"Arquivo: {achado.get('arquivo') or '?'}")
        if achado.get("regra_id"):
            self.lbl_regra.set_text(
                f"Regra: {achado.get('origem') or achado.get('regra_id')} "
                f"(versão {achado.get('regra_versao') or '?'})"
            )
        else:
            self.lbl_regra.set_text("Sem regra estática associada.")
        self.lbl_evidencia.set_text(str(achado.get("evidencia_raw") or "Sem evidência textual."))

        existente = ctl.decisao_do_achado(self.run, aid)
        if existente:
            self.lbl_existente.set_text(
                f"Decisão registrada por {existente.get('revisor') or '—'} em "
                f"{ctl.formatar_data_hora(existente.get('timestamp'))}."
            )
        else:
            self.lbl_existente.set_text("Ainda não há decisão registrada para este achado.")

        if preservar and self.form_achado_id == aid and self._form_sujo():
            return

        if existente:
            decisao = str(existente.get("decisao") or "")
            severidade_ajustada = existente.get("severidade_ajustada") or "manter"
            justificativa = str(existente.get("justificativa") or "")
        else:
            decisao = ""
            severidade_ajustada = "manter"
            justificativa = ""
        selecionar_combo(self.combo_decisao, _ITENS_DECISAO, decisao or None, padrao=0)
        selecionar_combo(
            self.combo_severidade_ajustada,
            _ITENS_SEVERIDADE_AJUSTADA,
            str(severidade_ajustada),
            padrao=0,
        )
        definir_texto_caixa(self.texto_justificativa, justificativa)
        self.form_achado_id = aid
        self._form_carregado = self._valores_form()

    def _mostrar_erro(self, mensagem: str) -> None:
        self.lbl_erro.set_text(mensagem)
        self.lbl_erro.show()

    def _salvar(self) -> None:
        if not self.achado_selecionado:
            return
        self.lbl_erro.hide()
        try:
            decisao = valor_combo(self.combo_decisao, _ITENS_DECISAO)
            sev = valor_combo(self.combo_severidade_ajustada, _ITENS_SEVERIDADE_AJUSTADA)
            dados = ctl.validar_decisao(
                self.janela.texto_revisor(),
                decisao,
                texto_caixa(self.texto_justificativa),
                None if sev == "manter" else sev,
            )
        except ValueError as exc:
            self._mostrar_erro(str(exc))
            return
        self.janela.aplicar_revisao(
            decisoes=[{"achado_id": self.achado_selecionado, **dados}]
        )

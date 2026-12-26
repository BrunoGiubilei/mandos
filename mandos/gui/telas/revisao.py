# SPDX-License-Identifier: MIT
"""Aba de revisão humana: registro de G3, rastreabilidade (G4), achados (G5) e observações."""

from __future__ import annotations

from .._gtk import Gtk
from .. import controladores as ctl
from ..widgets import (
    botao,
    caixa_texto,
    cabecalho,
    criar_combo,
    definir_texto_caixa,
    entry,
    frame,
    label,
    margens,
    scrolled,
    separador,
    texto_caixa,
    valor_combo,
)

_ITENS_TIPO_REGISTRO = [("requisito", "Requisito"), ("adr", "ADR"), ("prompt", "Prompt")]


class TelaRevisao(Gtk.ScrolledWindow):
    def __init__(self, janela) -> None:
        super().__init__()
        self.janela = janela
        self.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.run: dict = {}
        self.gates: dict = {}
        self._run_id = ""
        self._checks: dict[str, Gtk.CheckButton] = {}
        self._textos: dict[str, Gtk.TextView] = {}
        self._metas: dict[str, Gtk.Label] = {}
        self._erros_conf: dict[str, Gtk.Label] = {}
        self._estado_imgs: dict[str, Gtk.Image] = {}
        self._estado_labels: dict[str, Gtk.Label] = {}
        self._check_carregado: dict[str, bool] = {}
        self._texto_carregado: dict[str, str] = {}
        self._obs_carregado = ""

        self.conteudo = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        margens(self.conteudo, horizontal=18, vertical=14)
        self.add(self.conteudo)

        self.conteudo.pack_start(
            label(
                "As confirmações abaixo são declarações humanas explícitas. Preencha o nome da "
                "pessoa revisora no topo da execução e justifique cada confirmação. O Mandos grava "
                "cada alteração imediatamente e recalcula os gates.",
                dim=True,
            ),
            False,
            False,
            0,
        )

        self._construir_g3()
        self._construir_g4()
        self._construir_g5()
        self._construir_observacoes()

    # ---------------------------------------------------------------- blocos
    def _linha_estado(self, tipo: str) -> Gtk.Box:
        caixa = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        imagem = Gtk.Image.new_from_icon_name("dialog-warning-symbolic", Gtk.IconSize.BUTTON)
        texto = label("", negrito=True, wrap=False)
        caixa.pack_start(imagem, False, False, 0)
        caixa.pack_start(texto, False, False, 0)
        self._estado_imgs[tipo] = imagem
        self._estado_labels[tipo] = texto
        return caixa

    def _bloco_confirmacao(self, tipo: str, texto_check: str) -> Gtk.Box:
        caixa = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        caixa.pack_start(separador(), False, False, 0)
        caixa.pack_start(cabecalho("Confirmação humana"), False, False, 0)
        meta = label("Não confirmado", dim=True)
        self._metas[tipo] = meta
        caixa.pack_start(meta, False, False, 0)

        check = Gtk.CheckButton(label=texto_check)
        self._checks[tipo] = check
        caixa.pack_start(check, False, False, 0)
        caixa.pack_start(
            label("Justificativa (obrigatória para confirmar)", negrito=True),
            False,
            False,
            0,
        )
        scroll, view = caixa_texto("", altura=80)
        self._textos[tipo] = view
        caixa.pack_start(scroll, False, False, 0)

        erro = label("")
        erro.get_style_context().add_class("error")
        erro.set_no_show_all(True)
        self._erros_conf[tipo] = erro
        caixa.pack_start(erro, False, False, 0)

        linha = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        linha.pack_end(
            botao(
                "Salvar confirmação",
                icone="document-save-symbolic",
                sugerido=True,
                ao_clicar=lambda t=tipo: self._salvar_confirmacao(t),
            ),
            False,
            False,
            0,
        )
        caixa.pack_start(linha, False, False, 0)
        return caixa

    def _construir_g3(self) -> None:
        caixa = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        caixa.pack_start(self._linha_estado("registros"), False, False, 0)
        caixa.pack_start(
            label(
                "Documentos de requisitos, ADRs e prompts detectados pela análise. Se o snapshot "
                "não tiver esses artefatos, cadastre um registro manual para atender ao G3.",
                dim=True,
            ),
            False,
            False,
            0,
        )
        self.lbl_g3_artefatos = label("", selecionavel=True)
        caixa.pack_start(self.lbl_g3_artefatos, False, False, 0)

        caixa.pack_start(cabecalho("Registros manuais"), False, False, 0)
        self.box_registros = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        caixa.pack_start(self.box_registros, False, False, 0)

        form = Gtk.Grid(column_spacing=8, row_spacing=8)
        form.set_hexpand(True)
        self.combo_tipo_registro = criar_combo(_ITENS_TIPO_REGISTRO)
        form.attach(label("Tipo", negrito=True, wrap=False), 0, 0, 1, 1)
        form.attach(self.combo_tipo_registro, 1, 0, 1, 1)
        form.attach(label("Referência", negrito=True, wrap=False), 0, 1, 1, 1)
        self.entry_ref = entry(placeholder="Ex.: docs/requisitos.md ou requisito do cliente", largura=40)
        self.entry_ref.set_hexpand(True)
        form.attach(self.entry_ref, 1, 1, 1, 1)
        form.attach(label("Descrição", negrito=True, wrap=False), 0, 2, 1, 1)
        self.entry_desc = entry(placeholder="Descrição opcional", largura=40)
        self.entry_desc.set_hexpand(True)
        form.attach(self.entry_desc, 1, 2, 1, 1)
        caixa.pack_start(form, False, False, 0)

        self.lbl_registro_erro = label("")
        self.lbl_registro_erro.get_style_context().add_class("error")
        self.lbl_registro_erro.set_no_show_all(True)
        caixa.pack_start(self.lbl_registro_erro, False, False, 0)
        linha = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        linha.pack_end(
            botao(
                "Adicionar registro",
                icone="list-add-symbolic",
                ao_clicar=self._salvar_registro,
            ),
            False,
            False,
            0,
        )
        caixa.pack_start(linha, False, False, 0)

        caixa.pack_start(
            self._bloco_confirmacao(
                "registros",
                "Confirmo que os registros de requisitos, ADRs e prompts foram revisados (G3)",
            ),
            False,
            False,
            0,
        )
        self.conteudo.pack_start(
            frame("G3 — Registros de requisitos, ADRs e prompts", margens(caixa, horizontal=12, vertical=10)),
            False,
            False,
            0,
        )

    def _construir_g4(self) -> None:
        caixa = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        caixa.pack_start(self._linha_estado("rastreabilidade"), False, False, 0)
        self.lbl_g4_resumo = label("", dim=True)
        caixa.pack_start(self.lbl_g4_resumo, False, False, 0)

        self.lbl_sem_rastreabilidade = label(
            "Nenhuma linha de rastreabilidade foi detectada pela análise.", dim=True
        )
        self.lbl_sem_rastreabilidade.set_no_show_all(True)
        caixa.pack_start(self.lbl_sem_rastreabilidade, False, False, 0)

        self.modelo_rast = Gtk.ListStore(str, str, str, str, str)
        self.arvore_rast = Gtk.TreeView(model=self.modelo_rast)
        for i, titulo_coluna in enumerate(("Requisito", "Código", "Teste", "Documentação", "Status")):
            renderer = Gtk.CellRendererText()
            coluna = Gtk.TreeViewColumn(titulo_coluna, renderer, text=i)
            coluna.set_resizable(True)
            self.arvore_rast.append_column(coluna)
        self.scroll_rast = scrolled(self.arvore_rast, horizontal=Gtk.PolicyType.AUTOMATIC)
        self.scroll_rast.set_size_request(-1, 170)
        self.scroll_rast.set_shadow_type(Gtk.ShadowType.IN)
        caixa.pack_start(self.scroll_rast, False, False, 0)

        caixa.pack_start(
            self._bloco_confirmacao(
                "rastreabilidade",
                "Confirmo que a matriz de rastreabilidade foi revisada (G4)",
            ),
            False,
            False,
            0,
        )
        self.conteudo.pack_start(
            frame("G4 — Matriz de rastreabilidade", margens(caixa, horizontal=12, vertical=10)),
            False,
            False,
            0,
        )

    def _construir_g5(self) -> None:
        caixa = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        caixa.pack_start(self._linha_estado("achados"), False, False, 0)
        self.lbl_g5_resumo = label("", dim=True)
        caixa.pack_start(self.lbl_g5_resumo, False, False, 0)
        self.lbl_g5_pendencias = label("", dim=True)
        caixa.pack_start(self.lbl_g5_pendencias, False, False, 0)
        linha = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        linha.pack_start(
            botao(
                "Ir para Achados",
                icone="go-next-symbolic",
                ao_clicar=lambda: self.janela.mostrar_aba("achados"),
            ),
            False,
            False,
            0,
        )
        caixa.pack_start(linha, False, False, 0)
        caixa.pack_start(
            self._bloco_confirmacao(
                "achados",
                "Confirmo que os achados foram decididos e os riscos aceitos estão justificados (G5)",
            ),
            False,
            False,
            0,
        )
        self.conteudo.pack_start(
            frame("G5 — Achados, decisões e riscos aceitos", margens(caixa, horizontal=12, vertical=10)),
            False,
            False,
            0,
        )

    def _construir_observacoes(self) -> None:
        caixa = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        caixa.pack_start(
            label("Observações gerais da revisão (opcional).", dim=True), False, False, 0
        )
        scroll, self.texto_observacoes = caixa_texto("", altura=90)
        caixa.pack_start(scroll, False, False, 0)
        linha = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        linha.pack_end(
            botao(
                "Salvar observações",
                icone="document-save-symbolic",
                ao_clicar=self._salvar_observacoes,
            ),
            False,
            False,
            0,
        )
        caixa.pack_start(linha, False, False, 0)
        self.conteudo.pack_start(
            frame("Observações da revisão", margens(caixa, horizontal=12, vertical=10)),
            False,
            False,
            0,
        )

    # ---------------------------------------------------------------- dados
    def atualizar(self, run: dict, gates: dict) -> None:
        self.run = run
        self.gates = gates
        rid = str(run.get("run_id") or "")
        mudou = rid != self._run_id
        if mudou:
            self._run_id = rid
            for erro in self._erros_conf.values():
                erro.hide()
            self.lbl_registro_erro.hide()

        self._atualizar_g3(run, gates, resetar=mudou)
        self._atualizar_g4(run, gates, resetar=mudou)
        self._atualizar_g5(run, gates, resetar=mudou)
        self._atualizar_observacoes(run, resetar=mudou)

    def _atualizar_estado_gate(self, tipo: str, gates: dict) -> None:
        gate_id = ctl.INFO_CONFIRMACOES[tipo]["gate"]
        info = gates.get(gate_id) or {}
        atendido = bool(info.get("atendido"))
        img = self._estado_imgs[tipo]
        img.set_from_icon_name(
            "emblem-ok-symbolic" if atendido else "dialog-warning-symbolic",
            Gtk.IconSize.BUTTON,
        )
        texto = f"Gate {gate_id} " + ("atendido" if atendido else "pendente")
        self._estado_labels[tipo].set_text(texto)
        dica = ctl.texto_gate(gate_id, info)
        img.set_tooltip_text(dica)
        self._estado_labels[tipo].set_tooltip_text(dica)

    def _atualizar_confirmacao(self, tipo: str, run: dict, gates: dict, *, resetar: bool) -> None:
        self._atualizar_estado_gate(tipo, gates)
        info = ctl.confirmacoes_do_run(run).get(tipo) or {}
        self._metas[tipo].set_text(ctl.descricao_confirmacao(info))

        confirmado_salvo = bool(info.get("confirmado"))
        texto_salvo = str(info.get("justificativa") or "")
        check = self._checks[tipo]
        view = self._textos[tipo]

        if resetar or check.get_active() == self._check_carregado.get(tipo, False):
            check.set_active(confirmado_salvo)
        self._check_carregado[tipo] = confirmado_salvo

        if resetar or texto_caixa(view) == self._texto_carregado.get(tipo, ""):
            definir_texto_caixa(view, texto_salvo)
        self._texto_carregado[tipo] = texto_salvo

    def _atualizar_g3(self, run: dict, gates: dict, *, resetar: bool) -> None:
        analise = run.get("analise") or {}
        artefatos = analise.get("artefatos") or {}
        partes = []
        for chave, nome in (("requisitos", "requisitos"), ("adrs", "ADRs"), ("prompts", "prompts")):
            itens = [str(i) for i in (artefatos.get(chave) or [])]
            partes.append(f"{nome}: {len(itens)}" + (f" ({', '.join(itens)})" if itens else ""))
        self.lbl_g3_artefatos.set_text("Artefatos detectados — " + "; ".join(partes) + ".")

        for filho in list(self.box_registros.get_children()):
            self.box_registros.remove(filho)
            filho.destroy()
        registros = ctl.registros_do_run(run)
        if not registros:
            self.box_registros.pack_start(
                label("Nenhum registro manual cadastrado.", dim=True), False, False, 0
            )
        else:
            for registro in registros:
                ref = str(registro.get("referencia") or "")
                desc = str(registro.get("descricao") or "")
                texto = (
                    f"{registro.get('id', '?')} · {registro.get('tipo', '?')} · {ref}"
                    + (f" — {desc}" if desc else "")
                    + f" (por {registro.get('revisor') or '—'})"
                )
                self.box_registros.pack_start(label(texto, selecionavel=True), False, False, 0)
        self.box_registros.show_all()
        self._atualizar_confirmacao("registros", run, gates, resetar=resetar)

    def _atualizar_g4(self, run: dict, gates: dict, *, resetar: bool) -> None:
        linhas = [l for l in ((run.get("analise") or {}).get("rastreabilidade") or []) if isinstance(l, dict)]
        self.modelo_rast.clear()
        for linha in linhas:
            self.modelo_rast.append(
                [
                    str(linha.get("requisito") or ""),
                    str(linha.get("codigo_ref") or "—"),
                    str(linha.get("teste_ref") or "—"),
                    str(linha.get("doc_ref") or "—"),
                    str(linha.get("status") or ""),
                ]
            )
        if linhas:
            self.lbl_sem_rastreabilidade.hide()
            self.scroll_rast.show()
            self.lbl_g4_resumo.set_text(f"{len(linhas)} linha(s) na matriz de rastreabilidade.")
        else:
            self.scroll_rast.hide()
            self.lbl_sem_rastreabilidade.show()
            self.lbl_g4_resumo.set_text("A análise não encontrou requisitos rastreáveis no snapshot.")
        self._atualizar_confirmacao("rastreabilidade", run, gates, resetar=resetar)

    def _atualizar_g5(self, run: dict, gates: dict, *, resetar: bool) -> None:
        contagem = ctl.contagens_achados(run)
        total = len((run.get("analise") or {}).get("achados") or [])
        self.lbl_g5_resumo.set_text(
            f"{total} achado(s) — sem decisão/pendentes: {contagem.get('pendente', 0)}; "
            f"confirmados: {contagem.get('confirmado', 0)}; "
            f"riscos aceitos: {contagem.get('risco_aceito', 0)}; "
            f"falsos positivos: {contagem.get('falso_positivo', 0)}."
        )
        gate = gates.get("G5") or {}
        if gate.get("atendido"):
            self.lbl_g5_pendencias.set_text("Gate G5 atendido.")
        elif gate.get("pendencia"):
            self.lbl_g5_pendencias.set_text(f"Pendência: {gate.get('pendencia')}")
        else:
            self.lbl_g5_pendencias.set_text("")
        self._atualizar_confirmacao("achados", run, gates, resetar=resetar)

    def _atualizar_observacoes(self, run: dict, *, resetar: bool) -> None:
        texto_salvo = str((run.get("revisao") or {}).get("observacoes") or "")
        view = self.texto_observacoes
        if resetar or texto_caixa(view) == self._obs_carregado:
            definir_texto_caixa(view, texto_salvo)
        self._obs_carregado = texto_salvo

    # ---------------------------------------------------------------- ações
    def _salvar_confirmacao(self, tipo: str) -> None:
        erro = self._erros_conf[tipo]
        erro.hide()
        try:
            dados = ctl.validar_confirmacao(
                self.janela.texto_revisor(),
                self._checks[tipo].get_active(),
                texto_caixa(self._textos[tipo]),
            )
        except ValueError as exc:
            erro.set_text(str(exc))
            erro.show()
            return
        self.janela.aplicar_revisao(confirmacoes={tipo: dados})

    def _salvar_registro(self) -> None:
        self.lbl_registro_erro.hide()
        try:
            dados = ctl.validar_registro(
                self.janela.texto_revisor(),
                valor_combo(self.combo_tipo_registro, _ITENS_TIPO_REGISTRO),
                self.entry_ref.get_text(),
                self.entry_desc.get_text(),
            )
        except ValueError as exc:
            self.lbl_registro_erro.set_text(str(exc))
            self.lbl_registro_erro.show()
            return
        ok = self.janela.aplicar_revisao(
            registros=[
                {
                    "tipo": dados["tipo"],
                    "referencia": dados["referencia"],
                    "descricao": dados["descricao"],
                    "revisor": dados["revisor"],
                }
            ]
        )
        if ok:
            self.entry_ref.set_text("")
            self.entry_desc.set_text("")

    def _salvar_observacoes(self) -> None:
        try:
            ctl.exigir_revisor(self.janela.texto_revisor())
        except ValueError as exc:
            self.janela.exibir_info(str(exc), "erro")
            return
        self.janela.aplicar_revisao(observacoes=texto_caixa(self.texto_observacoes))

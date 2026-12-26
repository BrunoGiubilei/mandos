# SPDX-License-Identifier: MIT
"""Janela principal GTK 3 do Mandos."""

from __future__ import annotations

import threading
from pathlib import Path

from ._gtk import Gdk, GLib, Gtk, Pango
from . import controladores as ctl
from .dialogos import DialogoChaves, DialogoNorma, DialogoSnapshot, DialogoVerificacao
from .telas.achados import TelaAchados
from .telas.emissao import TelaEmissao
from .telas.resumo import TelaResumo
from .telas.revisao import TelaRevisao
from .widgets import (
    botao,
    botao_icone,
    cabecalho,
    confirmar,
    label,
    limpar_container,
    margens,
    mostrar_detalhes,
    scrolled,
)
from .. import armazenamento, normas, revisao, servicos, snapshot as snapshot_mod
from ..analise import analisar_run


class JanelaMandos(Gtk.ApplicationWindow):
    def __init__(self, app, run_inicial: str | None = None) -> None:
        super().__init__(application=app, title="Mandos")
        self.set_default_size(1240, 800)
        self.set_size_request(980, 640)

        self.run_inicial = run_inicial
        self.run_id_atual: str | None = None
        self.identificador_atual: str | None = None
        self.run_atual: dict = {}
        self.gates_atuais: dict = {}
        self._ocupado = False
        self._atualizando_lista = False
        self._fechada = False
        self._linhas_runs: dict[int, str] = {}
        self._botoes_cabecalho: list[Gtk.Button] = []

        self.connect("delete-event", self._ao_tentar_fechar)
        self.connect("destroy", self._ao_destruir)

        self._construir_cabecalho()
        self._construir_corpo()
        self._construir_atalhos()
        self.show_all()
        self.info_bar.set_revealed(False)
        self.spinner.hide()
        self._inicializar_dados()
        self.present()

    # ------------------------------------------------------------- montagem
    def _construir_cabecalho(self) -> None:
        header = Gtk.HeaderBar()
        header.set_show_close_button(True)
        header.set_title("Mandos")
        header.set_subtitle("Pronto")
        self.set_titlebar(header)
        self.header = header

        self.btn_novo = botao(
            "Novo snapshot",
            icone="document-new-symbolic",
            sugerido=True,
            tooltip="Criar snapshot de um repositório (Ctrl+N)",
            ao_clicar=self.abrir_snapshot,
        )
        header.pack_start(self.btn_novo)

        self.btn_verificar_global = botao(
            "Verificar certificado",
            icone="emblem-ok-symbolic",
            tooltip="Verificar um certificado JSON",
            ao_clicar=lambda: self.abrir_verificacao(),
        )
        self.btn_chaves = botao(
            "Chaves",
            icone="dialog-password-symbolic",
            tooltip="Gerenciar chaves Ed25519 locais",
            ao_clicar=self.abrir_chaves,
        )
        self.btn_norma = botao(
            "Norma",
            icone="help-about-symbolic",
            tooltip="Consultar normas e reemitir certificados",
            ao_clicar=self.abrir_norma,
        )
        header.pack_end(self.btn_norma)
        header.pack_end(self.btn_chaves)
        header.pack_end(self.btn_verificar_global)

        self.spinner = Gtk.Spinner()
        self.spinner.set_no_show_all(True)
        self.spinner.set_tooltip_text("Operação em andamento")
        header.pack_end(self.spinner)
        self._botoes_cabecalho = [
            self.btn_novo,
            self.btn_verificar_global,
            self.btn_chaves,
            self.btn_norma,
        ]

    def _construir_corpo(self) -> None:
        raiz = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.add(raiz)

        self.info_bar = Gtk.InfoBar()
        self.info_bar.set_show_close_button(True)
        self.info_label = label("", wrap=True, max_largura=140)
        self.info_bar.get_content_area().pack_start(self.info_label, True, True, 0)
        self.info_bar.connect("response", lambda *_args: self.info_bar.set_revealed(False))
        raiz.pack_start(self.info_bar, False, False, 0)

        self.paned = Gtk.Paned(orientation=Gtk.Orientation.HORIZONTAL)
        self.paned.set_position(305)
        raiz.pack_start(self.paned, True, True, 0)

        self._construir_barra_lateral()
        self._construir_conteudo()

    def _construir_barra_lateral(self) -> None:
        lateral = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        margens(lateral, horizontal=10, vertical=10)
        lateral.set_size_request(280, -1)

        topo = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        titulo_lista = cabecalho("Execuções")
        titulo_lista.set_hexpand(True)
        topo.pack_start(titulo_lista, True, True, 0)
        self.btn_atualizar_lista = botao_icone(
            "view-refresh-symbolic",
            "Recarregar execuções do disco (F5)",
            self.recarregar_tudo,
        )
        topo.pack_end(self.btn_atualizar_lista, False, False, 0)
        lateral.pack_start(topo, False, False, 0)

        self.lista_runs = Gtk.ListBox()
        self.lista_runs.set_selection_mode(Gtk.SelectionMode.SINGLE)
        self.lista_runs.set_activate_on_single_click(True)
        self.lista_runs.connect("row-selected", self._ao_selecionar_linha)
        lateral.pack_start(scrolled(self.lista_runs, sombra=Gtk.ShadowType.IN), True, True, 0)

        lateral.pack_start(
            label(
                str(armazenamento.runs_dir()),
                dim=True,
                selecionavel=True,
                max_largura=38,
            ),
            False,
            False,
            0,
        )
        lateral.pack_start(
            botao(
                "Novo snapshot",
                icone="document-new-symbolic",
                sugerido=True,
                ao_clicar=self.abrir_snapshot,
            ),
            False,
            False,
            0,
        )
        self.paned.pack1(lateral, resize=False, shrink=False)

    def _construir_conteudo(self) -> None:
        self.stack_principal = Gtk.Stack()
        self.stack_principal.set_hexpand(True)
        self.stack_principal.set_vexpand(True)

        self.pagina_vazia = self._construir_pagina_vazia()
        self.stack_principal.add_named(self.pagina_vazia, "vazio")

        self.pagina_run = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self._construir_cabecalho_run()
        self._construir_abas_run()
        self.stack_principal.add_named(self.pagina_run, "run")
        self.stack_principal.set_visible_child_name("vazio")
        self.paned.pack2(self.stack_principal, resize=True, shrink=False)

    def _construir_pagina_vazia(self) -> Gtk.Box:
        caixa = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        caixa.set_halign(Gtk.Align.CENTER)
        caixa.set_valign(Gtk.Align.CENTER)
        caixa.set_hexpand(True)
        caixa.set_vexpand(True)
        imagem = Gtk.Image.new_from_icon_name("document-new-symbolic", Gtk.IconSize.DIALOG)
        caixa.pack_start(imagem, False, False, 0)
        titulo_vazio = label("Nenhuma execução ainda", negrito=True, xalign=0.5)
        titulo_vazio.get_style_context().add_class("title")
        caixa.pack_start(titulo_vazio, False, False, 0)
        caixa.pack_start(
            label(
                "Crie um snapshot de um repositório para iniciar o inventário, a análise "
                "estática e a revisão humana.",
                dim=True,
                xalign=0.5,
                max_largura=58,
            ),
            False,
            False,
            0,
        )
        caixa.pack_start(
            botao(
                "Criar primeiro snapshot",
                icone="document-new-symbolic",
                sugerido=True,
                ao_clicar=self.abrir_snapshot,
            ),
            False,
            False,
            0,
        )
        return caixa

    def _construir_cabecalho_run(self) -> None:
        caixa = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        margens(caixa, horizontal=16, vertical=12)

        topo = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        esquerda = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        esquerda.set_hexpand(True)
        self.lbl_run_repo = label("", negrito=True)
        self.lbl_run_repo.get_style_context().add_class("title")
        esquerda.pack_start(self.lbl_run_repo, False, False, 0)
        self.lbl_run_id = label("", dim=True, selecionavel=True)
        esquerda.pack_start(self.lbl_run_id, False, False, 0)
        topo.pack_start(esquerda, True, True, 0)

        self.btn_analisar = botao(
            "Analisar",
            icone="view-refresh-symbolic",
            tooltip="Executar a análise estática somente leitura desta run",
            ao_clicar=self._analisar,
        )
        topo.pack_end(self.btn_analisar, False, False, 0)
        caixa.pack_start(topo, False, False, 0)

        self.lbl_run_snapshot = label("", dim=True, selecionavel=True)
        caixa.pack_start(self.lbl_run_snapshot, False, False, 0)

        self.caixa_gates = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        caixa.pack_start(self.caixa_gates, False, False, 0)

        linha_revisor = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        linha_revisor.pack_start(label("Pessoa revisora:", negrito=True, wrap=False), False, False, 0)
        self.entry_revisor = Gtk.Entry()
        self.entry_revisor.set_placeholder_text("Nome de quem está revisando (obrigatório para salvar)")
        self.entry_revisor.set_width_chars(34)
        self.entry_revisor.set_tooltip_text(
            "Identificação humana usada nas decisões e confirmações. Não é preenchida automaticamente."
        )
        linha_revisor.pack_start(self.entry_revisor, False, False, 0)
        linha_revisor.pack_start(
            label(
                "Obrigatória para decisões, confirmações e registros manuais.",
                dim=True,
            ),
            False,
            False,
            0,
        )
        caixa.pack_start(linha_revisor, False, False, 0)
        self.pagina_run.pack_start(caixa, False, False, 0)

    def _construir_abas_run(self) -> None:
        self.stack_run = Gtk.Stack()
        self.stack_run.set_vexpand(True)
        self.pagina_resumo = TelaResumo(self)
        self.pagina_achados = TelaAchados(self)
        self.pagina_revisao = TelaRevisao(self)
        self.pagina_emissao = TelaEmissao(self)
        self.stack_run.add_titled(self.pagina_resumo, "resumo", "Resumo")
        self.stack_run.add_titled(self.pagina_achados, "achados", "Achados")
        self.stack_run.add_titled(self.pagina_revisao, "revisao", "Revisão")
        self.stack_run.add_titled(self.pagina_emissao, "emissao", "Emissão")
        self.stack_run.set_visible_child_name("resumo")

        barra_abas = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        margens(barra_abas, horizontal=16, vertical=4)
        switcher = Gtk.StackSwitcher()
        switcher.set_stack(self.stack_run)
        switcher.set_halign(Gtk.Align.START)
        barra_abas.pack_start(switcher, False, False, 0)
        self.pagina_run.pack_start(barra_abas, False, False, 0)
        self.pagina_run.pack_start(self.stack_run, True, True, 0)

    def _construir_atalhos(self) -> None:
        grupo = Gtk.AccelGroup()
        self.add_accel_group(grupo)
        grupo.connect(Gdk.KEY_n, Gdk.ModifierType.CONTROL_MASK, 0, self._atalho_snapshot)
        grupo.connect(Gdk.KEY_F5, 0, 0, self._atalho_recarregar)

    def _atalho_snapshot(self, *_args) -> bool:
        if not self._ocupado:
            self.abrir_snapshot()
        return True

    def _atalho_recarregar(self, *_args) -> bool:
        if not self._ocupado:
            self.recarregar_tudo()
        return True

    # ---------------------------------------------------------------- dados
    def _inicializar_dados(self) -> None:
        alvo: str | None = None
        if self.run_inicial:
            try:
                alvo = armazenamento.resolver_run(self.run_inicial)
            except Exception as exc:
                self.exibir_info(f"Run inicial não encontrada: {exc}", "erro")
        if not alvo:
            try:
                runs = armazenamento.listar_runs()
            except Exception as exc:
                runs = []
                self.exibir_info(f"Não foi possível listar as execuções: {exc}", "erro")
            if runs:
                alvo = str(runs[0].get("run_id") or "")
        self._preencher_lista_runs(alvo)
        if alvo:
            self._mostrar_run(alvo, resetar_revisor=True)
        else:
            self._mostrar_vazio()

    def _preencher_lista_runs(self, alvo: str | None) -> None:
        self._atualizando_lista = True
        for filho in list(self.lista_runs.get_children()):
            self.lista_runs.remove(filho)
            filho.destroy()
        self._linhas_runs.clear()
        try:
            runs = armazenamento.listar_runs()
        except Exception as exc:
            runs = []
            self.exibir_info(f"Não foi possível listar as execuções: {exc}", "erro")
        linha_alvo = None
        for run in runs:
            rid = str(run.get("run_id") or "")
            if not rid:
                continue
            linha = self._criar_linha_run(run)
            self._linhas_runs[id(linha)] = rid
            self.lista_runs.add(linha)
            if rid == alvo:
                linha_alvo = linha
        if not runs:
            vazia = Gtk.ListBoxRow()
            vazia.set_selectable(False)
            vazia.set_activatable(False)
            vazia.add(margens(label("Nenhuma execução salva.", dim=True), horizontal=10, vertical=10))
            self.lista_runs.add(vazia)
        self.lista_runs.show_all()
        if linha_alvo is not None:
            self.lista_runs.select_row(linha_alvo)
        self._atualizando_lista = False

    def _criar_linha_run(self, run: dict) -> Gtk.ListBoxRow:
        linha = Gtk.ListBoxRow()
        caixa = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        margens(caixa, horizontal=8, vertical=7)
        rid = str(run.get("run_id") or "")
        snapshot = run.get("snapshot") or {}
        repo_url = str(snapshot.get("repo_url") or "")
        repo = ctl.nome_repositorio(repo_url)
        _, estado = ctl.estado_run(run)

        topo = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        lbl_repo = label(repo, negrito=True, wrap=False)
        lbl_repo.set_ellipsize(Pango.EllipsizeMode.END)
        lbl_repo.set_max_width_chars(22)
        topo.pack_start(lbl_repo, True, True, 0)
        topo.pack_end(label(estado, dim=True, wrap=False), False, False, 0)
        caixa.pack_start(topo, False, False, 0)

        data = ctl.formatar_data_hora(run.get("criado_em"))
        lbl_id = label(f"{rid} · {data}", dim=True, wrap=False)
        lbl_id.set_ellipsize(Pango.EllipsizeMode.END)
        lbl_id.set_max_width_chars(38)
        caixa.pack_start(lbl_id, False, False, 0)
        linha.add(caixa)
        linha.set_tooltip_text(f"{repo_url or repo}\nRun ID: {rid}\nEstado: {estado}")
        return linha

    def _ao_selecionar_linha(self, _lista, linha) -> None:
        if self._atualizando_lista or linha is None:
            return
        alvo = self._linhas_runs.get(id(linha))
        if not alvo:
            return
        self._mostrar_run(alvo, resetar_revisor=True)

    def _mostrar_vazio(self) -> None:
        self.identificador_atual = None
        self.run_id_atual = None
        self.run_atual = {}
        self.gates_atuais = {}
        self.stack_principal.set_visible_child_name("vazio")

    def _mostrar_run(self, identificador: str, *, resetar_revisor: bool | None = None) -> bool:
        try:
            run = armazenamento.carregar_run(identificador)
        except Exception as exc:
            self.exibir_info(f"Não foi possível carregar a execução: {exc}", "erro")
            return False
        rid = str(run.get("run_id") or identificador)
        if resetar_revisor is None:
            resetar_revisor = identificador != self.identificador_atual
        self.identificador_atual = identificador
        self.run_id_atual = rid
        self.run_atual = run
        try:
            gates = normas.avaliar_gates(run)
        except Exception as exc:
            gates = {}
            self.exibir_info(f"Não foi possível avaliar os gates: {exc}", "erro")
        self.gates_atuais = gates

        if resetar_revisor:
            self.entry_revisor.set_text(str((run.get("revisao") or {}).get("revisor") or ""))

        snapshot = run.get("snapshot") or {}
        repo_url = str(snapshot.get("repo_url") or "")
        self.lbl_run_repo.set_text(ctl.nome_repositorio(repo_url))
        self.lbl_run_id.set_text(f"Run {rid} · {repo_url or 'repositório sem URL'}")
        commit = str(snapshot.get("commit") or "")
        tree_hash = str(snapshot.get("tree_hash") or "")
        ref = str(snapshot.get("ref") or "HEAD")
        self.lbl_run_snapshot.set_text(
            f"Ref {ref} · commit {ctl.encurtar(commit, 12) or 'N/A'} · "
            f"tree_hash {ctl.encurtar(tree_hash, 16) or '—'}"
        )
        self.lbl_run_snapshot.set_tooltip_text(f"Commit: {commit or 'N/A'}\nTree Hash: {tree_hash or '—'}")
        analisada = bool((run.get("analise") or {}).get("executada_em"))
        self.btn_analisar.set_label("Reanalisar" if analisada else "Analisar")

        self._reconstruir_gates(gates)
        for pagina in (self.pagina_resumo, self.pagina_achados, self.pagina_revisao, self.pagina_emissao):
            pagina.atualizar(run, gates)
        self.stack_principal.set_visible_child_name("run")
        if self.stack_run.get_visible_child_name() is None:
            self.stack_run.set_visible_child_name("resumo")
        return True

    def _reconstruir_gates(self, gates: dict) -> None:
        limpar_container(self.caixa_gates)
        for gid, info in ctl.gates_ordenados(gates):
            atendido = bool(info.get("atendido"))
            widget = botao(
                gid,
                icone="emblem-ok-symbolic" if atendido else "dialog-warning-symbolic",
                plano=True,
                tooltip=ctl.texto_gate(gid, info),
                ao_clicar=lambda g=gid: self._mostrar_detalhes_gate(g),
            )
            self.caixa_gates.pack_start(widget, False, False, 0)
        self.caixa_gates.show_all()

    def _mostrar_detalhes_gate(self, gid: str) -> None:
        info = self.gates_atuais.get(gid) or {}
        atendido = bool(info.get("atendido"))
        mostrar_detalhes(
            self,
            f"Gate {gid} — {'atendido' if atendido else 'pendente'}",
            ctl.texto_gate(gid, info),
            tipo=Gtk.MessageType.INFO if atendido else Gtk.MessageType.WARNING,
        )

    # -------------------------------------------------------------- revisão
    def texto_revisor(self) -> str:
        return self.entry_revisor.get_text().strip()

    def mostrar_aba(self, nome: str) -> None:
        if self.stack_run.get_child_by_name(nome) is not None:
            self.stack_run.set_visible_child_name(nome)

    def aplicar_revisao(self, **kwargs) -> bool:
        if not self.identificador_atual:
            return False
        tinha_emissao = bool((self.run_atual or {}).get("emissao"))
        dados = dict(kwargs)
        if not dados.get("revisor"):
            dados["revisor"] = self.texto_revisor()
        try:
            revisao.aplicar_revisao(self.identificador_atual, **dados)
        except Exception as exc:
            self.exibir_info(str(exc), "erro")
            return False
        self.recarregar_run()
        if tinha_emissao:
            self.exibir_info(
                "Revisão salva. A emissão anterior foi invalidada e preservada em emissoes_anteriores.",
                "aviso",
            )
        else:
            self.exibir_info("Revisão salva com sucesso.", "sucesso")
        return True

    # -------------------------------------------------------------- ações
    def _analisar(self) -> None:
        if not self.identificador_atual or self._ocupado:
            return
        identificador = self.identificador_atual
        run_id = self.run_id_atual or identificador
        tinha_emissao = bool((self.run_atual or {}).get("emissao"))
        if tinha_emissao and not confirmar(
            self,
            "Reanalisar a execução?",
            "A análise estática será executada novamente. A emissão vigente será invalidada e "
            "preservada em emissoes_anteriores.",
            texto_ok="Reanalisar",
            destrutivo=True,
        ):
            return

        def tarefa():
            return analisar_run(identificador)

        def concluir(run_atualizado) -> None:
            analise = run_atualizado.get("analise") or {}
            self.recarregar_run()
            mensagem = (
                f"Análise concluída para a run {run_id}: "
                f"{len(analise.get('achados') or [])} achado(s), "
                f"{len(analise.get('lacunas') or [])} lacuna(s), "
                f"{len(analise.get('rastreabilidade') or [])} item(ns) de rastreabilidade."
            )
            if tinha_emissao:
                mensagem += " A emissão anterior foi invalidada."
            self.exibir_info(mensagem, "sucesso")

        self.executar_tarefa("Executando análise estática…", tarefa, concluir)

    def _iniciar_snapshot(self, dados: dict) -> None:
        def tarefa():
            funcao = snapshot_mod.snapshot
            resultado = funcao(
                repo=dados["repo"],
                ref=dados["ref"],
                output_dir=Path(dados["output_dir"]) if dados.get("output_dir") else None,
                inventario_only=bool(dados.get("inventario_only")),
                run_id=dados.get("run_id"),
            )
            rid = str(resultado["run_id"])
            if dados.get("output_dir"):
                identificador = str(Path(dados["output_dir"]).expanduser() / "run.json")
            else:
                identificador = rid
            erro_analise = None
            if dados.get("analisar"):
                try:
                    analisar_run(identificador)
                except Exception as exc:  # snapshot permanece criado
                    erro_analise = str(exc)
            return identificador, rid, erro_analise

        def concluir(resultado) -> None:
            identificador, rid, erro_analise = resultado
            self.recarregar_run(identificador)
            if erro_analise:
                self.exibir_info(
                    f"Snapshot criado (run {rid}), mas a análise falhou: {erro_analise}",
                    "aviso",
                )
            else:
                extra = (
                    " Análise estática concluída."
                    if dados.get("analisar")
                    else " Use “Analisar” para executar a análise estática."
                )
                self.exibir_info(f"Snapshot criado com sucesso: run {rid}.{extra}", "sucesso")

        self.executar_tarefa("Criando snapshot…", tarefa, concluir)

    def recarregar_run(self, identificador: str | None = None) -> bool:
        alvo = self.identificador_atual if identificador is None else identificador
        if alvo:
            try:
                armazenamento.carregar_run(alvo)
            except Exception:
                alvo = None
        if not alvo:
            try:
                runs = armazenamento.listar_runs()
            except Exception:
                runs = []
            if runs:
                alvo = str(runs[0].get("run_id") or "")
        if not alvo:
            self._preencher_lista_runs(None)
            self._mostrar_vazio()
            return False
        mudou = alvo != self.identificador_atual
        self._preencher_lista_runs(alvo)
        return self._mostrar_run(alvo, resetar_revisor=mudou)

    def recarregar_run_conhecido(self, run_id: str) -> bool:
        """Recarrega a run pelo ID preservando o identificador atual quando possível."""
        if self.run_id_atual == run_id and self.identificador_atual:
            return self.recarregar_run()
        try:
            identificador = armazenamento.resolver_run(run_id)
        except Exception:
            identificador = run_id
        return self.recarregar_run(identificador)

    def recarregar_tudo(self) -> None:
        if self._ocupado:
            return
        self.recarregar_run()

    def atualizar_apos_chave(self) -> None:
        if self.identificador_atual:
            self.recarregar_run()

    # ------------------------------------------------------------- diálogos
    def abrir_snapshot(self) -> None:
        if self._ocupado:
            return
        DialogoSnapshot(self, self._iniciar_snapshot)

    def abrir_verificacao(
        self,
        caminho: str | None = None,
        run_esperada: str | None = None,
    ) -> None:
        def usar_run() -> str | None:
            if not self.identificador_atual:
                return None
            try:
                return str(
                    servicos.caminho_certificado_da_run(self.identificador_atual, self.run_atual)
                )
            except Exception as exc:
                self.exibir_info(str(exc), "erro")
                return None

        DialogoVerificacao(
            self,
            caminho_inicial=caminho,
            run_esperada=run_esperada,
            run_atual=self.run_id_atual,
            ao_usar_run=usar_run if self.identificador_atual else None,
        )

    def abrir_chaves(self) -> None:
        DialogoChaves(self)

    def abrir_norma(self) -> None:
        DialogoNorma(self)

    # ------------------------------------------------------------ feedback
    def exibir_info(self, mensagem: str, tipo: str = "info") -> None:
        self.info_label.set_text(str(mensagem))
        mapa = {
            "erro": Gtk.MessageType.ERROR,
            "aviso": Gtk.MessageType.WARNING,
            "sucesso": Gtk.MessageType.INFO,
            "info": Gtk.MessageType.INFO,
        }
        self.info_bar.set_message_type(mapa.get(tipo, Gtk.MessageType.INFO))
        self.info_bar.set_revealed(True)

    # ------------------------------------------------------------ tarefas
    def _definir_ocupado(self, ocupado: bool, descricao: str = "") -> None:
        self._ocupado = ocupado
        for botao_widget in self._botoes_cabecalho:
            botao_widget.set_sensitive(not ocupado)
        self.paned.set_sensitive(not ocupado)
        if ocupado:
            self.header.set_subtitle(descricao or "Executando…")
            self.spinner.show()
            self.spinner.start()
        else:
            self.spinner.stop()
            self.spinner.hide()
            self.header.set_subtitle("Pronto")

    def executar_tarefa(self, descricao: str, funcao, ao_concluir=None, ao_erro=None) -> bool:
        if self._ocupado:
            self.exibir_info("Aguarde a operação em andamento terminar.", "aviso")
            return False
        if self._fechada:
            return False
        self._definir_ocupado(True, descricao)
        self.info_bar.set_revealed(False)

        def executar() -> None:
            try:
                resultado = funcao()
            except Exception as exc:  # devolvido à thread principal
                GLib.idle_add(self._finalizar_tarefa, False, None, exc, ao_concluir, ao_erro)
            else:
                GLib.idle_add(self._finalizar_tarefa, True, resultado, None, ao_concluir, ao_erro)

        threading.Thread(target=executar, name="mandos-tarefa", daemon=True).start()
        return True

    def _finalizar_tarefa(self, sucesso, resultado, erro, ao_concluir, ao_erro) -> bool:
        if self._fechada:
            return False
        self._definir_ocupado(False)
        if sucesso:
            if ao_concluir is not None:
                try:
                    ao_concluir(resultado)
                except Exception as exc:
                    self.exibir_info(f"Erro ao atualizar a interface: {exc}", "erro")
        else:
            if ao_erro is not None:
                try:
                    ao_erro(erro)
                except Exception as exc:
                    self.exibir_info(str(exc), "erro")
            else:
                self.exibir_info(str(erro), "erro")
        return False

    # ------------------------------------------------------------ fechamento
    def _ao_tentar_fechar(self, *_args) -> bool:
        if self._ocupado:
            self.exibir_info(
                "Aguarde a operação em andamento terminar antes de fechar a janela.",
                "aviso",
            )
            return True
        self._fechada = True
        return False

    def _ao_destruir(self, *_args) -> None:
        self._fechada = True

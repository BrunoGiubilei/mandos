# SPDX-License-Identifier: MIT
"""Aba de visão geral da run selecionada."""

from __future__ import annotations

import json

from .._gtk import Gtk
from .. import controladores as ctl
from ..widgets import (
    cabecalho,
    frame,
    label,
    limpar_container,
    margens,
    separador,
    titulo,
)


class TelaResumo(Gtk.ScrolledWindow):
    def __init__(self, janela) -> None:
        super().__init__()
        self.janela = janela
        self.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.conteudo = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        margens(self.conteudo, horizontal=18, vertical=14)
        self.add(self.conteudo)

    def atualizar(self, run: dict, gates: dict) -> None:
        limpar_container(self.conteudo)
        resumo = ctl.resumo_run(run, gates)
        self.conteudo.pack_start(titulo(f"Execução {resumo['run_id']}"), False, False, 0)

        if not resumo["analisada_em"]:
            aviso = label(
                "A análise estática ainda não foi executada. Use o botão “Analisar” no topo "
                "da execução para gerar achados, lacunas e rastreabilidade.",
                dim=True,
            )
            self.conteudo.pack_start(frame("Próximo passo", margens(aviso, horizontal=10, vertical=10)), False, False, 0)

        dados = Gtk.Grid(column_spacing=18, row_spacing=8)
        dados.set_hexpand(True)
        linhas = [
            ("Repositório", resumo["repo_url"] or "—"),
            ("Run ID", resumo["run_id"] or "—"),
            ("Ref", resumo["ref"] or "—"),
            ("Commit", resumo["commit"] or "N/A"),
            ("Tree Hash (SHA-256)", resumo["tree_hash"] or "—"),
            ("Diretório do snapshot", resumo["snapshot_dir"] or "—"),
            ("Criado em", ctl.formatar_data_hora(resumo["criado_em"])),
            ("Análise executada em", ctl.formatar_data_hora(resumo["analisada_em"])),
            ("Norma", resumo["norma_versao"] or "—"),
        ]
        for i, (rotulo, valor) in enumerate(linhas):
            dados.attach(label(rotulo, negrito=True, wrap=False), 0, i, 1, 1)
            dados.attach(label(str(valor), selecionavel=True), 1, i, 1, 1)
        self._secao("Identificação e snapshot", dados)

        self._secao("Inventário e análise", self._grid_inventario(resumo))
        self._secao("Artefatos e revisão", self._grid_artefatos(run, resumo))
        self._secao("Lacunas", self._lista_lacunas(run))
        self._secao("Histórico", self._lista_historico(run))
        self.conteudo.show_all()

    def _secao(self, nome: str, filho: Gtk.Widget) -> None:
        self.conteudo.pack_start(separador(), False, False, 0)
        self.conteudo.pack_start(cabecalho(nome), False, False, 0)
        self.conteudo.pack_start(filho, False, False, 0)

    def _grid_inventario(self, resumo: dict) -> Gtk.Widget:
        grid = Gtk.Grid(column_spacing=18, row_spacing=8)
        linhas = [
            ("Arquivos inventariados", str(resumo["total_arquivos"])),
            ("Linguagens", ", ".join(resumo["linguagens"]) or "nenhuma"),
            ("Dependências detectadas", str(resumo["total_dependencias"])),
            ("Achados estáticos", str(resumo["total_achados"])),
            ("Lacunas", str(resumo["total_lacunas"])),
            ("Itens de rastreabilidade", str(resumo["total_rastreabilidade"])),
        ]
        for i, (rotulo, valor) in enumerate(linhas):
            grid.attach(label(rotulo, negrito=True, wrap=False), 0, i, 1, 1)
            grid.attach(label(valor, selecionavel=True), 1, i, 1, 1)
        return grid

    def _grid_artefatos(self, run: dict, resumo: dict) -> Gtk.Widget:
        caixa = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        art = resumo["artefatos"]
        grid = Gtk.Grid(column_spacing=18, row_spacing=8)
        linhas = [
            ("Requisitos", str(art.get("requisitos", 0))),
            ("ADRs", str(art.get("adrs", 0))),
            ("Prompts", str(art.get("prompts", 0))),
            ("Documentos", str(art.get("documentos", 0))),
            ("Decisões registradas", str(resumo["total_decisoes"])),
            ("Registros manuais", str(resumo["total_registros"])),
            ("Pessoa revisora", resumo["revisor"] or "—"),
        ]
        for i, (rotulo, valor) in enumerate(linhas):
            grid.attach(label(rotulo, negrito=True, wrap=False), 0, i, 1, 1)
            grid.attach(label(valor, selecionavel=True), 1, i, 1, 1)
        caixa.pack_start(grid, False, False, 0)

        artefatos = (run.get("analise") or {}).get("artefatos") or {}
        for chave, nome in (("requisitos", "Requisitos"), ("adrs", "ADRs"), ("prompts", "Prompts")):
            itens = list(artefatos.get(chave) or [])
            if itens:
                caixa.pack_start(
                    label(f"{nome}: " + ", ".join(str(i) for i in itens), dim=True, selecionavel=True),
                    False,
                    False,
                    0,
                )
        return caixa

    def _lista_lacunas(self, run: dict) -> Gtk.Widget:
        lacunas = [l for l in ((run.get("analise") or {}).get("lacunas") or []) if isinstance(l, dict)]
        caixa = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        if not lacunas:
            caixa.pack_start(label("Nenhuma lacuna registrada pela análise.", dim=True), False, False, 0)
            return caixa
        limite = 50
        for lacuna in lacunas[:limite]:
            detalhes = f"{lacuna.get('id', '?')} · {lacuna.get('tipo', 'lacuna')} · severidade {lacuna.get('severidade', '?')}"
            caixa.pack_start(label(detalhes, negrito=True), False, False, 0)
            caixa.pack_start(label(str(lacuna.get("descricao") or ""), selecionavel=True), False, False, 0)
            evidencias = lacuna.get("evidencias") or []
            if evidencias:
                caixa.pack_start(
                    label("Evidências: " + "; ".join(str(e) for e in evidencias), dim=True, selecionavel=True),
                    False,
                    False,
                    0,
                )
        if len(lacunas) > limite:
            caixa.pack_start(label(f"Mostrando {limite} de {len(lacunas)} lacunas.", dim=True), False, False, 0)
        return caixa

    def _lista_historico(self, run: dict) -> Gtk.Widget:
        eventos = [e for e in (run.get("historico") or []) if isinstance(e, dict)]
        caixa = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        if not eventos:
            caixa.pack_start(label("Nenhum evento registrado.", dim=True), False, False, 0)
            return caixa
        for evento in reversed(eventos):
            linha = f"{ctl.formatar_data_hora(evento.get('em'))} · {evento.get('tipo', 'evento')}"
            caixa.pack_start(label(linha, negrito=True), False, False, 0)
            detalhes = evento.get("detalhes") or {}
            if detalhes:
                texto = json.dumps(detalhes, ensure_ascii=False, sort_keys=True)
                caixa.pack_start(label(texto, dim=True, selecionavel=True), False, False, 0)
        return caixa

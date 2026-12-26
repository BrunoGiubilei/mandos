# SPDX-License-Identifier: MIT
"""Aba de emissão do certificado assinado da run selecionada."""

from __future__ import annotations

from pathlib import Path

from .._gtk import Gtk
from ... import armazenamento, chaves, servicos
from .. import controladores as ctl
from ..widgets import (
    botao,
    confirmar,
    entry,
    escolher_arquivo,
    frame,
    label,
    margens,
    separador,
)


class TelaEmissao(Gtk.ScrolledWindow):
    def __init__(self, janela) -> None:
        super().__init__()
        self.janela = janela
        self.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.run: dict = {}
        self.gates: dict = {}
        self._run_id = ""

        self.conteudo = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        margens(self.conteudo, horizontal=18, vertical=14)
        self.add(self.conteudo)

        self._construir_pendencias()
        self._construir_existente()
        self._construir_formulario()

    # ---------------------------------------------------------------- blocos
    def _construir_pendencias(self) -> None:
        self.lbl_pendencias = label("", selecionavel=True)
        caixa = margens(self.lbl_pendencias, horizontal=12, vertical=10)
        self.frame_pendencias = frame("Pendências para emissão", caixa)
        self.conteudo.pack_start(self.frame_pendencias, False, False, 0)

    def _construir_existente(self) -> None:
        caixa = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.lbl_existente_resumo = label("", dim=True)
        caixa.pack_start(self.lbl_existente_resumo, False, False, 0)
        self.grid_existente = Gtk.Grid(column_spacing=16, row_spacing=6)
        self._labels_existente: dict[str, Gtk.Label] = {}
        campos = [
            ("emitido_em", "Emitido em"),
            ("emissor", "Emissor"),
            ("revisor", "Pessoa revisora"),
            ("norma_versao", "Norma"),
            ("ferramenta_versao", "Ferramenta"),
            ("fingerprint", "Fingerprint"),
            ("caminho_json", "Certificado JSON"),
            ("caminho_pdf", "Certificado PDF"),
        ]
        for i, (chave, rotulo) in enumerate(campos):
            self.grid_existente.attach(label(rotulo, negrito=True, wrap=False), 0, i, 1, 1)
            valor = label("—", selecionavel=True, max_largura=70)
            self._labels_existente[chave] = valor
            self.grid_existente.attach(valor, 1, i, 1, 1)
        caixa.pack_start(self.grid_existente, False, False, 0)
        linha = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        linha.pack_end(
            botao(
                "Verificar certificado",
                icone="emblem-ok-symbolic",
                ao_clicar=self._verificar_existente,
            ),
            False,
            False,
            0,
        )
        caixa.pack_start(linha, False, False, 0)
        self.frame_existente = frame(
            "Certificado emitido", margens(caixa, horizontal=12, vertical=10)
        )
        self.conteudo.pack_start(self.frame_existente, False, False, 0)

    def _construir_formulario(self) -> None:
        caixa = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        caixa.pack_start(
            label(
                "O certificado é uma autodeclaração verificável da equipe: a análise é estática e "
                "não garante ausência de defeitos. A assinatura Ed25519 é feita com a chave local.",
                dim=True,
            ),
            False,
            False,
            0,
        )

        grid = Gtk.Grid(column_spacing=12, row_spacing=10)
        grid.set_hexpand(True)
        linha = 0

        grid.attach(label("Emissor", negrito=True, wrap=False), 0, linha, 1, 1)
        self.entry_emissor = entry(placeholder="Pessoa ou equipe emissora", largura=42)
        self.entry_emissor.set_hexpand(True)
        grid.attach(self.entry_emissor, 1, linha, 1, 1)
        linha += 1

        grid.attach(label("Norma", negrito=True, wrap=False), 0, linha, 1, 1)
        self.lbl_norma = label("", selecionavel=True)
        grid.attach(self.lbl_norma, 1, linha, 1, 1)
        linha += 1

        grid.attach(label("Chave local", negrito=True, wrap=False), 0, linha, 1, 1)
        caixa_chave = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.lbl_chave = label("", dim=True)
        self.lbl_chave.set_hexpand(True)
        caixa_chave.pack_start(self.lbl_chave, True, True, 0)
        caixa_chave.pack_end(
            botao("Gerenciar chaves", ao_clicar=lambda: self.janela.abrir_chaves()),
            False,
            False,
            0,
        )
        grid.attach(caixa_chave, 1, linha, 1, 1)
        linha += 1

        grid.attach(label("Chave privada alternativa", negrito=True, wrap=False), 0, linha, 1, 1)
        caixa_alt = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.entry_chave = entry(placeholder="Opcional: caminho de privada.pem")
        self.entry_chave.set_hexpand(True)
        caixa_alt.pack_start(self.entry_chave, True, True, 0)
        caixa_alt.pack_start(
            botao("Escolher…", ao_clicar=self._escolher_chave), False, False, 0
        )
        grid.attach(caixa_alt, 1, linha, 1, 1)
        linha += 1

        grid.attach(label("Saída JSON", negrito=True, wrap=False), 0, linha, 1, 1)
        caixa_saida = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.entry_saida = entry(placeholder="Padrão: certificado-mandos.json na pasta da run")
        self.entry_saida.set_hexpand(True)
        caixa_saida.pack_start(self.entry_saida, True, True, 0)
        caixa_saida.pack_start(
            botao("Escolher…", ao_clicar=self._escolher_saida), False, False, 0
        )
        grid.attach(caixa_saida, 1, linha, 1, 1)
        linha += 1

        grid.attach(label("PDF legível", negrito=True, wrap=False), 0, linha, 1, 1)
        caixa_pdf = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.check_pdf = Gtk.CheckButton(label="Gerar PDF")
        self.check_pdf.connect("toggled", lambda _c: self._alternar_pdf())
        caixa_pdf.pack_start(self.check_pdf, False, False, 0)
        self.entry_pdf = entry(placeholder="Padrão: ao lado do JSON", sensivel=False)
        self.entry_pdf.set_hexpand(True)
        caixa_pdf.pack_start(self.entry_pdf, True, True, 0)
        self.botao_pdf = botao("Escolher…", ao_clicar=self._escolher_pdf, sensivel=False)
        caixa_pdf.pack_start(self.botao_pdf, False, False, 0)
        grid.attach(caixa_pdf, 1, linha, 1, 1)
        linha += 1

        caixa.pack_start(grid, False, False, 0)

        self.lbl_caminhos = label("", dim=True, selecionavel=True)
        caixa.pack_start(self.lbl_caminhos, False, False, 0)

        self.lbl_erro = label("")
        self.lbl_erro.get_style_context().add_class("error")
        self.lbl_erro.set_no_show_all(True)
        caixa.pack_start(self.lbl_erro, False, False, 0)

        separador_widget = separador()
        caixa.pack_start(separador_widget, False, False, 0)
        linha_botao = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.lbl_aviso_emissao = label(
            "Se já houver uma emissão, ela será preservada em emissoes_anteriores.",
            dim=True,
        )
        linha_botao.pack_start(self.lbl_aviso_emissao, True, True, 0)
        self.botao_emitir = botao(
            "Emitir certificado",
            icone="document-save-symbolic",
            sugerido=True,
            ao_clicar=self._emitir,
        )
        linha_botao.pack_end(self.botao_emitir, False, False, 0)
        caixa.pack_start(linha_botao, False, False, 0)

        self.conteudo.pack_start(
            frame("Emissão", margens(caixa, horizontal=12, vertical=12)), False, False, 0
        )

    # ---------------------------------------------------------------- dados
    def atualizar(self, run: dict, gates: dict) -> None:
        self.run = run
        self.gates = gates
        rid = str(run.get("run_id") or "")
        mudou = rid != self._run_id
        if mudou:
            self._run_id = rid
            self.lbl_erro.hide()
            emissao = run.get("emissao") or {}
            self.entry_emissor.set_text(str(emissao.get("emissor") or "equipe"))
            self.entry_chave.set_text("")
            self.entry_saida.set_text("")
            self.check_pdf.set_active(False)
            self.entry_pdf.set_text("")
            self._alternar_pdf()

        self.lbl_norma.set_text(str(run.get("norma_versao") or "—"))
        pendencias = ctl.pendencias_para_emissao(run, gates)
        if pendencias:
            self.lbl_pendencias.set_text(
                "A emissão está bloqueada enquanto os gates obrigatórios não forem atendidos:\n"
                + "\n".join(f"• {p}" for p in pendencias)
            )
            self.frame_pendencias.show_all()
            self.botao_emitir.set_sensitive(False)
            self.lbl_caminhos.set_text("")
        else:
            self.frame_pendencias.hide()
            self.botao_emitir.set_sensitive(True)
            self.lbl_caminhos.set_text(self._caminhos_padrao())

        self._atualizar_existente(run)
        self._atualizar_chave()

    def _caminhos_padrao(self) -> str:
        if not self._run_id:
            return ""
        try:
            pasta = armazenamento.caminho_run(self._run_id).parent
        except Exception:
            return ""
        return f"Destinos padrão: {pasta / 'certificado-mandos.json'}" + (
            f" e {pasta / 'certificado-mandos.pdf'}"
        )

    def _atualizar_existente(self, run: dict) -> None:
        emissao = run.get("emissao") or {}
        if not emissao:
            self.frame_existente.hide()
            return
        self.lbl_existente_resumo.set_text(
            "Esta run possui um certificado emitido. Uma nova emissão preserva o registro "
            "anterior no histórico da run."
        )
        for chave, widget in self._labels_existente.items():
            valor = emissao.get(chave, "")
            if chave == "emitido_em":
                valor = ctl.formatar_data_hora(valor)
            widget.set_text(str(valor or "—"))
        self.frame_existente.show_all()

    def _atualizar_chave(self) -> None:
        try:
            chave_listada = chaves.listar_chaves()
        except Exception:
            chave_listada = []
        padrao = armazenamento.chave_privada_padrao()
        info = next(
            (i for i in chave_listada if Path(i.get("caminho_privada", "")) == padrao),
            chave_listada[0] if chave_listada else None,
        )
        if info:
            fp = info.get("fingerprint") or "fingerprint indeterminado"
            self.lbl_chave.set_text(f"{info.get('caminho_privada')} · {fp}")
        else:
            self.lbl_chave.set_text(
                f"Nenhuma chave local em {padrao}. Gere uma chave explicitamente antes de emitir."
            )

    # ---------------------------------------------------------------- ações
    def _alternar_pdf(self) -> None:
        ativo = self.check_pdf.get_active()
        self.entry_pdf.set_sensitive(ativo)
        self.botao_pdf.set_sensitive(ativo)

    def _escolher_chave(self) -> None:
        caminho = escolher_arquivo(
            self.janela,
            "Selecionar chave privada Ed25519",
            filtros=[("Chaves PEM", ["*.pem"]), ("Todos os arquivos", ["*"])],
        )
        if caminho:
            self.entry_chave.set_text(caminho)

    def _pasta_run(self) -> str | None:
        try:
            return str(armazenamento.caminho_run(self._run_id).parent)
        except Exception:
            return None

    def _escolher_saida(self) -> None:
        nome = Path(self.entry_saida.get_text().strip()).name if self.entry_saida.get_text().strip() else "certificado-mandos.json"
        caminho = escolher_arquivo(
            self.janela,
            "Salvar certificado JSON",
            salvar=True,
            nome_inicial=nome,
            pasta_inicial=self._pasta_run(),
            filtros=[("Certificado JSON", ["*.json"]), ("Todos os arquivos", ["*"])],
        )
        if caminho:
            self.entry_saida.set_text(caminho)

    def _escolher_pdf(self) -> None:
        nome = Path(self.entry_pdf.get_text().strip()).name if self.entry_pdf.get_text().strip() else "certificado-mandos.pdf"
        caminho = escolher_arquivo(
            self.janela,
            "Salvar certificado PDF",
            salvar=True,
            nome_inicial=nome,
            pasta_inicial=self._pasta_run(),
            filtros=[("Documento PDF", ["*.pdf"]), ("Todos os arquivos", ["*"])],
        )
        if caminho:
            self.entry_pdf.set_text(caminho)

    def _verificar_existente(self) -> None:
        run = self.run
        caminho = ""
        if run:
            try:
                caminho = str(servicos.caminho_certificado_da_run(self._run_id, run))
            except Exception:
                caminho = str((run.get("emissao") or {}).get("caminho_json") or "")
        self.janela.abrir_verificacao(caminho or None, self._run_id)

    def _emitir(self) -> None:
        self.lbl_erro.hide()
        try:
            emissor = ctl.validar_emissao(self.entry_emissor.get_text())
        except ValueError as exc:
            self.lbl_erro.set_text(str(exc))
            self.lbl_erro.show()
            return
        if not self._run_id:
            return
        run_id = self._run_id
        tem_emissao = bool((self.run or {}).get("emissao"))
        if tem_emissao and not confirmar(
            self.janela,
            "Emitir novamente?",
            "Já existe um certificado emitido para esta run. O registro da emissão atual será "
            "preservado em emissoes_anteriores e substituído pelo novo certificado.",
            texto_ok="Emitir novamente",
        ):
            return
        output = self.entry_saida.get_text().strip() or None
        if self.check_pdf.get_active():
            pdf = self.entry_pdf.get_text().strip() or ""
        else:
            pdf = None
        chave = self.entry_chave.get_text().strip() or None

        def tarefa():
            return servicos.emitir_run(
                run_id,
                emissor=emissor,
                output=output,
                pdf=pdf,
                chave=chave,
            )

        def concluir(resultado) -> None:
            cert, destino, pdf_final = resultado
            mensagem = f"Certificado emitido para a run {cert.run_id}. JSON: {destino}"
            if pdf_final:
                mensagem += f" · PDF: {pdf_final}"
            self.janela.recarregar_run_conhecido(run_id)
            self.janela.exibir_info(mensagem, "sucesso")

        self.janela.executar_tarefa("Emitindo certificado…", tarefa, concluir)

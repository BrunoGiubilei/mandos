# SPDX-License-Identifier: MIT
"""Diálogos GTK 3 do Mandos: snapshot, verificação, chaves e norma."""

from __future__ import annotations

from typing import Callable

from ._gtk import Gdk, Gtk
from . import controladores as ctl
from .widgets import (
    botao,
    confirmar,
    criar_combo,
    entry,
    escolher_arquivo,
    frame,
    label,
    limpar_container,
    margens,
    selecionar_combo,
    separador,
    valor_combo,
)
from .. import armazenamento, chaves, core, normas, servicos


class DialogoBase(Gtk.Dialog):
    def __init__(self, pai: Gtk.Window, titulo_dialogo: str, *, largura: int = 640, altura: int = 0) -> None:
        super().__init__(title=titulo_dialogo, transient_for=pai, modal=True)
        self.set_destroy_with_parent(True)
        self.set_default_size(largura, altura)
        self._vivo = True
        self.connect("destroy", self._marcar_fechado)
        self.connect("key-press-event", self._ao_tecla)

        self.conteudo = self.get_content_area()
        self.conteudo.set_spacing(10)
        margens(self.conteudo, horizontal=14, vertical=12)

        self.acoes = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.acoes.set_halign(Gtk.Align.END)
        self.acoes.set_margin_top(4)
        self.conteudo.pack_end(self.acoes, False, False, 0)

    def _marcar_fechado(self, *_args) -> None:
        self._vivo = False

    def _ao_tecla(self, _widget, evento) -> bool:
        if evento.keyval == Gdk.KEY_Escape:
            self.destroy()
            return True
        return False

    def adicionar_acao(
        self,
        texto: str,
        callback: Callable,
        *,
        sugerido: bool = False,
        destrutivo: bool = False,
        icone: str | None = None,
    ) -> Gtk.Button:
        botao_widget = botao(
            texto,
            icone=icone,
            sugerido=sugerido,
            destrutivo=destrutivo,
            ao_clicar=callback,
        )
        self.acoes.pack_start(botao_widget, False, False, 0)
        return botao_widget

    def mostrar(self) -> None:
        self.show_all()
        self.present()


class DialogoSnapshot(DialogoBase):
    def __init__(self, pai: Gtk.Window, ao_criar: Callable[[dict], None]) -> None:
        super().__init__(pai, "Novo snapshot", largura=680)
        self.ao_criar = ao_criar

        self.conteudo.pack_start(
            label(
                "Crie um snapshot reproduzível de um repositório Git local ou remoto. "
                "Nenhum hook ou script do repositório é executado.",
                dim=True,
            ),
            False,
            False,
            0,
        )

        grid = Gtk.Grid(column_spacing=10, row_spacing=10)
        grid.set_hexpand(True)
        linha = 0

        grid.attach(label("Repositório", negrito=True, wrap=False), 0, linha, 1, 1)
        caixa_repo = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.entry_repo = entry(
            placeholder="Caminho absoluto local ou URL Git (ex.: git@github.com:org/repo.git)",
            largura=44,
        )
        self.entry_repo.set_hexpand(True)
        self.entry_repo.set_activates_default(True)
        caixa_repo.pack_start(self.entry_repo, True, True, 0)
        caixa_repo.pack_start(
            botao("Escolher pasta…", ao_clicar=self._escolher_repo), False, False, 0
        )
        grid.attach(caixa_repo, 1, linha, 1, 1)
        linha += 1

        grid.attach(label("Ref", negrito=True, wrap=False), 0, linha, 1, 1)
        self.entry_ref = entry(placeholder="Opcional: branch, tag ou hash (padrão: HEAD)", largura=44)
        grid.attach(self.entry_ref, 1, linha, 1, 1)
        linha += 1

        grid.attach(label("Run ID", negrito=True, wrap=False), 0, linha, 1, 1)
        self.entry_run_id = entry(placeholder="Opcional: gerado automaticamente se vazio", largura=44)
        grid.attach(self.entry_run_id, 1, linha, 1, 1)
        linha += 1

        grid.attach(label("Diretório de saída", negrito=True, wrap=False), 0, linha, 1, 1)
        caixa_saida = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.entry_output = entry(
            placeholder="Opcional: padrão XDG em ~/.local/share/mandos/runs/<run_id>",
            largura=44,
        )
        self.entry_output.set_hexpand(True)
        caixa_saida.pack_start(self.entry_output, True, True, 0)
        caixa_saida.pack_start(
            botao("Escolher pasta…", ao_clicar=self._escolher_saida), False, False, 0
        )
        grid.attach(caixa_saida, 1, linha, 1, 1)
        linha += 1
        self.conteudo.pack_start(grid, False, False, 0)

        self.check_inventario = Gtk.CheckButton(
            label="Apenas inventário (caminho local; não copia o repositório para a run)"
        )
        self.conteudo.pack_start(self.check_inventario, False, False, 0)
        self.check_analise = Gtk.CheckButton(label="Executar análise estática ao concluir")
        self.check_analise.set_active(True)
        self.conteudo.pack_start(self.check_analise, False, False, 0)

        self.conteudo.pack_start(
            label(
                "Repositórios remotos usam o git e as credenciais já configuradas na máquina. "
                "Para caminhos locais, informe um caminho absoluto existente.",
                dim=True,
            ),
            False,
            False,
            0,
        )

        self.lbl_erro = label("")
        self.lbl_erro.get_style_context().add_class("error")
        self.lbl_erro.set_no_show_all(True)
        self.conteudo.pack_start(self.lbl_erro, False, False, 0)

        self.adicionar_acao("Cancelar", self.destroy)
        self.botao_criar = self.adicionar_acao(
            "Criar snapshot", self._criar, sugerido=True, icone="document-new-symbolic"
        )
        self.mostrar()

    def _escolher_repo(self) -> None:
        caminho = escolher_arquivo(self, "Selecionar repositório local", pasta=True)
        if caminho:
            self.entry_repo.set_text(caminho)

    def _escolher_saida(self) -> None:
        caminho = escolher_arquivo(self, "Selecionar diretório da run", pasta=True)
        if caminho:
            self.entry_output.set_text(caminho)

    def _criar(self) -> None:
        self.lbl_erro.hide()
        repo = self.entry_repo.get_text().strip()
        if not repo:
            self.lbl_erro.set_text("Informe o caminho local ou a URL do repositório.")
            self.lbl_erro.show()
            return
        run_id = self.entry_run_id.get_text().strip() or None
        dados = {
            "repo": repo,
            "ref": self.entry_ref.get_text().strip() or None,
            "run_id": run_id,
            "output_dir": self.entry_output.get_text().strip() or None,
            "inventario_only": bool(self.check_inventario.get_active()),
            "analisar": bool(self.check_analise.get_active()),
        }
        self.destroy()
        self.ao_criar(dados)


class DialogoVerificacao(DialogoBase):
    def __init__(
        self,
        pai: Gtk.Window,
        *,
        caminho_inicial: str | None = None,
        run_esperada: str | None = None,
        run_atual: str | None = None,
        ao_usar_run: Callable[[], str | None] | None = None,
    ) -> None:
        super().__init__(pai, "Verificar certificado", largura=680)
        self.pai_janela = pai
        self.ao_usar_run = ao_usar_run
        self._run_atual = run_atual

        self.conteudo.pack_start(
            label(
                "A verificação confere o JSON canônico, a assinatura Ed25519, o esquema, os gates "
                "e a norma embarcada. A chave pública embutida no certificado é usada por padrão.",
                dim=True,
            ),
            False,
            False,
            0,
        )

        self.caixa_form = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        grid = Gtk.Grid(column_spacing=10, row_spacing=10)
        grid.set_hexpand(True)
        linha = 0

        grid.attach(label("Certificado JSON", negrito=True, wrap=False), 0, linha, 1, 1)
        caixa_cert = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.entry_certificado = entry(placeholder="Caminho de certificado-mandos.json", largura=44)
        self.entry_certificado.set_hexpand(True)
        if caminho_inicial:
            self.entry_certificado.set_text(caminho_inicial)
        caixa_cert.pack_start(self.entry_certificado, True, True, 0)
        caixa_cert.pack_start(
            botao("Escolher…", ao_clicar=self._escolher_certificado), False, False, 0
        )
        grid.attach(caixa_cert, 1, linha, 1, 1)
        linha += 1

        if run_atual and ao_usar_run is not None:
            caixa_run = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
            caixa_run.pack_start(
                botao(
                    f"Usar certificado da run selecionada ({run_atual})",
                    ao_clicar=self._usar_certificado_da_run,
                ),
                False,
                False,
                0,
            )
            grid.attach(caixa_run, 1, linha, 1, 1)
            linha += 1

        grid.attach(label("Chave pública", negrito=True, wrap=False), 0, linha, 1, 1)
        caixa_chave = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.entry_chave = entry(placeholder="Opcional: publica.pem", largura=44)
        self.entry_chave.set_hexpand(True)
        caixa_chave.pack_start(self.entry_chave, True, True, 0)
        caixa_chave.pack_start(
            botao("Escolher…", ao_clicar=self._escolher_chave), False, False, 0
        )
        grid.attach(caixa_chave, 1, linha, 1, 1)
        linha += 1

        grid.attach(label("Run esperada", negrito=True, wrap=False), 0, linha, 1, 1)
        self.entry_run = entry(placeholder="Opcional: verifica se o certificado pertence à run", largura=44)
        if run_esperada:
            self.entry_run.set_text(run_esperada)
        grid.attach(self.entry_run, 1, linha, 1, 1)
        self.caixa_form.pack_start(grid, False, False, 0)

        self.lbl_erro = label("")
        self.lbl_erro.get_style_context().add_class("error")
        self.lbl_erro.set_no_show_all(True)
        self.caixa_form.pack_start(self.lbl_erro, False, False, 0)
        self.conteudo.pack_start(self.caixa_form, False, False, 0)

        self.caixa_resultado = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.conteudo.pack_start(self.caixa_resultado, False, False, 0)

        self.adicionar_acao("Fechar", self.destroy)
        self.botao_verificar = self.adicionar_acao(
            "Verificar", self._verificar, sugerido=True, icone="emblem-ok-symbolic"
        )
        self.mostrar()
        self.caixa_resultado.hide()

    def _escolher_certificado(self) -> None:
        caminho = escolher_arquivo(
            self,
            "Selecionar certificado JSON",
            filtros=[("Certificado JSON", ["*.json"]), ("Todos os arquivos", ["*"])],
        )
        if caminho:
            self.entry_certificado.set_text(caminho)

    def _escolher_chave(self) -> None:
        caminho = escolher_arquivo(
            self,
            "Selecionar chave pública Ed25519",
            filtros=[("Chaves PEM", ["*.pem"]), ("Todos os arquivos", ["*"])],
        )
        if caminho:
            self.entry_chave.set_text(caminho)

    def _usar_certificado_da_run(self) -> None:
        if self.ao_usar_run is None:
            return
        caminho = self.ao_usar_run()
        if caminho:
            self.entry_certificado.set_text(caminho)
            if not self.entry_run.get_text().strip() and self._run_atual:
                self.entry_run.set_text(self._run_atual)

    def _verificar(self) -> None:
        self.lbl_erro.hide()
        caminho = self.entry_certificado.get_text().strip()
        if not caminho:
            self.lbl_erro.set_text("Informe o caminho do certificado JSON.")
            self.lbl_erro.show()
            return
        chave = self.entry_chave.get_text().strip() or None
        esperado = self.entry_run.get_text().strip() or None
        self.caixa_form.set_sensitive(False)
        self.botao_verificar.set_sensitive(False)
        self.caixa_resultado.hide()

        def tarefa():
            return core.verificar_certificado_json(
                caminho,
                chave_publica_path=chave,
                run_id_esperado=esperado,
            )

        def concluir(resultado) -> None:
            if not self._vivo:
                return
            self.caixa_form.set_sensitive(True)
            self.botao_verificar.set_sensitive(True)
            self._mostrar_resultado(resultado)

        def erro(exc: Exception) -> None:
            if not self._vivo:
                return
            self.caixa_form.set_sensitive(True)
            self.botao_verificar.set_sensitive(True)
            self.lbl_erro.set_text(str(exc))
            self.lbl_erro.show()

        if not self.pai_janela.executar_tarefa("Verificando certificado…", tarefa, concluir, erro):
            self.caixa_form.set_sensitive(True)
            self.botao_verificar.set_sensitive(True)

    def _mostrar_resultado(self, resultado: dict) -> None:
        limpar_container(self.caixa_resultado)
        valido = bool(resultado.get("ok"))
        status = str(resultado.get("status") or ("valido" if valido else "erro"))
        topo = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        imagem = Gtk.Image.new_from_icon_name(
            "emblem-ok-symbolic" if valido else "dialog-error-symbolic",
            Gtk.IconSize.DND if hasattr(Gtk.IconSize, "DND") else Gtk.IconSize.LARGE_TOOLBAR,
        )
        topo.pack_start(imagem, False, False, 0)
        titulo_txt = "Certificado válido" if valido else f"Certificado inválido ({status})"
        titulo_lbl = label(titulo_txt, negrito=True)
        titulo_lbl.get_style_context().add_class("heading")
        topo.pack_start(titulo_lbl, False, False, 0)
        self.caixa_resultado.pack_start(topo, False, False, 0)

        detalhe = label(ctl.texto_verificacao(resultado), selecionavel=True, max_largura=78)
        caixa_detalhe = margens(detalhe, horizontal=10, vertical=8)
        self.caixa_resultado.pack_start(frame("Resultado", caixa_detalhe), False, False, 0)
        self.caixa_resultado.show_all()


class DialogoChaves(DialogoBase):
    def __init__(self, pai: Gtk.Window) -> None:
        super().__init__(pai, "Chaves Ed25519 locais", largura=700)

        self.conteudo.pack_start(
            label(
                "As chaves ficam no diretório de configuração XDG do Mandos. A chave privada é "
                "gravada com permissão 0600 e não pode ser recuperada se for perdida. A geração "
                "é sempre explícita e não acontece automaticamente durante a emissão.",
                dim=True,
            ),
            False,
            False,
            0,
        )
        self.lbl_dir = label(str(armazenamento.chaves_dir()), dim=True, selecionavel=True)
        self.conteudo.pack_start(self.lbl_dir, False, False, 0)
        self.caixa_lista = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.conteudo.pack_start(self.caixa_lista, False, False, 0)

        self.lbl_erro = label("")
        self.lbl_erro.get_style_context().add_class("error")
        self.lbl_erro.set_no_show_all(True)
        self.conteudo.pack_start(self.lbl_erro, False, False, 0)

        self.conteudo.pack_start(separador(), False, False, 0)
        self.conteudo.pack_start(
            label(
                "Sobrescrever uma chave existente é uma ação destrutiva: certificados já emitidos "
                "continuam verificáveis pela chave pública embutida, mas a chave privada antiga "
                "não poderá mais assinar em nome dela.",
                dim=True,
            ),
            False,
            False,
            0,
        )
        self.adicionar_acao("Fechar", self.destroy)
        self.botao_gerar = self.adicionar_acao(
            "Gerar novo par Ed25519",
            self._gerar,
            icone="document-new-symbolic",
        )
        self.mostrar()
        self._atualizar_lista()

    def _atualizar_lista(self) -> None:
        limpar_container(self.caixa_lista)
        try:
            lista = chaves.listar_chaves()
        except Exception as exc:
            self._mostrar_erro(str(exc))
            return
        if not lista:
            self.caixa_lista.pack_start(
                label(
                    "Nenhuma chave encontrada. Gere um par Ed25519 para poder emitir certificados.",
                    dim=True,
                ),
                False,
                False,
                0,
            )
        else:
            for info in lista:
                caixa = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
                caixa.pack_start(label(f"Chave privada: {info.get('caminho_privada') or '—'}", negrito=True, selecionavel=True), False, False, 0)
                caixa.pack_start(label(f"Chave pública: {info.get('caminho_publica') or 'ausente'}", selecionavel=True), False, False, 0)
                caixa.pack_start(label(f"Fingerprint: {info.get('fingerprint') or 'indeterminado'}", dim=True, selecionavel=True), False, False, 0)
                self.caixa_lista.pack_start(
                    frame(None, margens(caixa, horizontal=10, vertical=8)), False, False, 0
                )
        self.caixa_lista.show_all()

    def _mostrar_erro(self, mensagem: str) -> None:
        self.lbl_erro.set_text(mensagem)
        self.lbl_erro.show()

    def _gerar(self) -> None:
        self.lbl_erro.hide()
        existentes = chaves.listar_chaves()
        if existentes:
            pergunta = (
                "Já existe pelo menos uma chave local. Deseja realmente sobrescrever a chave "
                "privada padrão? A chave privada antiga será perdida."
            )
            texto_ok = "Sobrescrever chave"
            destrutivo = True
        else:
            pergunta = (
                "Gerar um novo par de chaves Ed25519 no diretório de configuração do Mandos? "
                "A chave privada não será protegida por senha e ficará com permissão 0600."
            )
            texto_ok = "Gerar chave"
            destrutivo = False
        if not confirmar(
            self,
            "Gerar chave Ed25519?",
            pergunta,
            texto_ok=texto_ok,
            destrutivo=destrutivo,
        ):
            return
        try:
            info = chaves.gerar_par(forcar=bool(existentes))
        except Exception as exc:
            self._mostrar_erro(str(exc))
            return
        self._atualizar_lista()
        janela = self.get_transient_for()
        if janela is not None and hasattr(janela, "exibir_info"):
            janela.exibir_info(
                f"Chave Ed25519 gerada em {info['diretorio']} · fingerprint {info['fingerprint']}",
                "sucesso",
            )
        if janela is not None and hasattr(janela, "atualizar_apos_chave"):
            janela.atualizar_apos_chave()


class DialogoNorma(DialogoBase):
    def __init__(self, pai: Gtk.Window) -> None:
        super().__init__(pai, "Norma Mandos", largura=740, altura=680)
        self._itens_runs: list[tuple[str, str]] = []
        self._consultando = False
        self._reemitindo = False

        self.conteudo.pack_start(
            label(
                "As normas são versionadas e imutáveis. A consulta remota é opcional e funciona "
                "em modo offline seguro, usando o cache local quando necessário.",
                dim=True,
            ),
            False,
            False,
            0,
        )

        versoes = normas.versoes_embarcadas()
        atual = normas.versao_atual()
        regras = normas.carregar_regras(atual)
        resumo = [f"Versão atual: {atual}", f"Versões embarcadas: {', '.join(versoes) or 'nenhuma'}"]
        if regras.get("nome"):
            resumo.append(f"Nome: {regras.get('nome')}")
        if regras.get("data_publicacao"):
            resumo.append(f"Publicação da versão atual: {regras.get('data_publicacao')}")
        if regras.get("esquema_certificado"):
            resumo.append(f"Esquema do certificado: {regras.get('esquema_certificado')}")
        if regras.get("ferramenta_minima"):
            resumo.append(f"Ferramenta mínima: {regras.get('ferramenta_minima')}")
        caixa_local = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        caixa_local.pack_start(label("\n".join(resumo), selecionavel=True), False, False, 0)
        caixa_local.pack_start(separador(), False, False, 0)
        self.itens_view_norma = [
            (v, v + (" (atual)" if v == atual else "")) for v in versoes
        ]
        linha_vis = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        linha_vis.pack_start(label("Regras da versão:", negrito=True, wrap=False), False, False, 0)
        self.combo_view_norma = criar_combo(self.itens_view_norma, ativo=atual)
        self.combo_view_norma.connect("changed", lambda _c: self._mostrar_regras_versao())
        linha_vis.pack_start(self.combo_view_norma, False, False, 0)
        caixa_local.pack_start(linha_vis, False, False, 0)
        self.lbl_regras_versao = label("", selecionavel=True)
        caixa_local.pack_start(self.lbl_regras_versao, False, False, 0)
        self.conteudo.pack_start(
            frame("Norma local", margens(caixa_local, horizontal=10, vertical=8)),
            False,
            False,
            0,
        )
        self._mostrar_regras_versao()

        caixa_att = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.botao_atualizar = botao(
            "Consultar atualização",
            icone="view-refresh-symbolic",
            ao_clicar=self._consultar_atualizacao,
        )
        linha_att = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        linha_att.pack_start(self.botao_atualizar, False, False, 0)
        caixa_att.pack_start(linha_att, False, False, 0)
        self.lbl_atualizacao = label("Ainda não consultado.", dim=True, selecionavel=True)
        caixa_att.pack_start(self.lbl_atualizacao, False, False, 0)
        self.conteudo.pack_start(
            frame("Atualização da norma", margens(caixa_att, horizontal=10, vertical=8)),
            False,
            False,
            0,
        )

        caixa_reem = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        caixa_reem.pack_start(
            label(
                "A reemissão grava um novo arquivo certificado-mandos-<versao>.json na pasta da "
                "run e preserva a emissão anterior no histórico. Os gates G1–G5 precisam estar "
                "atendidos para a run escolhida.",
                dim=True,
            ),
            False,
            False,
            0,
        )
        grid = Gtk.Grid(column_spacing=10, row_spacing=8)
        grid.set_hexpand(True)
        grid.attach(label("Run", negrito=True, wrap=False), 0, 0, 1, 1)
        self.combo_run = Gtk.ComboBoxText()
        self.combo_run.set_hexpand(True)
        grid.attach(self.combo_run, 1, 0, 1, 1)
        grid.attach(label("Nova versão", negrito=True, wrap=False), 0, 1, 1, 1)
        self.itens_norma = [
            (v, v + (" (atual)" if v == atual else "")) for v in versoes
        ]
        self.combo_norma = criar_combo(self.itens_norma, ativo=atual)
        grid.attach(self.combo_norma, 1, 1, 1, 1)
        caixa_reem.pack_start(grid, False, False, 0)

        self.lbl_resultado_reemissao = label("", dim=True, selecionavel=True)
        caixa_reem.pack_start(self.lbl_resultado_reemissao, False, False, 0)
        linha_reem = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        self.botao_reemitir = botao(
            "Reemitir certificado",
            icone="document-save-symbolic",
            sugerido=True,
            ao_clicar=self._reemitir,
        )
        linha_reem.pack_end(self.botao_reemitir, False, False, 0)
        caixa_reem.pack_start(linha_reem, False, False, 0)
        self.conteudo.pack_start(
            frame("Reemitir certificado", margens(caixa_reem, horizontal=10, vertical=8)),
            False,
            False,
            0,
        )

        self.lbl_erro = label("")
        self.lbl_erro.get_style_context().add_class("error")
        self.lbl_erro.set_no_show_all(True)
        self.conteudo.pack_start(self.lbl_erro, False, False, 0)

        self.adicionar_acao("Fechar", self.destroy)
        self.mostrar()
        self._carregar_runs()

    def _mostrar_regras_versao(self) -> None:
        versao = valor_combo(self.combo_view_norma, self.itens_view_norma)
        if not versao:
            self.lbl_regras_versao.set_text("")
            return
        if not hasattr(self, "lbl_regras_versao"):
            return
        try:
            regras = normas.carregar_regras(versao)
        except Exception as exc:
            self.lbl_regras_versao.set_text(f"Não foi possível carregar a versão {versao}: {exc}")
            return
        linhas = []
        for gid, info in (regras.get("gates") or {}).items():
            tipo = "obrigatório" if info.get("obrigatorio") else "opcional"
            linhas.append(f"{gid} ({tipo}): {info.get('descricao', '—')}")
        if regras.get("notas"):
            linhas.append("")
            linhas.append(f"Notas: {regras.get('notas')}")
        self.lbl_regras_versao.set_text("\n".join(linhas) or "Sem regras registradas.")

    def _carregar_runs(self) -> None:
        self.combo_run.remove_all()
        self._itens_runs = []
        try:
            runs = armazenamento.listar_runs()
        except Exception as exc:
            self._mostrar_erro(str(exc))
            runs = []
        for run in runs:
            rid = str(run.get("run_id") or "")
            if not rid:
                continue
            estado = ctl.estado_run(run)[1]
            repo = ctl.nome_repositorio(str((run.get("snapshot") or {}).get("repo_url") or ""))
            rotulo = f"{rid} — {repo} — {estado}"
            self.combo_run.append_text(rotulo)
            self._itens_runs.append((rid, rotulo))
        if not self._itens_runs:
            self.combo_run.set_sensitive(False)
            self.botao_reemitir.set_sensitive(False)
            self.lbl_resultado_reemissao.set_text(
                "Nenhuma run encontrada para reemitir certificado."
            )
        else:
            self.combo_run.set_active(0)
            # se a janela principal tem uma run selecionada, priorize-a
            pai = self.get_transient_for()
            rid_atual = getattr(pai, "run_id_atual", None)
            if rid_atual:
                for i, (rid, _rotulo) in enumerate(self._itens_runs):
                    if rid == rid_atual:
                        self.combo_run.set_active(i)
                        break

    def _mostrar_erro(self, mensagem: str) -> None:
        self.lbl_erro.set_text(mensagem)
        self.lbl_erro.show()

    def _consultar_atualizacao(self) -> None:
        if self._consultando:
            return
        self.lbl_erro.hide()
        self._consultando = True
        self.botao_atualizar.set_sensitive(False)
        texto_anterior = self.lbl_atualizacao.get_text()
        self.lbl_atualizacao.set_text("Consultando a norma remota…")
        self.lbl_atualizacao.get_style_context().add_class("dim-label")

        def tarefa():
            return normas.verificar_atualizacao()

        def concluir(info) -> None:
            self._consultando = False
            if not self._vivo:
                return
            self.botao_atualizar.set_sensitive(True)
            self.lbl_atualizacao.set_text(ctl.texto_atualizacao_norma(info))

        def erro(exc: Exception) -> None:
            self._consultando = False
            if not self._vivo:
                return
            self.botao_atualizar.set_sensitive(True)
            self.lbl_atualizacao.set_text("Não foi possível consultar a norma remota.")
            self._mostrar_erro(str(exc))

        pai = self.get_transient_for()
        if pai is None or not pai.executar_tarefa(
            "Consultando atualização da norma…", tarefa, concluir, erro
        ):
            self._consultando = False
            self.botao_atualizar.set_sensitive(True)
            self.lbl_atualizacao.set_text(texto_anterior)

    def _reemitir(self) -> None:
        if self._reemitindo:
            return
        self.lbl_erro.hide()
        if not self._itens_runs:
            self._mostrar_erro("Nenhuma run disponível para reemissão.")
            return
        run_id = valor_combo(self.combo_run, self._itens_runs)
        versao = valor_combo(self.combo_norma, self.itens_norma)
        if not run_id or not versao:
            self._mostrar_erro("Selecione a run e a versão da norma.")
            return
        if not confirmar(
            self,
            "Reemitir certificado?",
            f"Será gravado um novo certificado da run {run_id} sob a norma {versao}. "
            "A emissão anterior permanece preservada no histórico e em seu arquivo JSON.",
            texto_ok="Reemitir",
        ):
            return
        self._reemitindo = True
        self.botao_reemitir.set_sensitive(False)
        self.botao_atualizar.set_sensitive(False)
        self.lbl_resultado_reemissao.set_text("Reemitindo certificado…")

        def tarefa():
            return servicos.reemitir_run(run_id, norma=versao)

        def concluir(resultado) -> None:
            self._reemitindo = False
            cert, destino, pdf_final = resultado
            if self._vivo:
                self.botao_reemitir.set_sensitive(True)
                self.botao_atualizar.set_sensitive(True)
                texto = f"Certificado reemitido para a run {cert.run_id} sob a norma {cert.norma_versao}. JSON: {destino}"
                if pdf_final:
                    texto += f" · PDF: {pdf_final}"
                self.lbl_resultado_reemissao.set_text(texto)
            pai = self.get_transient_for()
            if pai is not None and hasattr(pai, "recarregar_run_conhecido"):
                pai.recarregar_run_conhecido(run_id)
            if pai is not None and hasattr(pai, "exibir_info"):
                pai.exibir_info(
                    f"Certificado reemitido para a run {cert.run_id} sob a norma {cert.norma_versao}.",
                    "sucesso",
                )

        def erro(exc: Exception) -> None:
            self._reemitindo = False
            if not self._vivo:
                return
            self.botao_reemitir.set_sensitive(True)
            self.botao_atualizar.set_sensitive(True)
            self.lbl_resultado_reemissao.set_text("")
            self._mostrar_erro(str(exc))

        pai = self.get_transient_for()
        if pai is None or not pai.executar_tarefa(
            f"Reemitindo certificado sob a norma {versao}…", tarefa, concluir, erro
        ):
            self._reemitindo = False
            self.botao_reemitir.set_sensitive(True)
            self.botao_atualizar.set_sensitive(True)
            self.lbl_resultado_reemissao.set_text("")

# SPDX-License-Identifier: MIT
"""Testes dos controladores da GUI, sem depender de GTK nem de display."""

from __future__ import annotations

import unittest

from mandos.gui import controladores as ctl

TREE_HASH = "a" * 64


def _run_base() -> dict:
    return {
        "run_id": "run-teste",
        "criado_em": "2026-12-25T12:00:00Z",
        "norma_versao": "0.1.0",
        "snapshot": {
            "repo_url": "file:///tmp/repo",
            "ref": "HEAD",
            "commit": "abc123def4567890",
            "tree_hash": TREE_HASH,
            "snapshot_dir": "/tmp/run/repo",
        },
        "analise": {
            "executada_em": "2026-12-25T12:01:00Z",
            "inventario": {
                "total_arquivos": 4,
                "arquivos": ["README.md"],
                "modulos": [],
                "linguagens": {"python": 1, "markdown": 1},
                "dependencias": [],
            },
            "achados": [
                {
                    "id": "achado-0001",
                    "tipo": "execucao_shell",
                    "severidade": "alta",
                    "descricao": "Subprocess com shell=True",
                    "arquivo": "src/app.py",
                    "linha_inicial": 4,
                    "regra_id": "SUBPROC-SHELL-001",
                    "regra_versao": "0.1.0",
                    "origem": "orome",
                    "evidencia_raw": "subprocess.run('ls', shell=True)",
                },
                {
                    "id": "achado-0002",
                    "tipo": "segredo",
                    "severidade": "baixa",
                    "descricao": "Segredo exposto em código",
                    "arquivo": "src/app.py",
                    "linha_inicial": 8,
                    "evidencia_raw": "password = 'segredo'",
                },
                {
                    "id": "achado-0003",
                    "tipo": "execucao_shell",
                    "severidade": "media",
                    "descricao": "Outro uso de shell",
                    "arquivo": "scripts/run.sh",
                    "linha_inicial": 2,
                },
            ],
            "lacunas": [],
            "rastreabilidade": [
                {
                    "requisito": "REQ-001",
                    "codigo_ref": "src/app.py:1",
                    "teste_ref": "tests/test_app.py:1",
                    "doc_ref": "docs/requisitos.md",
                    "status": "rastreado",
                }
            ],
            "artefatos": {
                "requisitos": ["docs/requisitos.md"],
                "adrs": [],
                "prompts": [],
                "documentos": ["README.md"],
            },
            "regras": {"versao": "0.1.0", "total": 9, "ids": []},
        },
        "revisao": {},
        "historico": [
            {"tipo": "snapshot", "em": "2026-12-25T12:00:00Z", "detalhes": {}},
            {"tipo": "analise", "em": "2026-12-25T12:01:00Z", "detalhes": {"achados": 3}},
        ],
    }


def _run_revisado() -> dict:
    run = _run_base()
    confs = {}
    for tipo in ("registros", "rastreabilidade", "achados"):
        confs[tipo] = {
            "confirmado": True,
            "revisor": "Maria Revisora",
            "justificativa": f"Confirmo {tipo}.",
            "timestamp": "2026-12-25T13:00:00Z",
        }
    run["revisao"] = {
        "revisor": "Maria Revisora",
        "iniciada_em": "2026-12-25T13:00:00Z",
        "decisoes": [
            {
                "id": "dec-001",
                "achado_id": "achado-0001",
                "decisao": "confirmado",
                "revisor": "Maria Revisora",
                "justificativa": "Avaliado.",
                "timestamp": "2026-12-25T13:00:00Z",
            },
            {
                "id": "dec-002",
                "achado_id": "achado-0002",
                "decisao": "risco_aceito",
                "revisor": "Maria Revisora",
                "justificativa": "Aceito temporariamente.",
                "severidade_ajustada": "media",
                "timestamp": "2026-12-25T13:00:00Z",
            },
            {
                "id": "dec-003",
                "achado_id": "achado-0003",
                "decisao": "falso_positivo",
                "revisor": "Maria Revisora",
                "justificativa": "Não é execução real.",
                "timestamp": "2026-12-25T13:00:00Z",
            },
        ],
        "confirmacoes": confs,
        "registros": [],
        "observacoes": "",
        "concluida_em": "2026-12-25T13:00:00Z",
    }
    return run


def _run_emitido() -> dict:
    run = _run_revisado()
    run["emissao"] = {
        "emissor": "equipe",
        "revisor": "Maria Revisora",
        "emitido_em": "2026-12-25T14:00:00Z",
        "fingerprint": "f" * 64,
        "assinatura_tipo": "ed25519-local",
        "gates": {"G6": {"atendido": True}},
        "caminho_json": "/tmp/run/certificado-mandos.json",
        "caminho_pdf": "",
    }
    return run


class TestEstadosEContagens(unittest.TestCase):
    def test_estados_da_run_derivados_dos_gates_e_historico(self):
        self.assertEqual(ctl.estado_run({})[0], "sem_snapshot")

        run = _run_base()
        run["analise"] = {}
        self.assertEqual(ctl.estado_run(run)[0], "sem_analise")

        run = _run_base()
        self.assertEqual(ctl.estado_run(run)[0], "aguardando_revisao")

        run = _run_base()
        run["revisao"] = {"revisor": "Ana"}
        self.assertEqual(ctl.estado_run(run)[0], "em_revisao")

        run = _run_revisado()
        self.assertEqual(ctl.estado_run(run)[0], "pronta")

        run = _run_emitido()
        self.assertEqual(ctl.estado_run(run)[0], "emitida")

        run = _run_base()
        run["emissoes_anteriores"] = [{"fingerprint": "x"}]
        self.assertEqual(ctl.estado_run(run)[0], "emissao_invalidada")

    def test_pendencias_para_emissao_ignora_g6(self):
        run = _run_revisado()
        self.assertEqual(ctl.pendencias_para_emissao(run), [])
        run = _run_base()
        pendencias = ctl.pendencias_para_emissao(run)
        self.assertTrue(pendencias)
        self.assertTrue(any("G3" in p or "G4" in p or "G5" in p for p in pendencias))
        self.assertFalse(any("G6" in p for p in pendencias))

    def test_resumo_run_agrega_informacoes(self):
        run = _run_emitido()
        resumo = ctl.resumo_run(run)
        self.assertEqual(resumo["run_id"], "run-teste")
        self.assertEqual(resumo["repo_nome"], "repo")
        self.assertEqual(resumo["total_arquivos"], 4)
        self.assertEqual(resumo["linguagens"], ["markdown", "python"])
        self.assertEqual(resumo["total_achados"], 3)
        self.assertEqual(resumo["total_decisoes"], 3)
        self.assertEqual(resumo["revisor"], "Maria Revisora")
        self.assertEqual(resumo["artefatos"]["requisitos"], 1)

    def test_gates_ordenados_e_texto_gate(self):
        run = _run_base()
        from mandos import normas

        gates = normas.avaliar_gates(run)
        ordenados = ctl.gates_ordenados(gates)
        self.assertEqual([g for g, _ in ordenados], ["G1", "G2", "G3", "G4", "G5", "G6"])
        texto = ctl.texto_gate("G3", gates["G3"])
        self.assertIn("G3", texto)
        self.assertIn("Pendente", texto)
        self.assertIn("Pendência:", texto)
        texto_ok = ctl.texto_gate("G1", gates["G1"])
        self.assertIn("Atendido", texto_ok)
        self.assertNotIn("Pendência:", texto_ok)

    def test_formatacao_e_normalizacao(self):
        self.assertEqual(ctl.nome_repositorio("https://exemplo.org/org/Repo.git/"), "Repo")
        self.assertEqual(ctl.nome_repositorio(""), "(repositório sem URL)")
        self.assertEqual(ctl.encurtar("abcdefghijklmnop", 8), "abcdefgh…")
        self.assertEqual(ctl.encurtar("curto", 12), "curto")
        self.assertEqual(ctl.formatar_data_hora(""), "—")
        self.assertEqual(ctl.formatar_data_hora("data-invalida"), "data-invalida")
        self.assertRegex(ctl.formatar_data_hora("2026-12-25T12:00:00Z"), r"^\d{2}/\d{2}/\d{4} \d{2}:\d{2}$")
        self.assertEqual(ctl.normalizar_texto("Ação ÇÃO"), "acao cao")


class TestAchadosEDecisoes(unittest.TestCase):
    def test_mapa_e_estado_de_decisao(self):
        run = _run_base()
        self.assertIsNone(ctl.decisao_do_achado(run, "achado-0001"))
        self.assertEqual(ctl.estado_decisao(run, "achado-0001"), "pendente")
        self.assertEqual(ctl.rotulo_decisao_achado(run, "achado-0001"), "Sem decisão")

        run = _run_revisado()
        self.assertEqual(ctl.estado_decisao(run, "achado-0001"), "confirmado")
        self.assertEqual(ctl.estado_decisao(run, "achado-0002"), "risco_aceito")
        self.assertEqual(ctl.rotulo_decisao_achado(run, "achado-0003"), "Falso positivo")

    def test_filtrar_achados_por_severidade_tipo_estado_e_busca(self):
        run = _run_revisado()
        self.assertEqual(len(ctl.filtrar_achados(run)), 3)
        self.assertEqual(
            [a["id"] for a in ctl.filtrar_achados(run, severidade="alta")],
            ["achado-0001"],
        )
        self.assertEqual(
            [a["id"] for a in ctl.filtrar_achados(run, tipo="execucao_shell")],
            ["achado-0001", "achado-0003"],
        )
        self.assertEqual(
            [a["id"] for a in ctl.filtrar_achados(run, estado="risco_aceito")],
            ["achado-0002"],
        )
        # busca ignora acentos/caixa e procura em descrição, arquivo e evidência
        self.assertEqual(
            [a["id"] for a in ctl.filtrar_achados(run, busca="SEGREDO")],
            ["achado-0002"],
        )
        self.assertEqual(
            [a["id"] for a in ctl.filtrar_achados(run, busca="scripts/run")],
            ["achado-0003"],
        )
        self.assertEqual(
            [a["id"] for a in ctl.filtrar_achados(run, busca="subprocess.run")],
            ["achado-0001"],
        )
        self.assertEqual(ctl.filtrar_achados(run, busca="nao existe"), [])

    def test_tipos_e_contagens(self):
        run = _run_revisado()
        self.assertEqual(ctl.tipos_de_achado(run), ["execucao_shell", "segredo"])
        contagem = ctl.contagens_achados(run)
        self.assertEqual(contagem["pendente"], 0)
        self.assertEqual(contagem["confirmado"], 1)
        self.assertEqual(contagem["risco_aceito"], 1)
        self.assertEqual(contagem["falso_positivo"], 1)

    def test_validar_decisao_exige_revisor_decisao_e_justificativa(self):
        with self.assertRaises(ValueError):
            ctl.validar_decisao("  ", "confirmado", "ok")
        with self.assertRaises(ValueError):
            ctl.validar_decisao("Ana", "", "ok")
        with self.assertRaises(ValueError):
            ctl.validar_decisao("Ana", "invalida", "ok")
        with self.assertRaises(ValueError):
            ctl.validar_decisao("Ana", "confirmado", "   ")
        with self.assertRaises(ValueError):
            ctl.validar_decisao("Ana", "confirmado", "ok", "critica")
        dados = ctl.validar_decisao(" Ana ", "risco_aceito", " Justificado ", "media")
        self.assertEqual(
            dados,
            {
                "revisor": "Ana",
                "decisao": "risco_aceito",
                "justificativa": "Justificado",
                "severidade_ajustada": "media",
            },
        )
        dados_sem_sev = ctl.validar_decisao("Ana", "confirmado", "ok", "")
        self.assertIsNone(dados_sem_sev["severidade_ajustada"])

    def test_validar_confirmacao_registro_e_emissao(self):
        with self.assertRaises(ValueError):
            ctl.validar_confirmacao("", True, "ok")
        with self.assertRaises(ValueError):
            ctl.validar_confirmacao("Ana", True, "")
        desmarcada = ctl.validar_confirmacao("Ana", False, "")
        self.assertFalse(desmarcada["confirmado"])
        confirmada = ctl.validar_confirmacao("Ana", True, " Conferido ")
        self.assertEqual(confirmada["justificativa"], "Conferido")

        with self.assertRaises(ValueError):
            ctl.validar_registro("", "requisito", "REQ-1")
        with self.assertRaises(ValueError):
            ctl.validar_registro("Ana", "outro", "x")
        with self.assertRaises(ValueError):
            ctl.validar_registro("Ana", "requisito", "  ")
        registro = ctl.validar_registro("Ana", "ADR", " docs/adr/1.md ", "Decisão")
        self.assertEqual(registro["tipo"], "adr")
        self.assertEqual(registro["referencia"], "docs/adr/1.md")

        with self.assertRaises(ValueError):
            ctl.validar_emissao("   ")
        self.assertEqual(ctl.validar_emissao(" Equipe X "), "Equipe X")

    def test_confirmacoes_e_registros_do_run(self):
        run = _run_revisado()
        confs = ctl.confirmacoes_do_run(run)
        self.assertEqual(set(confs), {"registros", "rastreabilidade", "achados"})
        self.assertTrue(confs["achados"]["confirmado"])
        self.assertIn("Confirmado por Maria Revisora", ctl.descricao_confirmacao(confs["achados"]))
        self.assertEqual(ctl.descricao_confirmacao({}), "Não confirmado")

        run_vazio = _run_base()
        self.assertEqual(ctl.registros_do_run(run_vazio), [])
        confs_vazias = ctl.confirmacoes_do_run(run_vazio)
        self.assertEqual(confs_vazias["registros"], {})


class TestTextosDeApoio(unittest.TestCase):
    def test_texto_verificacao_invalido_e_valido(self):
        invalido = ctl.texto_verificacao({"ok": False, "status": "assinatura_invalida", "motivo": "adulterado"})
        self.assertIn("Motivo: adulterado", invalido)
        self.assertIn("Status: assinatura_invalida", invalido)

        from mandos.modelo import CertificadoMandos

        cert = CertificadoMandos(
            esquema="mandos-certificado-0.1.0",
            emissor="Equipe",
            revisor="Ana",
            repo_url="file:///tmp/repo",
            repo_ref="HEAD",
            commit="abc",
            tree_hash=TREE_HASH,
            run_id="run-1",
            norma_versao="0.1.0",
            ferramenta_versao="0.1.0",
            criado_em="2026-12-25T12:00:00Z",
            status="valido",
            validade="sem_expiracao",
            assinatura_tipo="ed25519-local",
            chave_publica_fingerprint="f" * 64,
        )
        texto = ctl.texto_verificacao({"ok": True, "status": "valido", "certificado": cert})
        self.assertIn("Run ID: run-1", texto)
        self.assertIn("Emissor: Equipe", texto)
        self.assertIn("Assinatura: ed25519-local", texto)

    def test_texto_atualizacao_norma(self):
        offline = ctl.texto_atualizacao_norma(
            {
                "offline": True,
                "url": "https://exemplo.test/norma.json",
                "erro": "sem rede",
                "local": "0.1.0",
                "cache": {"remota": "0.2.0"},
            }
        )
        self.assertIn("Modo offline", offline)
        self.assertIn("sem rede", offline)
        self.assertIn("cache: 0.2.0", offline)

        disponivel = ctl.texto_atualizacao_norma(
            {
                "offline": False,
                "local": "0.1.0",
                "remota": "0.2.0",
                "url": "https://exemplo.test/norma.json",
                "disponivel": True,
            }
        )
        self.assertIn("Nova versão disponível (0.2.0)", disponivel)


if __name__ == "__main__":
    unittest.main()

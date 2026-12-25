# SPDX-License-Identifier: MIT
import json
import unittest

from apoio import CasoMandos, repo_com_achado
from mandos import armazenamento, normas
from mandos.revisao import aplicar_revisao


class TestRevisao(CasoMandos):
    def _preparar(self):
        repo = self.criar_repo(repo_com_achado())
        self.snapshot(repo, "run-rev")
        self.analisar("run-rev")
        return armazenamento.carregar_run("run-rev")

    def test_decisoes_por_arquivo_satisfazem_gates_g1_a_g5(self):
        run = self._preparar()
        achado_id = run["analise"]["achados"][0]["id"]
        arquivo = self.tmp / "dec.json"
        arquivo.write_text(
            json.dumps(
                {
                    "revisor": "João Revisor",
                    "decisoes": [
                        {
                            "achado_id": achado_id,
                            "decisao": "risco_aceito",
                            "justificativa": "Aceito temporariamente; correção planejada.",
                            "severidade_ajustada": "media",
                        }
                    ],
                    "confirmar_registros": True,
                    "justificativa_registros": "Requisitos conferidos.",
                    "confirmar_rastreabilidade": True,
                    "justificativa_rastreabilidade": "Matriz conferida.",
                    "confirmar_achados": True,
                    "justificativa_achados": "Achados e decisões conferidos.",
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        codigo, saida = self.rodar_cli("revisar", "run-rev", "--decisoes", str(arquivo))
        self.assertEqual(codigo, 0, saida)
        atualizada = armazenamento.carregar_run("run-rev")
        rev = atualizada["revisao"]
        self.assertEqual(rev["revisor"], "João Revisor")
        self.assertEqual(len(rev["decisoes"]), 1)
        d = rev["decisoes"][0]
        self.assertEqual(d["achado_id"], achado_id)
        self.assertEqual(d["decisao"], "risco_aceito")
        self.assertEqual(d["revisor"], "João Revisor")
        self.assertEqual(d["justificativa"], "Aceito temporariamente; correção planejada.")
        self.assertEqual(d["severidade_ajustada"], "media")
        self.assertTrue(d["timestamp"])
        self.assertTrue(rev["concluida_em"])
        gates = normas.avaliar_gates(atualizada)
        for gid in ("G1", "G2", "G3", "G4", "G5"):
            self.assertTrue(gates[gid]["atendido"], f"{gid}: {gates[gid]}")
        self.assertFalse(gates["G6"]["atendido"])

    def test_rejeita_decisao_sem_revisor_ou_justificativa(self):
        run = self._preparar()
        aid = run["analise"]["achados"][0]["id"]
        with self.assertRaises(ValueError):
            aplicar_revisao("run-rev", decisoes=[{"achado_id": aid, "decisao": "confirmado", "justificativa": "ok"}])
        with self.assertRaises(ValueError):
            aplicar_revisao(
                "run-rev",
                revisor="Ana",
                decisoes=[{"achado_id": aid, "decisao": "confirmado"}],
            )
        with self.assertRaises(ValueError):
            aplicar_revisao(
                "run-rev",
                revisor="   ",
                decisoes=[{"achado_id": aid, "decisao": "confirmado", "justificativa": "ok"}],
            )
        with self.assertRaises(ValueError):
            aplicar_revisao(
                "run-rev",
                revisor="Ana",
                confirmacoes={"registros": {"confirmado": True, "justificativa": ""}},
            )

    def test_confirmacao_sem_revisor_rejeitada(self):
        self._preparar()
        with self.assertRaises(ValueError):
            aplicar_revisao(
                "run-rev",
                confirmacoes={"rastreabilidade": {"confirmado": True, "justificativa": "ok"}},
            )

    def test_emissao_bloqueada_quando_faltam_gates(self):
        self._preparar()
        self.gerar_chave()
        codigo, saida = self.emitir("run-rev")
        self.assertEqual(codigo, 1)
        self.assertIn("Emissão bloqueada", saida)
        self.assertIn("G3", saida)

    def test_revisao_interativa_simulada(self):
        run = self._preparar()
        aid = run["analise"]["achados"][0]["id"]
        entradas = "\n".join(
            [
                "confirmado",
                "Revisado manualmente.",
                "",
                "s",
                "Registros revisados.",
                "s",
                "Matriz revisada.",
                "s",
                "Achados revisados.",
            ]
        )
        codigo, saida = self.rodar_cli("revisar", "run-rev", "--revisor", "Carla", entrada=entradas)
        self.assertEqual(codigo, 0, saida)
        atualizada = armazenamento.carregar_run("run-rev")
        self.assertEqual(atualizada["revisao"]["revisor"], "Carla")
        self.assertEqual(atualizada["revisao"]["decisoes"][0]["achado_id"], aid)
        gates = normas.avaliar_gates(atualizada)
        for gid in ("G1", "G2", "G3", "G4", "G5"):
            self.assertTrue(gates[gid]["atendido"], f"{gid}: {gates[gid]}")

    def test_revisao_interativa_retomada_parcial(self):
        run = self._preparar()
        # só a decisão, depois EOF nas confirmações
        entradas = "\n".join(["falso_positivo", "Falso positivo confirmado.", ""])
        # simula encerramento (EOF) após a decisão
        codigo, saida = self.rodar_cli("revisar", "run-rev", "--revisor", "Davi", entrada=entradas)
        self.assertEqual(codigo, 0, saida)
        parcial = armazenamento.carregar_run("run-rev")
        self.assertEqual(parcial["revisao"]["decisoes"][0]["decisao"], "falso_positivo")
        self.assertFalse((parcial["revisao"].get("confirmacoes") or {}).get("rastreabilidade"))
        # retoma: decisão já existe e é mantida; confirma apenas os gates
        entradas2 = "\n".join(["s", "Ok registros.", "s", "Ok matriz.", "s", "Ok achados."])
        codigo2, saida2 = self.rodar_cli("revisar", "run-rev", "--revisor", "Davi", entrada=entradas2)
        self.assertEqual(codigo2, 0, saida2)
        final = armazenamento.carregar_run("run-rev")
        self.assertEqual(len(final["revisao"]["decisoes"]), 1)
        gates = normas.avaliar_gates(final)
        self.assertTrue(gates["G5"]["atendido"], gates["G5"])

    def test_status_mostra_gates_pendentes(self):
        self._preparar()
        codigo, saida = self.rodar_cli("revisar", "run-rev", "--status")
        self.assertEqual(codigo, 0)
        self.assertIn("G1 [ATENDIDO]", saida)
        self.assertIn("G6 [PENDENTE]", saida)

    def test_nova_revisao_ou_analise_invalida_emissao_e_g6(self):
        repo = self.criar_repo(repo_com_achado())
        self.snapshot(repo, "run-rev")
        self.analisar("run-rev")
        self.preparar_revisao_completa("run-rev")
        self.gerar_chave()
        codigo, saida = self.emitir("run-rev")
        self.assertEqual(codigo, 0, saida)
        emitida = armazenamento.carregar_run("run-rev")
        self.assertTrue(normas.avaliar_gates(emitida)["G6"]["atendido"])

        aplicar_revisao("run-rev", revisor="Maria Revisora", observacoes="Revisão alterada.")
        apos_revisao = armazenamento.carregar_run("run-rev")
        self.assertEqual(apos_revisao["emissao"], {})
        self.assertEqual(len(apos_revisao["emissoes_anteriores"]), 1)
        self.assertFalse(normas.avaliar_gates(apos_revisao)["G6"]["atendido"])
        self.assertFalse(apos_revisao["revisao"]["gates"]["G6"]["atendido"])

        codigo, saida = self.emitir("run-rev")
        self.assertEqual(codigo, 0, saida)
        self.analisar("run-rev")
        apos_analise = armazenamento.carregar_run("run-rev")
        self.assertEqual(apos_analise["emissao"], {})
        self.assertEqual(len(apos_analise["emissoes_anteriores"]), 2)
        self.assertFalse(normas.avaliar_gates(apos_analise)["G6"]["atendido"])

    def test_decisaes_em_arquivo_sem_revisor_falha(self):
        run = self._preparar()
        aid = run["analise"]["achados"][0]["id"]
        arquivo = self.tmp / "sem_revisor.json"
        arquivo.write_text(
            json.dumps({"decisoes": [{"achado_id": aid, "decisao": "confirmado", "justificativa": "ok"}]}),
            encoding="utf-8",
        )
        codigo, saida = self.rodar_cli("revisar", "run-rev", "--decisoes", str(arquivo))
        self.assertEqual(codigo, 1)
        self.assertIn("Revisor", saida)


if __name__ == "__main__":
    unittest.main()

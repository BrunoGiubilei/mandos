# SPDX-License-Identifier: MIT
import json
import os
import unittest
from pathlib import Path

from apoio import CasoMandos, repo_com_achado
from mandos import armazenamento, chaves, core
from mandos.modelo import CertificadoMandos


class TestChavesAssinatura(CasoMandos):
    def test_gerar_e_listar_chaves_em_xdg(self):
        info = self.gerar_chave()
        priv = Path(info["privada"])
        pub = Path(info["publica"])
        self.assertTrue(priv.is_file())
        self.assertTrue(pub.is_file())
        self.assertEqual(priv, self.tmp / "config" / "mandos" / "chaves" / "privada.pem")
        self.assertEqual(priv.stat().st_mode & 0o777, 0o600)
        self.assertRegex(info["fingerprint"], r"^[0-9a-f]{64}$")
        codigo, saida = self.rodar_cli("chave", "listar")
        self.assertEqual(codigo, 0)
        self.assertIn(info["fingerprint"], saida)
        with self.assertRaises(FileExistsError):
            chaves.gerar_par()
        info2 = chaves.gerar_par(forcar=True)
        self.assertEqual(len(info2["fingerprint"]), 64)

    def test_chave_privada_ausente_mensagem_clara(self):
        repo = self.criar_repo(repo_com_achado())
        self.snapshot(repo, "run-sem-chave")
        self.analisar("run-sem-chave")
        self.preparar_revisao_completa("run-sem-chave")
        codigo, saida = self.emitir("run-sem-chave")
        self.assertEqual(codigo, 1)
        self.assertIn("Chave privada não encontrada", saida)
        self.assertIn("mandos chave gerar", saida)

    def test_assinatura_roundtrip_e_adulteracao(self):
        self.gerar_chave()
        chave_priv = armazenamento.chave_privada_padrao()
        chave_pub = armazenamento.chave_publica_padrao()
        cert = CertificadoMandos(
            emissor="Equipe",
            revisor="Ana",
            repo_url="file:///x",
            repo_ref="HEAD",
            commit="abc",
            tree_hash="a" * 64,
            run_id="run-x",
            norma_versao="0.1.0",
            gates={"G1": {"atendido": True, "obrigatorio": True}},
        )
        cert.assinar(str(chave_priv))
        self.assertEqual(cert.assinatura_tipo, "ed25519-local")
        self.assertTrue(cert.chave_publica.startswith("-----BEGIN PUBLIC KEY-----"))
        self.assertEqual(cert.chave_publica_fingerprint, chaves.fingerprint_chave_publica(chaves.carregar_chave_publica(chave_pub)))
        self.assertTrue(cert.verificar_assinatura())
        self.assertTrue(cert.verificar_assinatura(str(chave_pub)))
        cert.emissor = "Outro"
        self.assertFalse(cert.verificar_assinatura())

    def test_verificar_com_chave_errada_falha(self):
        self.gerar_chave()
        outra = chaves.gerar_par(output_dir=self.tmp / "outra-clave")
        cert = CertificadoMandos(repo_url="file:///x", tree_hash="a" * 64, run_id="r", norma_versao="0.1.0")
        cert.assinar()
        self.assertFalse(cert.verificar_assinatura(outra["caminho_publica"]))

    def _emitir_valido(self):
        from apoio import repo_com_achado as repo_achado

        repo = self.criar_repo(repo_achado())
        self.snapshot(repo, "run-ver")
        self.analisar("run-ver")
        self.preparar_revisao_completa("run-ver")
        self.gerar_chave()
        codigo, saida = self.emitir("run-ver")
        self.assertEqual(codigo, 0, saida)
        cert_path = armazenamento.caminho_run("run-ver").parent / "certificado-mandos.json"
        self.assertTrue(cert_path.is_file())
        return cert_path

    def test_verificar_categorias_de_erro(self):
        cert_path = self._emitir_valido()
        ok = core.verificar_certificado_json(cert_path, run_id_esperado="run-ver")
        self.assertTrue(ok["ok"], ok)
        self.assertEqual(ok["status"], "valido")

        # arquivo ausente
        r = core.verificar_certificado_json(self.tmp / "nao_existe.json")
        self.assertEqual(r["status"], "arquivo_nao_encontrado")

        base = json.loads(cert_path.read_text(encoding="utf-8"))

        def verificar_mod(**kwargs):
            caminho = self.tmp / "mod.json"
            dados = dict(base)
            dados.update(kwargs)
            caminho.write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")
            return core.verificar_certificado_json(caminho)

        # conteúdo adulterado -> assinatura inválida
        r = verificar_mod(emissor="Adulterado")
        self.assertFalse(r["ok"])
        self.assertEqual(r["status"], "assinatura_invalida")

        # campo removido
        sem = dict(base)
        sem.pop("assinatura")
        caminho = self.tmp / "sem.json"
        caminho.write_text(json.dumps(sem), encoding="utf-8")
        r = core.verificar_certificado_json(caminho)
        self.assertEqual(r["status"], "campos_faltando")

        # norma desconhecida
        r = verificar_mod(norma_versao="9.9.9")
        self.assertEqual(r["status"], "norma_desconhecida")

        # revogado / expirado
        r = verificar_mod(status="revogado")
        self.assertEqual(r["status"], "certificado_revogado")
        r = verificar_mod(validade="tempo-limitado", valido_ate="2000-01-01T00:00:00Z")
        self.assertEqual(r["status"], "expirado")

        # esquema desconhecido
        r = verificar_mod(esquema="outro-esquema")
        self.assertEqual(r["status"], "esquema_desconhecido")

        # chave externa errada
        outra = chaves.gerar_par(output_dir=self.tmp / "outra-chave")
        r = core.verificar_certificado_json(cert_path, chave_publica_path=outra["caminho_publica"])
        self.assertFalse(r["ok"])
        self.assertEqual(r["status"], "chave_desconhecida")

        # chave pública correta
        r = core.verificar_certificado_json(
            cert_path, chave_publica_path=str(armazenamento.chave_publica_padrao())
        )
        self.assertTrue(r["ok"])

        # run divergente
        r = core.verificar_certificado_json(cert_path, run_id_esperado="outra-run")
        self.assertEqual(r["status"], "run_divergente")

        # gates pendentes
        import copy

        gates = copy.deepcopy(base["gates"])
        gates["G1"]["atendido"] = False
        r = verificar_mod(gates=gates)
        self.assertEqual(r["status"], "gates_pendentes")


if __name__ == "__main__":
    unittest.main()

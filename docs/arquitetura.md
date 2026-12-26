# Arquitetura do Mandos

O Mandos é uma ferramenta local de linha de comando, biblioteca Python (>= 3.12) e GUI desktop opcional em GTK 3 para gerar evidências reproduzíveis, apoiar a revisão humana e emitir certificados verificáveis de processo. O runtime usa a biblioteca padrão e `cryptography` para Ed25519; PyGObject/GTK 3 é dependência opcional apenas da GUI, importada tardiamente por `mandos gui`.

## Visão geral do fluxo

```text
repositório (local ou remoto)
        │
        ▼
snapshot.py ──► run.json (snapshot + inventário inicial + histórico)
        │
        ▼
analise.py ──► Aulë (inventário/artefatos)
              Oromë (regras estáticas versionadas)
              Vairë (rastreabilidade/lacunas)
        │
        ▼
revisao.py ──► decisões humanas + confirmações + registros (G1–G5)
        │
        ▼
core.Mandos ──► certificado JSON canônico assinado (Ed25519) + PDF opcional (G6)
        │
        ▼
verificar_certificado_json ──► validação autônoma ou com chave pública explícita
```

Cada etapa persiste seu resultado em `run.json` por meio de `armazenamento.atualizar_run`, que faz merge no campo correspondente, preserva os metadados do snapshot e anexa um evento ao `historico` append-only.

## Papéis

| Papel | Módulo | Responsabilidade |
| --- | --- | --- |
| **Aulë** (Construtor) | `mandos/papeis/aulie.py` | Inventário estático (linguagens, arquivos, módulos, dependências) e coleta de artefatos de requisitos, ADRs, prompts e documentação. |
| **Oromë** (Auditor) | `mandos/papeis/orome.py` | Análise adversarial somente leitura com regras versionadas: execução privilegiada, shell, extração de tar, TOCTOU/symlink, escrita previsível, segredos, download seguido de execução e `sudo`. |
| **Vairë** (Revisor) | `mandos/papeis/vaire.py` | Heurística conservadora de rastreabilidade entre requisitos, código, testes e documentação; registro de lacunas e estrutura para decisões humanas. |
| **Mandos** (O Selo) | `mandos/core.py` | Avaliação dos gates, geração do certificado canônico, assinatura/verificação Ed25519 e registro da emissão. |

Nenhum papel de IA aprova, assina ou substitui uma pessoa: decisões e confirmações exigem `revisor` humano identificado, justificativa não vazia e timestamp.

## Módulos

- `mandos/cli.py`: interface `mandos` com `snapshot`, `analisar`, `revisar`, `emitir`, `verificar`, `chave`, `norma` e `gui`; `gui` carrega a GUI tardiamente.
- `mandos/servicos.py`: operações de alto nível compartilhadas entre CLI e GUI (`emitir_run`, `reemitir_run`, `resolver_pdf_path`, `caminho_certificado_da_run`), para que emissão/reemissão e localização do certificado não sejam duplicadas.
- `mandos/gui/`: interface GTK 3 nativa e opcional, organizada em `aplicacao.py` (`Gtk.Application` e checagem de display), `janela.py` (janela principal, lista de runs, gates, revisor, tarefas em thread com `GLib.idle_add` e feedback), `telas/` (Resumo, Achados, Revisão, Emissão), `dialogos.py` (snapshot, verificação, chaves, norma), `widgets.py` e `controladores.py` (lógica de apresentação sem GTK). A GUI sempre recarrega a run do disco após cada mutação e obtém estados de gate de `normas.avaliar_gates`.
- `mandos/snapshot.py`: snapshots de repositórios Git locais/remotos (clone bare + `git archive` com extração validada) e de diretórios comuns; calcula `tree_hash` SHA-256 determinístico do conteúdo extraído, excluindo `.git`.
- `mandos/armazenamento.py`: caminhos XDG, validação de `run_id`, resolução de runs por ID/prefixo/caminho, listagem e persistência atômica.
- `mandos/modelo.py`: `Evidencia`, `DecisaoHumana` e a única definição de `CertificadoMandos`, com JSON canônico e assinatura.
- `mandos/analise.py`: orquestra Aulë, Oromë e Vairë sobre o snapshot.
- `mandos/revisao.py`: modo interativo retomável e modo `--decisoes arquivo.json`, validação de decisões/confirmações e cálculo de pendências.
- `mandos/normas.py`: carrega normas embarcadas por versão, avalia gates G1–G6 e consulta atualizações com fallback offline.
- `mandos/pdf.py`: gerador de PDF mínimo com biblioteca padrão (A4, Helvetica/WinAnsi, múltiplas páginas, sem dependências externas).
- `mandos/chaves.py`: geração/leitura de chaves Ed25519 locais e fingerprint SHA-256 em DER SubjectPublicKeyInfo.
- `mandos/inventario.py` e `mandos/arquivos.py`: leitura estática segura (sem seguir symlinks, com limites de tamanho, ignorando diretórios de build/dependências).
- `mandos/normas/<versao>/`: `regras.json` (gates e metadados), `regras_estaticas.json`, `norma.md` e `checklist.md`.

## Invariantes de segurança

1. **Nada do repositório analisado é executado.** Snapshots usam `git archive`/cópia segura; a análise apenas lê texto e manifests. Não há `pip install`, execução de testes, hooks ou scripts do projeto.
2. **Leitura somente para fora do snapshot.** Symlinks não são seguidos; arquivos fora do snapshot, binários e arquivos acima do limite de texto são ignorados.
3. **Integridade do snapshot.** O `tree_hash` cobre diretórios, arquivos regulares (com bit executável e SHA-256 do conteúdo) e destinos de symlinks, em ordem determinística, excluindo `.git`.
4. **Assinatura cobre o conteúdo completo.** O JSON canônico inclui todos os campos do certificado, inclusive `gates` com G6 atendido, e exclui apenas a própria `assinatura`. Qualquer alteração posterior invalida a verificação.
5. **Chave privada nunca sai do diretório de configuração.** Chaves ficam em `${XDG_CONFIG_HOME:-~/.config}/mandos/chaves/` (`privada.pem` com modo 0600, `publica.pem`, `fingerprint`); a chave privada não é gravada em runs, certificados ou logs.
6. **Persistência atômica.** JSONs são escritos com `mkstemp` + `fsync` + `os.replace`, criando diretórios anteriores, com permissão 0600 por padrão.
7. **Gates bloqueiam a emissão.** Se G1–G5 não estiverem atendidos, `mandos emitir` falha com a lista de pendências; a aba Emissão da GUI exibe as mesmas pendências e desabilita o botão, além de a ferramenta bloquear. G6 só é marcado atendido no momento da emissão, antes de assinar.
8. **Revisão humana explícita também na GUI.** A GUI nunca preenche revisor, decisão ou justificativa automaticamente, nunca aprova/assina sem clique explícito e nunca gera chaves silenciosamente ou exibe a chave privada.

## Limites de confiança

O certificado é uma **autodeclaração verificável da equipe**: comprova que o processo descrito foi executado e que o certificado não foi alterado após a assinatura. Não comprova ausência de defeitos, nem substitui auditoria independente. Veja `docs/limitacoes.md`.

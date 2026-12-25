# Exemplo de validação ponta a ponta

Este documento registra uma execução real do fluxo do Mandos sobre o repositório local **Faxina** (`/home/bruno/Projetos/Faxina`) em 2026-12-25. A run de demonstração fica no diretório XDG local do operador (`~/.local/share/mandos/runs/run-demo-faxina/`) e **não é versionada no Git**, assim como certificados e chaves.

## 1. Snapshot

```bash
python3 -m mandos snapshot --repo /home/bruno/Projetos/Faxina --run-id run-demo-faxina
```

Resultado observado:

| Campo | Valor |
| --- | --- |
| `run_id` | `run-demo-faxina` |
| `repo_url` | `file:///home/bruno/Projetos/Faxina` |
| `ref` | `HEAD` |
| `commit` | `d01b07ed04b90905b95fa3afe258d03b6c4b6699` |
| `tree_hash` | `b875fb0c8816802aa75ce6f00b41efcbf3bbe3c6f8f6c74a1419ee55727835b2` |
| Arquivos | 176 |
| Linguagens | `bash`, `markdown`, `python`, `yaml` |
| Dependências | 0 manifestos reconhecidos |

## 2. Análise estática

```bash
python3 -m mandos analisar --repo run-demo-faxina
```

Resultado: **21 achados** (8 de risco privilegiado/`sudo`, 12 de possível TOCTOU/symlink e 1 de escrita previsível), 0 lacunas e 0 itens de rastreabilidade (o snapshot não contém documentos de requisitos/ADRs/prompts). Documentação como `README.md` e `docs/` não gerou achados por conter exemplos ilustrativos.

## 3. Status dos gates

```bash
python3 -m mandos revisar run-demo-faxina --status
```

| Gate | Estado | Observação |
| --- | --- | --- |
| G1 | ATENDIDO | `tree_hash` SHA-256 válido |
| G2 | ATENDIDO | inventário e análise executados |
| G3 | PENDENTE | aguarda registro/confirmação humana de requisitos, ADRs ou prompts |
| G4 | PENDENTE | aguarda confirmação humana da rastreabilidade |
| G5 | PENDENTE | aguarda decisão humana para os 21 achados e confirmação |
| G6 | PENDENTE | aguarda emissão assinada |

A tentativa de emitir sem a revisão humana é bloqueada corretamente:

```bash
python3 -m mandos emitir --run-id run-demo-faxina --emissor "Equipe Faxina"
```

Saída resumida: `Erro: Emissão bloqueada: gates obrigatórios não atendidos: G3 ...; G4 ...; G5 ...` (exit code 1).

## 4. Revisão humana e emissão

A revisão dos achados e as confirmações de G3/G4/G5 devem ser feitas por uma pessoa identificada, de forma interativa:

```bash
python3 -m mandos revisar run-demo-faxina --revisor "<Nome da pessoa revisora>"
```

ou por arquivo JSON contendo `revisor`, `decisoes`, `confirmacoes` e, se necessário, `registros` manuais (ver `docs/fluxo-revisao.md`).

Depois da revisão completa, a pessoa revisora gera a chave (se ainda não existir) e emite:

```bash
python3 -m mandos chave gerar
python3 -m mandos emitir --run-id run-demo-faxina --emissor "Equipe Faxina" --pdf
python3 -m mandos verificar run-demo-faxina --caminho ~/.local/share/mandos/runs/run-demo-faxina/certificado-mandos.json
```

O teste negativo de adulteração consiste em alterar qualquer campo do JSON emitido e rodar novamente `mandos verificar`: o comando deve retornar exit code 1 com `assinatura_invalida`. Esse comportamento é coberto pela suíte automatizada (`testes/test_cli_e2e.py`).

> Observação: neste exemplo, a emissão assinada não foi executada automaticamente porque a Norma Mandos exige revisão humana identificada; nenhum agente de IA preenche decisões ou assina em nome de uma pessoa.

# AGENTS.md

Mandos é uma CLI/biblioteca Python (>=3.12) em português para snapshots reproduzíveis de repositórios, análise estática somente leitura, revisão humana explícita e certificados JSON assinados com Ed25519, com GUI desktop opcional em GTK 3. Mantenha código, saída de CLI/GUI, mensagens de erro e documentação em português (`docs/`, `README.md` é exceção explícita: permanece em inglês).

## Execução e verificação

- Rodar da raiz sem instalar: `python3 -m mandos <cmd>` (entry point `mandos.cli:main`).
- Dependência declarada: `cryptography>=43` em `pyproject.toml` (usada por `mandos/chaves.py` e `mandos/modelo.py`).
- Dependência opcional da GUI: GTK 3 + PyGObject do sistema (sem `libadwaita`). Não adicionar `PyGObject` às dependências obrigatórias; a CLI deve funcionar sem `gi`.
- Verificação completa: `bash ferramentas/rodar-testes.sh` (roda `python3 -m compileall -q mandos` + `python3 -m unittest discover -s testes -v`) ou `python3 -m unittest discover -s testes -v`. Inclui teste de fumaça condicional da GUI via `broadwayd` (pulado se GTK 3/PyGObject/broadwayd faltarem).
- A suíte é `unittest`, sem rede, com `tempfile.TemporaryDirectory`, XDG isolado (`XDG_DATA_HOME`, `XDG_CONFIG_HOME`) e repositórios Git sintéticos criados com `git init`; não usa pytest/ruff/mypy.
- Gerar site estático: `python3 ferramentas/gerar-site.py` (escreve em `site/`).
- Fluxo manual ponta a ponta: `snapshot` → `analisar` → `revisar --status`/`revisar`/`revisar --decisoes` → `chave gerar` → `emitir [--pdf]` → `verificar`; na GUI, `python3 -m mandos gui [--run-id <id>]` cobre o mesmo fluxo.

## Estado e efeitos colaterais

- Runs ficam em `${XDG_DATA_HOME:-~/.local/share}/mandos/runs/<run_id>/run.json` (além de `<run_id>/repo/` extraído, exceto `--inventario-only` em caminho local). Nunca versionar runs ou certificados gerados (`mandos-certificado/`, `certificado-mandos/`, `certificado-*.json` estão no `.gitignore`).
- Chaves Ed25519 ficam em `${XDG_CONFIG_HOME:-~/.config}/mandos/chaves/` (`privada.pem` modo 0600, `publica.pem`, `fingerprint`). Não há geração silenciosa de chave temporária; chave privada ausente falha com mensagem orientando `mandos chave gerar`/`--chave`.
- O certificado padrão é gravado em `<run_dir>/certificado-mandos.json`; PDF opcional via `--pdf [caminho]` (sem caminho, ao lado do JSON).
- `snapshot --repo` considera caminho local somente se for absoluto e existente; qualquer outro valor vai para `git clone --bare` (requer `git` e credenciais locais; nunca armazena tokens). `--output/-o` define o diretório da run; `--run-id`/`MANDOS_RUN_ID` definem o ID; `--inventario-only` em local não copia o repositório e aponta `snapshot_dir` para o caminho original.
- Escritas de estado/JSON usam `utilitarios.escrever_json_atomico`/`escrever_bytes_atomico` (mkstemp + fsync + os.replace + mkdir + modo 0600). `modelo.salvar_json_atomico` é apenas compatibilidade delegando para o utilitário.
- Runs podem ser referenciadas por ID completo, prefixo único ou caminho para a pasta/`run.json`; `selecionar_run()` sem argumento retorna a mais recente por `criado_em`.
- A GUI não cria estado paralelo: lê/grava as mesmas runs em XDG e usa as mesmas chaves; a lista lateral varre apenas `${XDG_DATA_HOME}/mandos/runs/`, então runs com `--output` fora do XDG ficam editáveis na sessão mas não aparecem na lista após reiniciar. A GUI nunca gera chave automaticamente, nunca exibe a chave privada e nunca preenche revisor/decisão/justificativa sozinha (nem com o usuário do SO).

## Arquitetura e invariantes

- `mandos/cli.py`: argparse com subcomandos `snapshot`, `analisar`, `revisar`, `emitir`, `verificar`, `chave`, `norma` e `gui`; `main(argv=None) -> int` captura erros e retorna código 0/1 (130 em `KeyboardInterrupt`). `cmd_gui` importa `mandos.gui.main` tardiamente.
- `mandos/servicos.py`: helpers de alto nível compartilhados por CLI e GUI — `resolver_pdf_path`, `emitir_run`, `reemitir_run`, `caminho_certificado_da_run`. Não duplique regras de emissão/reemissão/caminho de certificado na GUI.
- `mandos/gui/`: GUI opcional GTK 3, carregada só por `mandos gui`. `__init__.py` expõe `main(run_id=None)` com importação tardia e mensagem de instalação sem PyGObject/GTK; `aplicacao.py` cria `Gtk.Application` (`NON_UNIQUE`) e valida display; `_gtk.py` centraliza `gi.require_version("Gtk", "3.0")`; `janela.py` concentra janela principal, lista de runs, faixa de gates, campo revisor, guarda de ocupado, tarefas em `threading.Thread` com retorno via `GLib.idle_add`, feedback em `Gtk.InfoBar` e recarga do disco após cada mutação; `telas/` contém `resumo.py`, `achados.py`, `revisao.py` e `emissao.py`; `dialogos.py` contém snapshot, verificação, chaves e norma; `widgets.py` só usa widgets nativos/classes semânticas do tema (sem paleta fixa); `controladores.py` tem lógica sem GTK (estados derivados de `normas.avaliar_gates`, filtros de achados, validações de revisor/decisão/confirmação/registro/emissão e formatação). A GUI não executa código do repositório e não duplica regras de gates/validação do núcleo.
- `mandos/snapshot.py`: clone bare temporário + `git archive` com extração segura (valida path traversal e symlinks), ou cópia segura para diretório comum; `_tree_hash` é SHA-256 determinístico de diretórios/arquivos regulares (bit executável + SHA-256 do conteúdo)/symlinks, ordenado por caminho, excluindo `.git`. Nenhum hook/script do repositório é executado.
- `mandos/analise.py` + `mandos/papeis/`:
  - `Aule`/`Aulë` (`aulie.py`): inventário e artefatos (requisitos, ADRs, prompts, documentação);
  - `Orome`/`Oromë` (`orome.py`): regras estáticas versionadas (`regras_estaticas.json`), gera `Evidencia` com `regra_id`, `regra_versao`, `origem`, `evidencia_raw`, `hash_arquivo`;
  - `Vaire`/`Vairë` (`vaire.py`): rastreabilidade conservadora (só liga IDs realmente encontrados em código/teste/doc), lacunas e estrutura de decisões.
  - `mandos/papeis/mandos.py` foi removido; o selo vive apenas em `mandos/core.py`.
- `mandos/normas.py`: carrega normas embarcadas de `mandos/normas/<semver>/` (maior versão = atual), avalia G1–G5 dinamicamente e G6 a partir de `run.emissao.gates.G6` + `fingerprint` + `assinatura_tipo == "ed25519-local"`. `avaliar_gates` retorna dict com `G1..G6` (`obrigatorio`, `descricao`, `atendido`, `evidencias`, `pendencia`). `revisao.gates` guarda um retrato derivado atualizado em análise/revisão/emissão. Para mudar regras, crie uma nova pasta de versão; não edite versões publicadas (ex.: `0.1.0`). `norma --ver` não é mais hardcoded.
- `mandos/revisao.py`: `aplicar_revisao` faz merge atômico em `run.revisao` (decisões por achado, confirmações `registros`/`rastreabilidade`/`achados`, registros manuais, observações), exige revisor humano + justificativa, rejeita achado inexistente e limpa `emissao` (movendo para `emissoes_anteriores`) quando a revisão muda. Interativo salva incrementalmente e retoma pulando o que já foi decidido/confirmado; se não houver artefatos, oferece registros manuais.
- `mandos/modelo.py`: única classe `CertificadoMandos` (esquema `mandos-certificado-0.1.0`), `Evidencia`, `DecisaoHumana`, `to_json_canonico` (todos os campos exceto `assinatura`, chaves ordenadas, UTF-8, achados/decisões ordenados), `assinar` (Ed25519, embute PEM público + fingerprint SHA-256 de DER SPKI), `from_dict` com validação dos campos obrigatórios.
- `mandos/core.py`: `Mandos.emitir` bloqueia se G1–G5 pendentes, marca G6 atendido antes de assinar, gera PDF (se pedido) antes de gravar JSON, registra emissão e histórico; `verificar_certificado_json` distingue `arquivo_nao_encontrado`, `json_invalido`, `certificado_invalido`, `campos_faltando`, `campos_obrigatorios_vazios`, `esquema_desconhecido`, `norma_desconhecida`, `tree_hash_invalido`, `run_divergente`, `certificado_revogado`, `expirado`, `gates_pendentes`, `chave_desconhecida`, `assinatura_invalida`.
- `mandos/pdf.py`: gerador PDF 1.4 mínimo só com stdlib (A4, Helvetica/WinAnsi, múltiplas páginas); PDF é representação legível, validade está no JSON canônico.
- `mandos/normas/0.1.0/`: `regras.json` (G1–G6 + `esquema_certificado`, `ferramenta_minima`, `changelog`), `regras_estaticas.json`, `norma.md`, `checklist.md`.
- `site/` é gerado por `ferramentas/gerar-site.py`; `docs/` contém arquitetura, fluxo de revisão, certificado, norma, limitações, interface gráfica e guia de uso. `README.md` em inglês é intencional.
- Testes da GUI: `test_controladores.py` (sem GTK), `test_gui_importacao.py` (não importa `gi` cedo, mensagem sem PyGObject, falha amigável sem display) e `test_gui_smoke.py` (fumaça condicional com `broadwayd` em runtime/XDG temporários, sem janela no display do usuário). `test_servicos.py` cobre os helpers compartilhados.

## Armadilhas conhecidas / cuidados

- `verificar_certificado_json` precisa conferir o `to_json_canonico` reconstruído a partir do JSON carregado; não inclua `assinatura` no canônico nem altere campos após assinar.
- Não reintroduza assinatura baseada só em SHA-256 nem segunda classe `CertificadoMandos`.
- Não use `escrever_json_atomico` com modo 0644 para estado sensível; o padrão é 0600 (cache de norma usa 0644 intencionalmente).
- `snapshot._extrair_tar_seguro` rejeita hardlinks, symlinks absolutos e links que escapam da raiz; preserve essas validações.
- `Orome.analisar_repo` ignora linhas de comentário `#` (exceto shebang), pula documentação (`.md`, `.rst`, `.txt`, etc.) por padrão (regra pode usar `incluir_documentacao`/`extensoes`) e lê somente texto limitado via `arquivos.ler_texto_seguro`; não execute código do repositório em nenhuma fase.
- Em testes, isolar sempre `XDG_DATA_HOME`/`XDG_CONFIG_HOME` (ver `testes/apoio.py`) e não depender de rede. No teste de fumaça, isolar também `XDG_RUNTIME_DIR` e encerrar `broadwayd` em `finally`; nunca abrir janela no display real durante a suíte.
- Na GUI, nunca chamar `aplicar_revisao` sem repassar o revisor digitado no topo (o validador da tela não substitui a exigência do núcleo); operações demoradas devem rodar fora da thread GTK e atualizar widgets só via `GLib.idle_add`; não reintroduza cores fixas/tema próprio nem importe `gi` no pacote `mandos.gui` durante importação normal.
- Commits pequenos e push somente após confirmação do usuário.

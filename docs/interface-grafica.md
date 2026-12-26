# Interface gráfica GTK 3

O Mandos oferece uma interface gráfica opcional em **GTK 3 + PyGObject** para o fluxo completo de snapshot, análise estática, revisão humana, emissão, verificação, chaves e normas, sem alterar o comportamento da CLI nem duplicar regras de gates ou validação.

A GUI usa apenas widgets nativos do GTK 3 e as classes semânticas do tema do sistema (`suggested-action`, `destructive-action`, `dim-label`, `error`, `title`, `heading`). Não há paleta fixa, tema próprio nem dependência de libadwaita/GTK 4: cores, fontes e ícones acompanham o tema claro/escuro e as configurações de acessibilidade da sessão.

## Requisitos e instalação

A interface gráfica não é dependência obrigatória. A CLI funciona sem PyGObject; importar `mandos` ou `mandos.cli` não carrega `gi`.

Para usar `mandos gui`, instale GTK 3 e PyGObject pelos pacotes da distribuição:

- Debian/Ubuntu: `python3-gi` e `gir1.2-gtk-3.0`
- Fedora: `python-gobject` e `gtk3`
- Arch: `python-gobject` e `gtk3`

O Mandos não instala dependências do sistema automaticamente e não exige `libadwaita`.

```bash
python3 -m mandos gui
python3 -m mandos gui --run-id run-demo
```

Se GTK/PyGObject não estiverem disponíveis, o comando falha com código de saída `1` e uma mensagem de orientação de instalação. Se não houver display gráfico (`DISPLAY`/`WAYLAND_DISPLAY`), a falha também é amigável e orienta a abrir em uma sessão gráfica.

### Instalação facilitada e atalho no menu de aplicativos

Na raiz do repositório, o script abaixo prepara o ambiente e cria o atalho integrado ao sistema:

```bash
./scripts/instalar-gui.sh
```

O script não usa `sudo` nem instala pacotes do sistema. Ele:

1. verifica Python 3.12+, `git` (apenas avisa se ausente) e GTK 3 + PyGObject;
2. cria ou atualiza `.venv` com `--system-site-packages`, para que o venv enxergue o `gi` do sistema;
3. instala o Mandos em modo editável, compila o pacote e valida `mandos --version` e a importação da GUI;
4. cria o lançador `~/.local/bin/mandos-gui`;
5. instala o ícone em `${XDG_DATA_HOME:-~/.local/share}/icons/hicolor/scalable/apps/mandos.svg`;
6. gera `${XDG_DATA_HOME:-~/.local/share}/applications/mandos.desktop` e atualiza o banco de aplicativos quando `update-desktop-database` está disponível.

Depois do script, procure **Mandos** no menu de aplicativos ou execute `~/.local/bin/mandos-gui`. Opções úteis: `--sem-atalho` prepara só o venv e a instalação; `--recriar-venv` recria o `.venv`; `--remover` remove lançador, ícone e entrada do menu; `--ajuda` mostra a ajuda. A CLI pelo venv fica disponível em `.venv/bin/mandos`.

## Janela principal

- **Barra de título (HeaderBar)**: ações “Novo snapshot” (`Ctrl+N`), “Verificar certificado”, “Chaves” e “Norma”, além de indicador de tarefa em andamento.
- **Barra lateral**: execuções salvas em `${XDG_DATA_HOME:-~/.local/share}/mandos/runs/`, com repositório, ID, data e estado; botão de recarregar (`F5`) e atalho para criar snapshot.
- **Cabeçalho da execução**: repositório, ID, ref/commit/`tree_hash`, botão “Analisar”/“Reanalisar”, faixa clicável de gates G1–G6 e campo **Pessoa revisora**.
- **Abas**: “Resumo”, “Achados”, “Revisão” e “Emissão”.
- **Barra de feedback global**: informa sucesso, avisos e erros das operações.

### Estados da execução

O estado exibido na lista é derivado de `normas.avaliar_gates` e do histórico da run, nunca de um campo editável à mão:

| Estado | Significado |
| --- | --- |
| Sem snapshot | A run não tem `tree_hash` válido |
| Sem análise | Snapshot criado, mas análise estática ainda não executada |
| Aguardando revisão | Análise concluída e nenhuma atividade de revisão registrada |
| Em revisão | Já existe revisor/decisão/confirmação/registro, mas G1–G5 ainda não estão todos atendidos |
| Emissão invalidada | Havia certificado, mas uma nova análise/revisão o arquivou em `emissoes_anteriores` |
| Pronta para emitir | G1–G5 atendidos e G6 ainda pendente |
| Emitida | Certificado vigente com G6 atendido |

Clicar em um gate na faixa superior mostra descrição, estado, evidências e pendência calculados pela ferramenta (`normas.avaliar_gates`).

### Pessoa revisora

O campo “Pessoa revisora” fica acima das abas da run e é obrigatório para qualquer gravação de decisão, confirmação ou registro manual.

- Nunca é preenchido automaticamente com o usuário do sistema operacional.
- Ao trocar de execução, carrega apenas o valor já salvo em `run.revisao.revisor`, se existir.
- Se estiver vazio ou só com espaços, a interface mostra um erro explícito e não grava nada.
- O nome é validado novamente pela ferramenta (`revisao.aplicar_revisao`), que também exige justificativa nas decisões/confirmações.

## Abas

### Resumo

Mostra identificação da run, snapshot (ref, commit, `tree_hash`, diretório), norma, inventário, artefatos detectados, contagens de achados/lacunas/rastreabilidade, decisões, registros manuais, pessoa revisora, lacunas e histórico de eventos.

### Achados

- Filtros por busca textual (descrição, arquivo, regra, evidência, origem; sem diferenciar maiúsculas/acentos), severidade, tipo e estado da decisão.
- Lista de achados com ID, severidade, tipo, local e decisão atual.
- Painel de detalhe com arquivo/linha, descrição, regra/origem/versão, evidência bruta e decisão existente.
- Formulário de decisão com combo que inicia no placeholder **“Selecione uma decisão…”** (nunca escolhe uma decisão real automaticamente para achado pendente), severidade ajustada opcional e justificativa obrigatória.
- O botão “Salvar decisão” chama `revisao.aplicar_revisao` com a pessoa revisora do topo; a run é recarregada do disco e os gates são recalculados.

Rascunhos de formulário não são gravados até o clique explícito em salvar.

### Revisão e gates

Reúne o que a CLI faz em `revisar`:

- **G3 — registros**: lista artefatos (requisitos, ADRs, prompts) encontrados pela análise, permite cadastrar registros manuais (`requisito`, `adr`, `prompt`) e confirmar o gate com justificativa.
- **G4 — rastreabilidade**: exibe a matriz requisito ↔ código ↔ teste ↔ documentação e permite confirmar a revisão humana com justificativa.
- **G5 — achados**: mostra contagens por decisão e pendências do gate, atalho para a aba Achados e confirmação humana com justificativa.
- **Observações da revisão**: texto opcional salvo incrementalmente.

Cada bloco salva separadamente via `revisao.aplicar_revisao`; o estado exibido vem sempre de `avaliar_gates`. Desmarcar uma confirmação e salvar revoga o atendimento do gate correspondente.

### Emissão

- Mostra pendências de G1–G5 e mantém o botão “Emitir certificado” desabilitado enquanto houver pendência (a ferramenta também bloqueia).
- Exibe o certificado vigente, se existir, com emissor, revisor, norma, ferramenta, fingerprint, data e caminhos JSON/PDF, além de atalho para verificar.
- Campos: emissor (padrão `"equipe"`), norma da run, chave privada alternativa opcional, saída JSON opcional, PDF opcional e caminho do PDF.
- Não cria chaves silenciosamente: se não houver chave local, orienta a abrir “Chaves” ou informar uma chave privada.
- Se já houver emissão, pede confirmação explícita antes de emitir novamente; a emissão anterior é preservada em `emissoes_anteriores`.
- A emissão ocorre em thread de trabalho e chama `servicos.emitir_run`, compartilhado com a CLI.

## Diálogos

### Novo snapshot

Solicita repositório (caminho local absoluto ou URL Git), ref opcional, run ID opcional, diretório de saída opcional, “Apenas inventário” (caminho local) e “Executar análise estática ao concluir” (marcado por padrão).

O snapshot e a análise opcional rodam fora da thread principal. Se o snapshot for criado e a análise falhar, a run é selecionada e o snapshot permanece válido, com aviso separado do erro de análise. Nenhum hook/script do repositório é executado.

### Verificar certificado

Aceita caminho do JSON, chave pública opcional e run esperada opcional; pode preencher o certificado da run selecionada. Chama `core.verificar_certificado_json` em segundo plano e mostra resultado semântico:

- válido: ícone/estado de sucesso e dados do certificado;
- inválido: ícone/estado de erro, `status` retornado pela ferramenta e motivo (por exemplo `assinatura_invalida`, `expirado`, `gates_pendentes`, `run_divergente`).

### Chaves

Lista chaves locais com caminho privado/público e fingerprint, sem nunca exibir o conteúdo da chave privada. A geração de um novo par Ed25519 é sempre explícita; se já existir chave, exige confirmação de sobrescrita (ação destrutiva). As chaves ficam em `${XDG_CONFIG_HOME:-~/.config}/mandos/chaves/` com `privada.pem` em modo `0600`.

### Norma

- Exibe versão atual, versões embarcadas, nome, data de publicação, esquema do certificado, ferramenta mínima e regras (gates) da versão escolhida em um seletor.
- “Consultar atualização” roda `normas.verificar_atualizacao` em segundo plano; em falha de rede mostra o modo offline e o cache local, sem interromper o uso.
- “Reemitir certificado” lista runs e versões de norma e usa `servicos.reemitir_run`; o novo JSON é gravado como `certificado-mandos-<versao>.json` na pasta da run, a emissão anterior fica em `emissoes_anteriores` e os arquivos antigos não são apagados.

## Regras de revisão humana

A GUI preserva as mesmas garantias da CLI:

- nunca preenche revisor, decisão ou justificativa automaticamente;
- nunca aprova, confirma gate ou assina sem clique explícito de uma pessoa identificada;
- não usa o nome de usuário do sistema operacional como revisor;
- não cria chave temporária nem silenciosa;
- não executa código, testes, builds ou hooks do repositório analisado;
- não duplica regras de gate: sempre consulta `normas.avaliar_gates` e as regras da ferramenta;
- não exibe conteúdo de chave privada.

## Tarefas em segundo plano e bloqueios

Operações potencialmente demoradas (snapshot, análise, análise ao concluir snapshot, emissão, reemissão, verificação de certificado e consulta de atualização da norma) rodam em `threading.Thread` e retornam à thread principal via `GLib.idle_add`.

Enquanto uma tarefa está ativa:

- ações do cabeçalho e o painel principal ficam desabilitados;
- a janela mostra spinner e descrição da operação;
- tentar fechar a janela é bloqueado com aviso;
- diálogos que iniciam tarefas desabilitam seus próprios controles até a conclusão.

Após qualquer alteração (decisão, confirmação, registro, observação, análise, emissão ou reemissão), a GUI recarrega a run do disco antes de atualizar as telas, preservando quando possível a aba selecionada, filtros e o achado selecionado.

## Atalhos

| Atalho | Ação |
| --- | --- |
| `Ctrl+N` | Abrir diálogo de novo snapshot |
| `F5` | Recarregar execuções e a run selecionada do disco |
| `Esc` | Fechar diálogos abertos |

## Estrutura do código

- `mandos/gui/__init__.py`: `main()`, importação tardia e mensagem amigável sem GTK.
- `mandos/gui/aplicacao.py`: `Gtk.Application` não única e verificação de display.
- `mandos/gui/_gtk.py`: único ponto que executa `gi.require_version("Gtk", "3.0")`.
- `mandos/gui/janela.py`: janela principal, lista de runs, faixa de gates, revisor, tarefas, feedback e navegação.
- `mandos/gui/telas/`: telas `resumo.py`, `achados.py`, `revisao.py` e `emissao.py`.
- `mandos/gui/dialogos.py`: snapshot, verificação, chaves e norma.
- `mandos/gui/widgets.py`: auxiliares nativos de widgets e diálogos de arquivo/confirmação.
- `mandos/gui/controladores.py`: lógica de apresentação sem GTK (estados, filtros, validações e formatação), testável sem display.

A lógica compartilhada de emissão, reemissão e localização de certificado vive em `mandos/servicos.py`, usado tanto pela CLI quanto pela GUI.

## Testes

- `testes/test_controladores.py`: testa estados, filtros, validações e formatação sem importar GTK.
- `testes/test_gui_importacao.py`: garante que importar `mandos.cli`/`mandos.gui` não carrega `gi`, que a ausência de PyGObject gera mensagem de instalação e que `mandos gui` sem display falha de forma amigável.
- `testes/test_gui_smoke.py`: teste de fumaça condicional que inicia `broadwayd` isolado (display virtual, sem janela no ambiente do usuário), executa a janela em subprocesso com XDG temporário e verifica carregamento de run, gates, revisão de achado, confirmação G5, abas e diálogos. É pulado automaticamente se GTK 3, PyGObject ou `broadwayd` não estiverem disponíveis.

## Limitações conhecidas

- A lista lateral mostra runs salvas no diretório XDG; uma run criada com diretório de saída personalizado fora do XDG é exibida e editável na sessão, mas não aparece na lista lateral ao reiniciar.
- A interface depende do tema/ícones do ambiente gráfico; não há tema próprio nem pacote Flatpak nesta fase. O atalho `.desktop` no menu de aplicativos é criado localmente por `scripts/instalar-gui.sh`.
- Não há edição de regras estáticas, exclusão de runs, revogação pela GUI nem múltiplas janelas coordenadas; essas operações continuam disponíveis apenas pelos arquivos/CLI quando aplicável.

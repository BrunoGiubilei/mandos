# Guia de uso da interface gráfica

Este guia percorre o fluxo completo do Mandos pela interface gráfica (`mandos gui`) e indica o comando equivalente da CLI. Para instalar os requisitos do GTK e entender a organização das telas, veja `docs/interface-grafica.md`.

## Antes de começar

- Python 3.12 ou superior, `cryptography>=43` e `git` no `PATH` (como na CLI).
- Para a GUI: GTK 3 e PyGObject instalados pelos pacotes da distribuição (por exemplo `python3-gi` e `gir1.2-gtk-3.0`).
- Um display gráfico (X11 ou Wayland) com tema claro ou escuro do sistema; o Mandos acompanha o tema.
- O Mandos não executa código, testes, builds ou hooks do repositório analisado, nem na GUI.

Para preparar o ambiente, instalar o Mandos e criar o atalho no menu de aplicativos na raiz do repositório:

```bash
./scripts/instalar-gui.sh
```

O script não usa `sudo` nem instala pacotes do sistema; ele cria `.venv` com acesso ao GTK do sistema, instala o projeto em modo editável, cria o lançador `~/.local/bin/mandos-gui` e gera `~/.local/share/applications/mandos.desktop`. Depois procure **Mandos** no menu de aplicativos. Para usar só o venv, execute `--sem-atalho`; para remover o lançador e o atalho, execute `--remover`; para ver as opções, `--ajuda`. Detalhes em `docs/interface-grafica.md`.

Também é possível abrir a interface diretamente com:

```bash
python3 -m mandos gui
# ou já selecionando uma run:
python3 -m mandos gui --run-id <run-id>
```

Se preferir a CLI, os mesmos dados em disco são usados pelas duas interfaces; uma run criada na CLI aparece na lista lateral da GUI e vice-versa.

## 1. Criar um snapshot

Na janela principal, clique em **Novo snapshot** (`Ctrl+N`).

1. Informe o **Repositório**: um caminho local absoluto existente (por exemplo `/home/pessoa/projeto`) ou uma URL Git (por exemplo `git@github.com:org/projeto.git`). O botão “Escolher pasta…” só seleciona caminhos locais; digite URLs manualmente.
2. Opcionalmente informe **Ref** (branch, tag ou hash; padrão `HEAD`), **Run ID** e **Diretório de saída**. Sem diretório de saída, a run fica em `${XDG_DATA_HOME:-~/.local/share}/mandos/runs/<run-id>`.
3. Marque **Apenas inventário** somente para caminho local, se não quiser copiar o repositório para a run.
4. Deixe **Executar análise estática ao concluir** marcado para já gerar achados, lacunas e rastreabilidade.
5. Clique em **Criar snapshot**.

O snapshot e a análise opcional rodam em segundo plano; a janela fica bloqueada com indicador de progresso e não pode ser fechada até terminar. Ao concluir, a run é selecionada. Se o snapshot for criado mas a análise falhar, a run permanece utilizável e um aviso separado informa o erro; você pode executar “Analisar” depois.

Equivalente na CLI:

```bash
python3 -m mandos snapshot --repo /caminho/absoluto/ou/url
python3 -m mandos analisar --repo <run-id>
```

## 2. Selecionar a execução e entender os gates

Na lista **Execuções** à esquerda, cada run mostra repositório, ID, data e estado. Clique para selecioná-la; pressione `F5` para recarregar a lista e os dados do disco.

No topo da run aparecem:

- repositório, ID, ref, commit e `tree_hash`;
- botão **Analisar** ou **Reanalisar**;
- faixa de gates **G1–G6**: clique em cada gate para ver descrição, evidências e pendência;
- campo **Pessoa revisora**.

Os estados possíveis são: “Sem snapshot”, “Sem análise”, “Aguardando revisão”, “Em revisão”, “Emissão invalidada”, “Pronta para emitir” e “Emitida”. Eles são derivados dos gates e do histórico, não editáveis manualmente.

Se a run já tiver uma emissão e você clicar em **Reanalisar**, a interface pede confirmação avisando que a emissão vigente será invalidada e preservada em `emissoes_anteriores`. A análise também roda em segundo plano.

## 3. Informar a pessoa revisora

Antes de salvar qualquer decisão, confirmação ou registro manual, digite seu nome no campo **Pessoa revisora** no topo da run. O Mandos:

- nunca usa o nome de usuário do sistema como revisor;
- não preenche o campo automaticamente;
- exige o nome em toda gravação e mostra um erro explícito se estiver vazio;
- mantém o valor ao recarregar a mesma run e carrega o revisor salvo ao trocar de run.

O nome digitado só é persistido quando você salva uma decisão, confirmação, registro ou observação.

## 4. Revisar achados

Abra a aba **Achados**.

1. Use a busca e os filtros de severidade, tipo e estado para localizar um achado. A busca ignora acentos e maiúsculas/minúsculas e considera descrição, arquivo, regra, evidência e origem.
2. Clique em um achado na lista. O painel direito mostra arquivo:linha, descrição, regra/origem/versão, evidência bruta e a decisão já registrada, se houver.
3. No formulário, escolha explicitamente uma **Decisão** no combo — ele começa em “Selecione uma decisão…” para achados pendentes. As opções são Confirmado, Risco aceito, Falso positivo e Pendente.
4. Opcionalmente ajuste a **Severidade** (manter, baixa, média ou alta).
5. Escreva a **Justificativa** (obrigatória).
6. Clique em **Salvar decisão**.

A decisão é gravada via `revisao.aplicar_revisao` com o revisor do topo, a run é recarregada do disco e os gates são recalculados. Se a run tinha emissão, ela é invalidada e arquivada, com aviso na barra de feedback. Alterações não salvas no formulário são preservadas em recargas da mesma run enquanto o mesmo achado permanece selecionado, mas são descartadas ao trocar de achado e nunca são gravadas sem o clique em salvar.

Equivalente na CLI:

```bash
python3 -m mandos revisar <run-id>
# ou de forma não interativa com --decisoes arquivo.json
```

## 5. Confirmar registros, rastreabilidade e achados (G3–G5)

Abra a aba **Revisão**. Cada bloco pode ser salvo separadamente e mostra o estado atual do gate.

### G3 — Registros de requisitos, ADRs e prompts

1. Confira os artefatos detectados pela análise (requisitos, ADRs, prompts).
2. Se o snapshot não tiver artefatos ou você quiser registrar algo adicional, preencha **Tipo** (Requisito, ADR ou Prompt), **Referência** (obrigatória) e **Descrição** (opcional), e clique em **Adicionar registro**.
3. Marque a caixa de confirmação do G3, escreva a justificativa e clique em **Salvar confirmação**.

O G3 só é atendido quando há ao menos um artefato detectado ou registro manual **e** a confirmação humana está marcada com revisor e justificativa.

### G4 — Matriz de rastreabilidade

1. Revise a tabela requisito ↔ código ↔ teste ↔ documentação.
2. Marque a confirmação do G4, justifique e salve.

### G5 — Achados, decisões e riscos aceitos

1. Confira as contagens por decisão e as pendências exibidas; use **Ir para Achados** para decidir achados faltantes.
2. Com todos os achados decididos, marque a confirmação do G5, justifique e salve.

### Observações da revisão

Digite observações gerais, se desejar, e clique em **Salvar observações**. Esse campo também exige revisor preenchido.

Desmarcar uma confirmação e salvar revoga o atendimento do gate. Toda gravação exige justificativa quando aplicável e é validada novamente pela ferramenta.

## 6. Gerenciar chaves Ed25519

Clique em **Chaves** na barra de título (ou em **Gerenciar chaves** na aba Emissão).

- O diálogo lista chaves locais com caminhos e fingerprint. O conteúdo da chave privada nunca é exibido.
- **Gerar novo par Ed25519** cria `privada.pem` (modo `0600`), `publica.pem` e `fingerprint` em `${XDG_CONFIG_HOME:-~/.config}/mandos/chaves/`.
- Se já existir chave, a interface pede confirmação antes de sobrescrever, pois a chave antiga será perdida.
- A emissão nunca gera chave silenciosamente nem cria chave temporária.

Equivalente na CLI:

```bash
python3 -m mandos chave gerar
python3 -m mandos chave listar
```

## 7. Emitir o certificado (JSON e PDF opcional)

Abra a aba **Emissão**.

1. Se qualquer um dos gates G1–G5 estiver pendente, o quadro **Pendências para emissão** lista o que falta e o botão **Emitir certificado** fica desabilitado (a ferramenta também bloquearia).
2. Confira a norma exibida e a chave local detectada.
3. Ajuste o **Emissor** (padrão `"equipe"`), se necessário. O revisor vem da revisão salva.
4. Opcionalmente informe uma **Chave privada alternativa**. Sem caminho, usa a chave local padrão.
5. Opcionalmente escolha a **Saída JSON**; sem caminho, grava `certificado-mandos.json` na pasta da run.
6. Para PDF, marque **Gerar PDF** e opcionalmente escolha o caminho; sem caminho, o PDF fica ao lado do JSON.
7. Clique em **Emitir certificado**. Se já houver emissão, confirme o aviso de reemissão: a anterior vai para `emissoes_anteriores`.

A emissão roda em segundo plano com assinatura Ed25519 e atualiza a run para o estado “Emitida”. A aba passa a exibir o certificado vigente e oferece **Verificar certificado**.

Equivalente na CLI:

```bash
python3 -m mandos emitir --run-id <run-id> --emissor "Equipe" --pdf
```

O certificado é uma autodeclaração verificável da equipe; a análise é estática e não garante ausência de defeitos.

## 8. Verificar um certificado

Clique em **Verificar certificado** na barra de título ou no botão equivalente da aba Emissão.

1. Informe o caminho do JSON (ou use o botão para preencher com o certificado da run selecionada).
2. Opcionalmente informe uma **Chave pública** PEM (`--chave` da CLI). Sem ela, a verificação usa a chave pública embutida no certificado.
3. Opcionalmente informe a **Run esperada** para conferir se o certificado pertence àquela run.
4. Clique em **Verificar**.

O resultado aparece no próprio diálogo:

- **válido**: estado de sucesso com esquema, emissor, revisor, repositório, commit, `tree_hash`, run, norma, ferramenta, datas, status, assinatura e fingerprint;
- **inválido**: estado de erro com o `status` retornado pela ferramenta e o motivo (por exemplo `arquivo_nao_encontrado`, `json_invalido`, `campos_faltando`, `esquema_desconhecido`, `norma_desconhecida`, `tree_hash_invalido`, `run_divergente`, `certificado_revogado`, `expirado`, `gates_pendentes`, `chave_desconhecida` ou `assinatura_invalida`).

A verificação roda em segundo plano e não bloqueia a janela.

Equivalente na CLI:

```bash
python3 -m mandos verificar <run-id> --caminho <certificado.json>
python3 -m mandos verificar --caminho <certificado.json> --chave publica.pem
```

## 9. Consultar norma e reemitir

Clique em **Norma** na barra de título.

- **Norma local** mostra a versão atual, as versões embarcadas, nome, publicação, esquema, ferramenta mínima e as regras (gates) da versão escolhida no seletor.
- **Consultar atualização** consulta a norma remota configurada (`MANDOS_NORMA_URL` ou o endereço padrão) em segundo plano. Sem rede, exibe o modo offline, o erro e a última versão remota em cache, sem interromper o uso.
- **Reemitir certificado**: selecione a run e a versão da norma e confirme. A reemissão usa a chave local, grava `certificado-mandos-<versao>.json` na pasta da run, preserva a emissão anterior em `emissoes_anteriores` e não apaga arquivos antigos. Os gates G1–G5 da run precisam estar atendidos.

Equivalente na CLI:

```bash
python3 -m mandos norma --listar
python3 -m mandos norma --ver
python3 -m mandos norma --atualizar
python3 -m mandos norma --reemitir <run-id> --norma <versao>
```

## 10. Atalhos e recarga

- `Ctrl+N`: novo snapshot.
- `F5`: recarregar execuções e a run selecionada do disco.
- `Esc`: fechar diálogos.

Use `F5` se a run tiver sido alterada por outro terminal/CLI enquanto a janela estava aberta.

## Solução de problemas

| Sintoma | Causa provável e solução |
| --- | --- |
| `mandos gui` mostra erro dizendo que requer GTK 3 e PyGObject | Instale `python3-gi`/`gir1.2-gtk-3.0` (Debian/Ubuntu) ou equivalentes; a CLI continua funcionando sem eles. |
| Mandos não aparece no menu de aplicativos | Execute `./scripts/instalar-gui.sh` na raiz do repositório e confirme `~/.local/share/applications/mandos.desktop`; alguns ambientes atualizam o menu ao abrir e fechar a sessão. |
| Erro de display indisponível | Execute em sessão gráfica com `DISPLAY` ou `WAYLAND_DISPLAY`; em SSH use encaminhamento X11 ou um display virtual. |
| “Informe o nome da pessoa revisora antes de salvar” | Preencha o campo **Pessoa revisora** no topo da run; ele não é preenchido automaticamente. |
| Decisão não salva | Escolha uma decisão no combo (não deixe em “Selecione uma decisão…”), preencha a justificativa e informe o revisor. |
| Emissão desabilitada | Veja o quadro de pendências G1–G5 na aba Emissão; execute análise e confirme os gates faltantes. |
| Erro de chave privada não encontrada | Abra **Chaves** e gere um par explicitamente, ou informe uma chave privada existente na aba Emissão. |
| Snapshot remoto falha | Verifique `git` e as credenciais SSH/token já configuradas na máquina; o Mandos não armazena tokens. |
| Run criada com diretório de saída personalizado não aparece na lista lateral | A lista varre o diretório XDG de runs; selecione a run por `mandos gui --run-id <caminho-ou-id>` ou mova-a para o diretório XDG. |
| Verificação retorna `assinatura_invalida` | O JSON foi alterado após a assinatura ou a chave pública não corresponde; verifique o arquivo original e a chave usada. |

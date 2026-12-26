# Mandos

[English](README.md) | **Português (Brasil)** | [Español](README.es.md)

Mandos é uma CLI e biblioteca Python local para snapshots reproduzíveis de repositórios, análise estática somente leitura, revisão humana explícita e certificados de processo verificáveis. Ele registra achados e decisões humanas contra uma árvore exata do repositório, bloqueia a emissão de certificados quando gates obrigatórios do processo estão pendentes e assina o certificado JSON canônico com Ed25519.

Projeto independente de software livre, sem vínculo com o Tolkien Estate, a Middle-earth Enterprises ou seus licenciados.

O projeto leva o nome de Mandos, o guardião das salas dos mortos no legendário de Tolkien. O processo se organiza em três papéis e um selo:

| Papel | Módulo | Responsabilidade |
| --- | --- | --- |
| **Aulë** — Construtor | `mandos/papeis/aulie.py` | Inventário do snapshot, linguagens/dependências, artefatos de requisitos/ADR/prompts |
| **Vairë** — Revisor | `mandos/papeis/vaire.py` | Matriz conservadora de rastreabilidade, lacunas explícitas, estruturas de decisões humanas |
| **Oromë** — Auditor | `mandos/papeis/orome.py` | Verificações adversariais somente leitura com regras versionadas |
| **Mandos** — O Selo | `mandos/core.py` | Avaliação de gates, geração do certificado canônico, assinatura e verificação com Ed25519 |

Nenhum agente de IA aprova ou assina em nome de uma pessoa. Toda decisão e confirmação de gate exige uma pessoa revisora identificada, justificativa não vazia e timestamp.

## Requisitos

- Python 3.12 ou superior
- `cryptography>=43` (declarado em `pyproject.toml`)
- `git` no `PATH` para snapshots de repositórios (repositórios Git locais e clones remotos)
- GUI desktop opcional: GTK 3 e PyGObject (pacotes do sistema como `python3-gi` e `gir1.2-gtk-3.0`); a CLI funciona sem eles

## Instalação e execução

Rodar da raiz do repositório sem instalar:

```bash
python3 -m mandos --help
python3 -m unittest discover -s testes -v
```

Ou criar um ambiente virtual e instalar em modo editável (recomendado; não use `--break-system-packages`):

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -e .
mandos --help
```

## Fluxo típico

```bash
# 1. Criar um snapshot reproduzível (caminho local absoluto ou URL Git)
python3 -m mandos snapshot --repo /caminho/absoluto/do/projeto
# python3 -m mandos snapshot --repo git@github.com:org/projeto.git --ref refs/tags/v1.0.0
# opcional: --output DIR, --run-id ID, --inventario-only (somente caminho local)

# 2. Executar análise estática somente leitura no snapshot
python3 -m mandos analisar --repo <run-id>

# 3. Revisar achados e confirmar gates interativamente (ou usar --decisoes JSON)
python3 -m mandos revisar <run-id>
python3 -m mandos revisar <run-id> --status

# 4. Gerar um par de chaves Ed25519 local uma vez (chave privada em modo 0600)
python3 -m mandos chave gerar

# 5. Emitir o certificado assinado (JSON por padrão; PDF opcional)
python3 -m mandos emitir --run-id <run-id> --emissor "Equipe de Revisão" --pdf

# 6. Verificar o certificado emitido (chave pública embutida ou --chave publica.pem)
python3 -m mandos verificar <run-id> --caminho <certificado.json>
```

Exemplo de arquivo de revisão não interativa:

```json
{
  "revisor": "Maria Revisora",
  "decisoes": [
    {
      "achado_id": "achado-0001",
      "decisao": "risco_aceito",
      "justificativa": "Aceito temporariamente; correção planejada.",
      "severidade_ajustada": "media"
    }
  ],
  "confirmacoes": {
    "registros": {"confirmado": true, "justificativa": "Registros verificados."},
    "rastreabilidade": {"confirmado": true, "justificativa": "Matriz verificada."},
    "achados": {"confirmado": true, "justificativa": "Achados e decisões verificados."}
  }
}
```

```bash
python3 -m mandos revisar <run-id> --decisoes decisoes.json
```

## GUI desktop (opcional)

Uma interface desktop opcional em GTK 3 cobre o fluxo completo usando widgets nativos, o tema do sistema (claro/escuro, fontes e ícones) e sem paleta fixa.

Para preparar o ambiente, instalar o Mandos e criar o atalho no menu de aplicativos em um único passo, na raiz do repositório:

```bash
./scripts/instalar-gui.sh
```

O script verifica Python 3.12+, `git` (apenas avisa se ausente) e GTK 3/PyGObject; cria ou atualiza `.venv` com `--system-site-packages`; instala o Mandos em modo editável; cria o lançador `~/.local/bin/mandos-gui`; e grava o ícone e `${XDG_DATA_HOME:-~/.local/share}/applications/mandos.desktop`. Ele não usa `sudo` nem instala pacotes do sistema. Opções úteis: `--sem-atalho` (prepara só o `.venv`), `--recriar-venv`, `--remover` e `--ajuda`. Depois de executar, procure **Mandos** no menu de aplicativos. Os pacotes do sistema continuam necessários para GTK 3 + PyGObject (por exemplo `python3-gi` e `gir1.2-gtk-3.0` no Debian/Ubuntu, `python-gobject` e `gtk3` no Fedora e no Arch).

Também é possível abrir a GUI diretamente:

```bash
python3 -m mandos gui
python3 -m mandos gui --run-id <run-id>
```

A GUI oferece criação de snapshot (com análise opcional), lista de runs e faixa de gates G1–G6, filtros/detalhe de achados e decisões humanas explícitas, revisão das confirmações G3/G4/G5, emissão de certificado JSON/PDF, verificação de certificados, gerenciamento de chaves Ed25519 e visualização/atualização/reemissão de normas. Ela reutiliza a mesma lógica central e os mesmos ajudantes de `mandos/servicos.py` da CLI. PyGObject é opcional e importado tardiamente; se GTK 3/PyGObject ou um display não estiverem disponíveis, `mandos gui` falha com orientação amigável enquanto a CLI continua funcionando.

Operações longas rodam fora da thread principal do GTK e atualizam a interface via `GLib.idle_add`; o nome da pessoa revisora, as decisões, as confirmações de gate e a assinatura nunca são preenchidos ou aprovados automaticamente. Veja `docs/guia-uso.md` (guia de uso, português) e `docs/interface-grafica.md` (arquitetura e limitações, português).

## Comandos

| Comando | Descrição |
| --- | --- |
| `mandos snapshot --repo <url\|path> [--ref REF] [--output DIR] [--run-id ID] [--inventario-only]` | Cria uma run com snapshot seguro, `tree_hash` SHA-256 determinístico, inventário inicial e histórico. Clones remotos usam um clone bare temporário mais `git archive`; hooks/scripts do repositório nunca são executados. |
| `mandos analisar --repo <run-id\|run-path> [--interativo]` | Executa Aulë (inventário/artefatos), Oromë (regras estáticas versionadas) e Vairë (rastreabilidade/lacunas) sem executar código do repositório. |
| `mandos revisar [run-id] [--revisor NAME] [--decisoes FILE] [--status]` | Revisão humana incremental interativa, revisão não interativa por JSON ou relatório de status dos gates. Padrão: a run mais recente. |
| `mandos emitir [--run-id ID] [--emissor NAME] [--output JSON] [--pdf [PDF]] [--chave PRIVADA] [--norma VERSAO]` | Bloqueia se qualquer um dos gates G1–G5 estiver pendente; marca G6 como atendido, assina o JSON canônico com Ed25519, grava `<run_dir>/certificado-mandos.json` por padrão e gera PDF legível opcionalmente. |
| `mandos verificar [run-id] [--caminho JSON] [--chave PUBLICA]` | Verifica esquema, campos obrigatórios, gates, norma, status/vigência, fingerprint e assinatura Ed25519. Código de saída `0` válido, `1` inválido/erro. |
| `mandos chave gerar [--output DIR] [--forcar]` / `mandos chave listar` | Gera/lista chaves Ed25519 locais em `${XDG_CONFIG_HOME:-~/.config}/mandos/chaves/`. |
| `mandos norma --ver [VERSAO]` / `--listar` / `--atualizar` / `--reemitir RUN_ID [--norma VERSAO]` | Mostra normas embarcadas, consulta o índice remoto de normas com fallback/cache offline ou reemite um certificado sob outra norma preservando o histórico. |
| `mandos gui [--run-id ID]` | Abre a GUI desktop opcional em GTK 3 selecionando a run informada (ID, prefixo único ou caminho da run). Requer GTK 3 + PyGObject. |

## Norma e gates

Os arquivos da norma ficam em `mandos/normas/<version>/` (`norma.md`, `checklist.md`, `regras.json`, `regras_estaticas.json`). A versão ativa é carregada a partir da maior versão semântica embarcada; `0.1.0` é imutável depois de publicada. Para mudar regras de processo, adicione um novo diretório de versão.

A norma `0.1.0` define seis gates:

| Gate | Requisito |
| --- | --- |
| G1 | Snapshot com hash de árvore SHA-256 válido |
| G2 | Inventário completo: linguagens, arquivos, módulos, dependências |
| G3 | Registros de requisitos/ADR/prompts de construção revisados e confirmados |
| G4 | Revisão humana da matriz de rastreabilidade confirmada |
| G5 | Achados, decisões e riscos aceitos registrados; todos os achados decididos |
| G6 | Certificado JSON canônico gerado e assinado com uma chave Ed25519 local |

G1–G5 são avaliados antes da emissão; G6 é a própria etapa de emissão/assinatura. Qualquer gate obrigatório pendente bloqueia a emissão com um relatório de pendências. `mandos norma --atualizar` consulta `MANDOS_NORMA_URL` ou o endereço padrão `https://brunogiubilei.github.io/mandos/normas/index.json`, armazena o último resultado em cache e degrada para o modo offline em erros de rede.

## Certificado

O esquema do certificado é `mandos-certificado-0.1.0`. Ele embute:

- `esquema`, `emissor`, `revisor`, `repo_url`, `repo_ref`, `commit`, `tree_hash`, `run_id`, `norma_versao`, `ferramenta_versao`, `criado_em`;
- `achados` (id, tipo, severidade, arquivo/linha, evidência, recomendação, regra/versão, hash do arquivo) e `decisoes` (decisão, revisor, justificativa, timestamp, severidade ajustada opcional);
- `gates` G1–G6 com status/evidências;
- `assinatura_tipo = "ed25519-local"`, `chave_publica` PEM, `chave_publica_fingerprint` (SHA-256 do DER SubjectPublicKeyInfo) e `assinatura` em base64;
- `status`, `validade`, `valido_ate` e `limitacoes`.

A assinatura canônica cobre todos os campos exceto `assinatura`, usando chaves ordenadas, separadores fixos, UTF-8 e achados/decisões ordenados. A verificação pode usar a chave pública embutida, um fingerprint de chave local correspondente ou `--chave` explícito, e distingue assinatura inválida, campos ausentes, chave desconhecida, certificado expirado/revogado, norma desconhecida e gates pendentes. Certificados antigos continuam válidos sob a `norma_versao` que declaram; a reemissão preserva emissões anteriores em `emissoes_anteriores`.

O PDF opcional é uma representação legível (A4, Helvetica/WinAnsi, múltiplas páginas) gerada com a biblioteca padrão; a validade criptográfica permanece no JSON canônico assinado. O Mandos não executa testes; a equipe pode executá-los por conta própria, e isso é opcional e não afeta a elegibilidade no MVP. O Mandos não substitui SAST nem DAST: SAST analisa o código sem executá-lo e DAST testa a aplicação em execução.

## Armazenamento

- Runs: `${XDG_DATA_HOME:-~/.local/share}/mandos/runs/<run-id>/run.json` mais o snapshot extraído em `<run-id>/repo/` (exceto `--inventario-only` em um caminho local)
- Chaves: `${XDG_CONFIG_HOME:-~/.config}/mandos/chaves/` (`privada.pem` modo `0600`, `publica.pem`, `fingerprint`)
- Cache de atualização da norma: `${XDG_DATA_HOME:-~/.local/share}/mandos/norma-remota.json`
- Certificado padrão: `<run_dir>/certificado-mandos.json` (mais `.pdf` quando `--pdf` é usado)

O estado JSON é gravado atomicamente com modo `0600` via `utilitarios.escrever_json_atomico`. Runs e certificados gerados estão no `.gitignore`.

## Site estático e documentação

```bash
python3 ferramentas/gerar-site.py   # regenera o site/ multilíngue autocontido
bash ferramentas/rodar-testes.sh    # compileall + suíte unittest
```

- `site/index.html`, `site/en/index.html`, `site/es/index.html` — homepages localizadas com infográficos SVG animados, tema claro/escuro, seletor de idioma e seção "Começar"
- `site/documentacao/` — páginas de documentação publicadas a partir de `docs/`; `site/en/documentacao/` e `site/es/documentacao/` são hubs de documentação localizados
- `site/normas/index.html`, `site/normas/index.json`, `site/normas/0.1.0/` — páginas estáticas de normas e índice de atualização gerados
- `ferramentas/site/` — recursos-fonte do site: CSS, script de tema, diagramas SVG e catálogos de texto pt/en/es (gerador só com biblioteca padrão)
- `docs/arquitetura.md` — papéis, fluxo, módulos e invariantes de segurança
- `docs/fluxo-revisao.md` — fluxo de revisão, decisões e gates G1–G6
- `docs/certificado.md` — esquema, canonicalização, assinatura, verificação e validade histórica
- `docs/norma.md` — estrutura da norma embarcada, consulta de atualização e novas versões
- `docs/limitacoes.md` — escopo da autodeclaração e limitações do MVP
- `docs/origem-e-referencias.md` — origem, inspiração, créditos de tradução e referências
- `docs/exemplo-validacao.md` — exemplo de validação ponta a ponta em um repositório local
- `docs/interface-grafica.md` — arquitetura da GUI GTK 3, telas, garantias de revisão e limitações
- `docs/guia-uso.md` — guia passo a passo de uso da GUI e solução de problemas
- `README.md` e `README.es.md` — versões em inglês e espanhol deste README

## Estrutura do projeto

```text
mandos/
  cli.py            Interface de linha de comando
  core.py           Selo Mandos, emissão e verificação de certificados
  modelo.py         Evidência, decisões humanas, único CertificadoMandos
  analise.py        Orquestra Aulë, Oromë e Vairë
  revisao.py        Revisão humana interativa/JSON e status dos gates
  servicos.py       Ajudantes compartilhados de emissão/reemissão/caminho de certificado para CLI e GUI
  snapshot.py       Snapshots seguros e tree_hash determinístico
  armazenamento.py  Caminhos XDG, resolução de runs e persistência atômica
  normas.py         Normas versionadas, avaliação de gates e consulta de atualização
  pdf.py            Gerador PDF mínimo com a biblioteca padrão
  chaves.py         Chaves Ed25519 locais e fingerprints
  arquivos.py       Iteração/leitura segura de arquivos do snapshot
  inventario.py     Inventário estático e leitura de manifests
  utilitarios.py    Escritas atômicas, JSON canônico e ajudantes
  papeis/
    aulie.py        Aulë — Construtor
    vaire.py        Vairë — Revisor
    orome.py        Oromë — Auditor
  gui/              GUI GTK 3 opcional (importação tardia de PyGObject, sem gi na importação da CLI)
    aplicacao.py    Gtk.Application e verificação de display
    janela.py       Janela principal, lista de runs, gates, revisor e tarefas em segundo plano
    dialogos.py     Diálogos de snapshot, verificação, chaves e norma
    controladores.py Lógica de apresentação sem GTK (estados, filtros, validação)
    telas/          Telas de resumo, achados, revisão e emissão
    widgets.py      Ajudantes de widgets GTK nativos
  normas/0.1.0/     Regras da norma, regras estáticas, checklist e documentação
scripts/
  instalar-gui.sh   Preparação do venv, instalação editável e atalho no menu de aplicativos
  mandos.svg        Ícone da aplicação instalado pelo script da GUI
testes/             Suíte unittest com XDG isolado e repositórios Git sintéticos
ferramentas/        Executor de testes, gerador do site estático e recursos-fonte do site
site/               Site estático gerado (homepages pt/en/es, docs e normas)
docs/               Documentação em português de arquitetura/certificado/norma/limitações
```

## Inspiração e referências

O Mandos foi inspirado no artigo **["Vibe Coding: From Function Points to Trust Metrics"](https://ifpug.org/2026/12/16/metricviews-article-vibe-coding-from-function-points-to-trust-metrics-now-translated-into-four-additional-languages)**, de **Tetyana Komarova** (IFPUG MetricViews), traduzido ao espanhol por **Ivan Pinedo**. O projeto não implementa os clústeres de métricas de confiança propostos no artigo, não calcula Pontos de Função nem SNAP e não tem vínculo nem endosso da IFPUG, da autora ou do tradutor. Uma versão de leitura em português foi produzida com apoio de IA apenas para estudo e não é publicada. Veja [`docs/origem-e-referencias.md`](docs/origem-e-referencias.md) para os créditos completos e os limites dessa inspiração.

## Limitações

Este é um MVP local e uma **autodeclaração verificável**, não uma auditoria independente. A análise estática é heurística, somente leitura, nunca executa código do repositório e não pode provar a ausência de defeitos. Arquivos de documentação (`.md`, `.rst`, `.txt`, etc.) são ignorados por padrão para que exemplos ilustrativos não virem achados; uma regra pode optar por incluí-los via `incluir_documentacao` ou `extensoes`. Arquivos binários/grandes, symlinks, diretórios de dependência/build ignorados e submodules não são analisados. O certificado confirma integridade e autoria pela chave/fingerprint embutidos, não identidade civil; não há lista de revogação distribuída nem autoridade de timestamp. A GUI é opcional e depende do tema/display GTK 3 do sistema; a lista de runs varre o diretório XDG de runs, então runs criadas com um diretório de saída personalizado fora do XDG não aparecem após reiniciar. O atalho de `scripts/instalar-gui.sh` é configuração local do usuário, não um Flatpak nem pacote do sistema. Veja `docs/limitacoes.md` para detalhes.

## Licença

MIT

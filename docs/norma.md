# Norma Mandos

A norma define o processo mínimo para emissão de um certificado Mandos. As versões embarcadas ficam em `mandos/normas/<versao>/` e são carregadas dinamicamente pela maior versão disponível.

## Conteúdo de cada versão

- `regras.json`: metadados (`versao`, `data_publicacao`, `esquema_certificado`, `ferramenta_minima`, `changelog`) e definição dos gates G1–G6 com `obrigatorio` e `descricao`;
- `regras_estaticas.json`: regras versionadas de análise estática (ID, versão da regra, tipo, severidade, padrão, exclusão opcional, recomendação, observações);
- `norma.md`: texto normativo;
- `checklist.md`: checklist operacional.

A versão inicial `0.1.0` define:

| Gate | Descrição |
| --- | --- |
| G1 | Snapshot do repositório com hash da árvore SHA-256 |
| G2 | Inventário completo de linguagens, arquivos, módulos e dependências |
| G3 | Registro de requisitos, ADRs e prompts de construção |
| G4 | Revisão humana da matriz de rastreabilidade |
| G5 | Registro de achados, decisões e riscos aceitos |
| G6 | Certificado JSON canônico gerado e assinado com chave Ed25519 local |

## Comandos

```bash
mandos norma --ver                 # versão vigente, data, gates
mandos norma --ver 0.1.0           # versão específica
mandos norma --listar              # todas as versões embarcadas
mandos norma --atualizar           # consulta remota (modo offline seguro)
mandos norma --reemitir <run-id> --norma <versao>
```

`--atualizar`/`--verificar` consulta `MANDOS_NORMA_URL` ou, por padrão, `https://brunogiubilei.github.io/mandos/normas/index.json`; o índice deve conter `versao_atual` no formato `X.Y.Z` (e opcionalmente `versoes`). A consulta é somente leitura de dados JSON validados, nunca executa conteúdo baixado, usa timeout e limite de 1 MiB, e grava cache em `${XDG_DATA_HOME:-~/.local/share}/mandos/norma-remota.json`. Falhas de rede são tratadas como modo offline, sem quebrar o comando.

## Site estático

O site autocontido e multilíngue é gerado por:

```bash
python3 ferramentas/gerar-site.py
```

O gerador usa apenas a biblioteca padrão e lê os recursos de `ferramentas/site/`:

- `estilo.css`: tema claro/escuro em papel e tinta, layout responsivo, estilos de documentação e diagramas;
- `tema.js`: alternância explícita de tema persistida em `localStorage`, com fallback para `prefers-color-scheme` e respeito a `prefers-reduced-motion`;
- `idiomas/pt.json`, `idiomas/en.json` e `idiomas/es.json`: textos da interface, homepage, seção "Começar", rótulos dos diagramas, traduções de exibição das notas/changelog da norma e anotações de idioma dos links;
- `fluxo.svg`, `papeis.svg` e `verificacao.svg`: infográficos SVG animados em linha.

Arquivos gerados em `site/`:

- `site/index.html`: homepage em português com propósito, problema, gates G1–G6, aplicabilidade, escopo do certificado, seção "Começar" com passos reais de instalação, fluxo CLI/GUI e norma vigente;
- `site/en/index.html` e `site/es/index.html`: homepages em inglês e espanhol, com seletor de idioma, `hreflang`, botão para o GitHub, aviso de MVP/autodeclaração e a mesma seção "Começar";
- `site/documentacao/index.html` e `site/documentacao/<slug>.html`: hub e páginas publicadas de `docs/` (`fluxo-revisao`, `certificado`, `exemplo-validacao`, `limitacoes`, `guia-uso`, `interface-grafica`, `arquitetura`, `norma`);
- `site/en/documentacao/index.html` e `site/es/documentacao/index.html`: hubs de documentação traduzidos, apontando para a documentação técnica detalhada em português;
- `site/normas/index.html`: índice de normas, marcando a vigente e as históricas;
- `site/normas/index.json`: índice de consulta para `--atualizar` (contrato preservado: `versao_atual`, `versoes`, `url_base`);
- `site/normas/<versao>/norma.html`, `checklist.html`, `regras.json` e `regras_estaticas.json`.

CSS, JavaScript e SVG são embutidos no HTML; não há fontes, scripts, imagens ou folhas de estilo externas. Os links internos são relativos para funcionar no base path `/mandos/` do GitHub Pages. O texto normativo oficial e a documentação técnica detalhada permanecem em português; as versões em inglês e espanhol traduzem a homepage, a seção "Começar", as notas/changelog exibidos da norma e o hub de documentação, e marcam com "(in Portuguese)"/"(en portugués)" os links que levam a páginas em português. Quando uma versão futura da norma ainda não tiver tradução de exibição, o gerador usa o texto original de `regras.json` como fallback. O tema inicial segue o sistema operacional, pode ser alternado manualmente e continua utilizável sem JavaScript.

A homepage também aponta para `scripts/instalar-gui.sh`, que prepara o venv com acesso ao GTK do sistema e cria o atalho `.desktop` no menu de aplicativos sem usar `sudo` nem instalar pacotes do sistema.

Publique o diretório `site/` em GitHub Pages (ou outro host estático) para que a URL padrão de atualização funcione; o workflow `.github/workflows/pages.yml` regenera e publica `site/` a cada push em `main`. Para testes locais use `MANDOS_NORMA_URL=file:///caminho/site/normas/index.json`.

## Versionamento de normas

Versões publicadas (como `0.1.0`) não devem ser editadas em lugar. Para alterar regras de processo ou regras estáticas:

1. crie `mandos/normas/<nova-versao>/` copiando a estrutura e atualizando `regras.json` (incluindo `changelog`, `versoes_anteriores` e `esquema_certificado` compatível);
2. registre as novas regras estáticas em `regras_estaticas.json` com IDs/versões próprios;
3. atualize `norma.md` e `checklist.md`;
4. rode `python3 ferramentas/gerar-site.py` para publicar a nova versão ao lado das anteriores;
5. mantenha a verificação de certificados antigos usando a `norma_versao` declarada neles.

`tools`/testes cobrem carregamento por versão, rejeição de versão desconhecida e preservação de certificados antigos após reemissão.

### Nota sobre a versão 0.1.0

A pasta `mandos/normas/0.1.0/` é tratada como publicada e não é editada. O `checklist.md` histórico dessa versão ainda menciona o nome antigo `mandos verify` e o caminho legado `mandos/run-<id>/run.json`; no Mandos atual, o comando correto é `mandos verificar` e as runs ficam em `${XDG_DATA_HOME:-~/.local/share}/mandos/runs/<run_id>/`. A correção editorial deve entrar em uma próxima versão da norma, sem alterar certificados emitidos sob `0.1.0`.

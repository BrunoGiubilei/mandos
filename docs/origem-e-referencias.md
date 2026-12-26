# Origem, inspiração e referências

O Mandos não nasceu de uma tentativa de criar mais uma métrica de software. Nasceu de uma pergunta incômoda sobre código gerado por IA — quem entende, quem verifica e quem aceita o risco — que encontrei no artigo de Tetyana Komarova publicado pela IFPUG. Esta página registra essa origem, os créditos de tradução e o que o projeto deve (e não deve) a esse texto.

## A inspiração

O artigo **“Vibe Coding: From Function Points to Trust Metrics”**, de **Tetyana Komarova**, publicado no **MetricViews** (IFPUG), desloca a discussão sobre vibe coding da autoria do código para a responsabilidade sobre ele. Em 16 de dezembro de 2026, a IFPUG publicou o anúncio [MetricViews Article “Vibe Coding: From Function Points to Trust Metrics” now translated into five additional languages](https://ifpug.org/2026/12/16/metricviews-article-vibe-coding-from-function-points-to-trust-metrics-now-translated-into-four-additional-languages), com as versões traduzidas do artigo. A versão em espanhol, traduzida por **Ivan Pinedo**, serviu de base para a leitura que levou ao Mandos.

Dois trechos resumem a pergunta que o projeto tenta tornar concreta:

> "Certificar o processo não significa acrescentar burocracia; significa tornar visível a responsabilidade."
> — Tetyana Komarova, “Vibe Coding: From Function Points to Trust Metrics”.

> "No mundo do vibe coding, a pergunta «Quem escreveu o código?» perde importância. As perguntas relevantes passam a ser quem o entendeu, quem o verificou, quem aceitou o risco e que evidências demonstram que a decisão foi responsável."
> — Tetyana Komarova, “Vibe Coding: From Function Points to Trust Metrics”.

As duas citações acima são traduções livres do espanhol para o português, feitas para esta página.

## O que o Mandos deve a esse artigo

- **Deslocar o foco da autoria para a responsabilidade.** O Mandos não pergunta quem digitou o código; registra quem revisou, quem confirmou e quem aceitou cada risco.
- **Tratar o processo como objeto verificável.** Requisitos rastreáveis, papéis claros, controles repetíveis, verificação documentada e gestão de riscos deixam de ser intenção e passam a condicionar a emissão do certificado.
- **Exigir evidência em vez de confiança declarada.** Snapshot reproduzível, achados, decisões humanas com justificativa e timestamp e gates explícitos formam a cadeia que sustenta o selo.

Também é importante dizer o que o Mandos **não** herdou. O projeto não calcula Pontos de Função nem SNAP, não implementa os clústeres de métricas de confiança propostos no artigo e não mede produtividade, dívida de verificação ou tempo até a confiança. O artigo propõe um debate sobre o que medir; o Mandos é um experimento de engenharia sobre como registrar evidências de processo e bloquear a emissão quando a revisão humana está incompleta. Os gates G1–G6, o snapshot com `tree_hash` SHA-256, o JSON canônico e a assinatura Ed25519 são decisões de implementação deste projeto, não propostas da autora.

## Leitura e traduções

O artigo foi escrito em inglês. Li a versão em espanhol traduzida por Ivan Pinedo e, para estudar o assunto com mais clareza, produzi uma versão de leitura em português com apoio de um agente de IA. Essa versão em português é não oficial, foi usada apenas para compreensão e não é publicada nem distribuída por este projeto. O texto original e as versões oficiais publicadas pela IFPUG prevalecem.

## Independência e créditos

O Mandos é um projeto independente de software livre, sem vínculo com a IFPUG, com Tetyana Komarova ou com Ivan Pinedo, e não recebeu endosso de nenhum deles. As ideias, o artigo e as métricas propostas são creditados à autora; a tradução ao espanhol é creditada a Ivan Pinedo. Eventuais marcas e nomes de produtos pertencem aos respectivos titulares.

## Referências

- **Vibe Coding: From Function Points to Trust Metrics** — Tetyana Komarova, IFPUG MetricViews. Anúncio de tradução da IFPUG (16 dez. 2026): [ifpug.org](https://ifpug.org/2026/12/16/metricviews-article-vibe-coding-from-function-points-to-trust-metrics-now-translated-into-four-additional-languages).
- **IFPUG MetricViews** — [ifpug.org/learning-and-events/metricviews](https://ifpug.org/learning-and-events/metricviews).

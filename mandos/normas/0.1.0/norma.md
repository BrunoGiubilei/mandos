# Norma Mandos 0.1.0

## Escopo

Esta norma define o processo de certificação de revisão humana para projetos de software, focando em:
- Inventário estático de código e dependências;
- Registro de decisões humanas e riscos aceitos;
- Evidências reproduzíveis vinculadas ao commit exato;
- Certificados JSON assináveis e documentos de verificação;

## Metodologia

A revisão é estruturada em três papéis humanos:
1. **Construtor** — garante que o snapshot e o inventário foram realizados corretamente.
2. **Revisor** — verifica rastreabilidade e preenche a matriz de decisões.
3. **Auditor** — examina hipóteses de risco e aprova a emissão do certificado.

O escopo inclui, pelo menos, análise estática (sem execução de testes em produção) e documentação do projeto.

## Gates da Norma

Para emitir um certificado sob a Norma Mandos 0.1.0, todos os seguintes gates devem ser atendidos:

| Gate | Descrição |
|------|-----------|
| G1 | Snapshot do repositório com hash da árvore SHA-256 registrado |
| G2 | Inventário completo de linguagens, arquivos, módulos e dependências |
| G3 | Registro de documentos de requisitos/ADRs e prompts de construção |
| G4 | Revisão humana da matriz de rastreabilidade |
| G5 | Registro de achados, decisões e riscos aceitos |
| G6 | Certificado JSON canônico gerado e assinado com chave Ed25519 local |

## Versões futuras

Ver `normas/**/` para o histórico de normas anteriores e futuras. Cada nova norma substitui a anterior para projetos novos, mas certificados anteriores permanecem válidos historicamente.

# Fluxo de revisão humana

O Mandos organiza a revisão em três fases explícitas: preparação (snapshot e análise), revisão humana e certificação. A revisão pode ser interativa no terminal ou automatizada por um arquivo JSON de decisões.

## 1. Snapshot e análise

```bash
mandos snapshot --repo /caminho/absoluto/do/repositorio
# ou: mandos snapshot --repo git@github.com:org/projeto.git --ref v1.0.0
mandos analisar --repo <run-id>
```

O snapshot registra `repo_url`, `ref`, `commit`, `tree_hash`, diretório extraído e inventário inicial. A análise adiciona achados estáticos (com ID, tipo, severidade, arquivo/linha, evidência, recomendação e regra/versão de origem), lacunas, rastreabilidade e artefatos.

A análise não executa código do repositório e não afirma intenção maliciosa: achados são hipóteses para decisão humana. Padrões em comentários de linha (`#`) são ignorados; ainda assim, regras heurísticas podem gerar falsos positivos.

## 2. Revisão interativa

```bash
mandos revisar <run-id>
# informe o nome do revisor humano quando solicitado
```

O fluxo interativo:

1. mostra resumo da run: repositório, ref/commit, `tree_hash`, inventário, achados com severidade/evidência e lacunas;
2. pergunta, para cada achado ainda sem decisão, a decisão (`confirmado`, `risco_aceito`, `falso_positivo` ou `pendente`), a justificativa obrigatória e a severidade ajustada opcional;
3. se não houver artefatos de requisitos/ADRs/prompts no snapshot, oferece registrar manualmente itens de G3;
4. pede confirmação explícita, uma por uma, para os registros (G3), a matriz de rastreabilidade (G4) e os achados/decisões (G5), com justificativa obrigatória.

Cada resposta é salva imediatamente em `run.json`. Se a entrada for encerrada (`Ctrl+D`/EOF) ou o comando for interrompido, as respostas já dadas permanecem persistidas; ao retomar, achados já decididos e confirmações já registradas são mantidos e apenas o que falta é perguntado.

Decisões:
- `confirmado`: o achado procede e foi tratado/registrado;
- `risco_aceito`: o risco foi aceito conscientemente (exige justificativa);
- `falso_positivo`: a regra não se aplica ao contexto;
- `pendente`: ainda não decidido; bloqueia G5 e a emissão.

Nenhum campo de revisor aceita valor vazio, e nenhuma confirmação é preenchida em nome de uma pessoa.

## 2b. Revisão por arquivo (automação)

```bash
mandos revisar <run-id> --decisoes decisoes.json
```

Formato aceito (campos alternativos `confirmar_<tipo>` + `justificativa_<tipo>` também funcionam):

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
    "registros": {"confirmado": true, "justificativa": "Registros conferidos."},
    "rastreabilidade": {"confirmado": true, "justificativa": "Matriz revisada."},
    "achados": {"confirmado": true, "justificativa": "Achados revisados."}
  },
  "registros": [
    {"tipo": "requisito", "referencia": "docs/requisitos.md", "descricao": "REQ-001"}
  ],
  "observacoes": "Revisão registrada por arquivo."
}
```

O campo `revisor` pode vir do arquivo ou de `--revisor`; o arquivo é validado antes de qualquer alteração (achado inexistente, decisão inválida, revisor ou justificativa vazia são rejeitados).

## 3. Status dos gates

```bash
mandos revisar <run-id> --status
```

Mostra os achados, lacunas e o estado de cada gate (`ATENDIDO`/`PENDENTE`) com a pendência correspondente. O mesmo retrato derivado é salvo em `revisao.gates` após análise/revisão/emissão.

## 4. Gates da Norma Mandos 0.1.0

| Gate | Exigência | Evidência avaliada |
| --- | --- | --- |
| G1 | Snapshot com hash SHA-256 da árvore | `snapshot.tree_hash` com 64 hexadecimais |
| G2 | Inventário completo | `analise.executada_em` e inventário com `linguagens`, `arquivos`, `modulos`, `dependencias`, `total_arquivos` |
| G3 | Registro de requisitos/ADRs/prompts | confirmação humana `registros` com revisor e justificativa + artefatos detectados ou registros manuais |
| G4 | Revisão humana da rastreabilidade | confirmação humana `rastreabilidade` com revisor e justificativa + chave de rastreabilidade da análise |
| G5 | Achados, decisões e riscos aceitos | confirmação humana `achados` com revisor e justificativa + todos os achados com decisão válida e não `pendente` |
| G6 | Certificado JSON canônico assinado com Ed25519 local | assinatura `ed25519-local` e fingerprint registrados na emissão |

Para emitir, G1–G5 precisam estar atendidos. G6 é a própria operação de emissão: o Mandos marca G6 atendido, assina o JSON canônico e registra fingerprint/assinatura. A ausência de qualquer gate obrigatório bloqueia a emissão e lista as pendências.

## 5. Emissão e verificação

```bash
mandos chave gerar                     # uma vez; cria privada.pem (0600), publica.pem e fingerprint
mandos emitir --run-id <run-id> --emissor "Equipe Exemplo" --pdf
mandos verificar <run-id> --caminho <certificado.json>
```

O que o selo significa:

- a equipe declara que executou o processo de revisão sobre aquele snapshot/commit;
- o certificado não foi alterado depois de assinado (assinatura Ed25519 sobre o JSON canônico);
- as decisões humanas registradas têm revisor, justificativa e timestamp;
- a chave pública e o fingerprint estão embutidos no certificado, permitindo verificação autônoma por terceiros.

O selo **não** significa que o software está livre de defeitos nem que houve auditoria independente. Veja `docs/limitacoes.md` e `docs/certificado.md`.

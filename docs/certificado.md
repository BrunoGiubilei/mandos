# Certificado Mandos

O certificado é um JSON (esquema `mandos-certificado-0.1.0`) acompanhado opcionalmente de um PDF legível. O PDF é apenas uma representação para leitura; a validade criptográfica está no JSON canônico assinado.

## Campos

| Campo | Descrição |
| --- | --- |
| `esquema` | `mandos-certificado-0.1.0` |
| `emissor` | Pessoa ou equipe que emitiu o certificado |
| `revisor` | Nome do revisor humano registrado na run |
| `repo_url` | URL/caminho de origem do repositório (`file:///...` para local) |
| `repo_ref` | Ref solicitada (padrão `HEAD`) |
| `commit` | Commit efetivo do snapshot (vazio para diretório comum sem Git) |
| `tree_hash` | SHA-256 hexadecimal (64 caracteres) do conteúdo extraído |
| `run_id` | Identificador da run |
| `norma_versao` | Versão da norma usada (ex.: `0.1.0`) |
| `ferramenta_versao` | Versão do Mandos |
| `criado_em` | Timestamp UTC ISO 8601 da emissão |
| `achados` | Lista de achados estáticos (ID, tipo, severidade, arquivo/linha, evidência, recomendação, regra/versão, hash do arquivo) |
| `decisoes` | Decisões humanas por achado (decisão, revisor, justificativa, timestamp, severidade ajustada) |
| `gates` | Estado G1–G6 com descrição, `atendido`, `evidencias` e `pendencia` |
| `assinatura_tipo` | `ed25519-local` |
| `chave_publica` | PEM da chave pública Ed25519 (SubjectPublicKeyInfo) |
| `chave_publica_fingerprint` | SHA-256 hexadecimal em DER SubjectPublicKeyInfo |
| `assinatura` | Assinatura Ed25519 em base64 sobre o JSON canônico |
| `status` | `valido`, `desatualizado` ou `revogado` |
| `validade` | `permanente` ou `tempo-limitado` |
| `valido_ate` | Timestamp UTC opcional quando `validade == tempo-limitado` |
| `limitacoes` | Texto de autodeclaração/limitações |

Os campos obrigatórios são validados tanto na emissão quanto na verificação (`CAMPOS_CERTIFICADO_OBRIGATORIOS` em `mandos/modelo.py`).

## Canonicalização e assinatura

Antes de assinar, o Mandos:

1. preenche os campos do certificado (incluindo `gates.G6.atendido = true` e a chave pública/fingerprint);
2. serializa todos os campos **exceto `assinatura`** em JSON determinístico: chaves ordenadas, separadores `,` e `:` sem espaços, UTF-8 sem escapar não-ASCII (`ensure_ascii=False`);
3. ordena `achados` por `(id, arquivo, tipo)` e `decisoes` por `id` no cálculo canônico;
4. assina os bytes do JSON canônico com Ed25519 e grava a assinatura em base64 em `assinatura`.

A chave privada fica em `${XDG_CONFIG_HOME:-~/.config}/mandos/chaves/privada.pem` com permissão 0600. A chave pública é derivada da privada e embutida no certificado; o fingerprint é o SHA-256 da chave pública em DER SubjectPublicKeyInfo.

## Verificação

```bash
mandos verificar <run-id> --caminho cert.json [--chave publica.pem]
mandos verificar --caminho cert.json
```

A verificação retorna exit code `0` para certificado válido e `1` para inválido/erro, distinguindo os estados:

- `arquivo_nao_encontrado`, `json_invalido`, `certificado_invalido`;
- `campos_faltando`, `campos_obrigatorios_vazios`;
- `esquema_desconhecido`, `norma_desconhecida`;
- `tree_hash_invalido`, `run_divergente`;
- `certificado_revogado`, `expirado` (validade tempo-limitado);
- `gates_pendentes`;
- `chave_desconhecida` (chave externa/fingerprint divergente ou ausente);
- `assinatura_invalida` (assinatura base64 inválida ou Ed25519 não confere).

Ordem de confiança para a chave pública: `--chave` explícita (precisa bater com o fingerprint), chave PEM embutida no certificado, ou chave pública local correspondente ao fingerprint. Se o certificado tiver chave embutida, a verificação funciona sem acesso à máquina que o emitiu.

Observações:
- a verificação nunca reaplica uma norma nova a um certificado antigo: cada certificado declara sua `norma_versao` e `esquema`;
- `tree_hash`, `commit`, `run_id` e gates estão dentro do conteúdo assinado; alterá-los invalida a assinatura;
- o verificador pode receber `run_id_esperado` para conferir a coerência com a run.

## Validade histórica e reemissão

Normas são versionadas em `mandos/normas/<versao>/`; versões publicadas não são editadas. Certificados antigos permanecem verificáveis com a norma e o esquema que registraram. Ao reemitir sob uma nova versão:

```bash
mandos norma --reemitir <run-id> --norma <versao>
```

o certificado anterior é preservado no histórico da run (`emissoes_anteriores`), o novo certificado é gravado ao lado do anterior (`certificado-mandos-<versao>.json`) e o arquivo antigo continua verificável.

## PDF

`mandos emitir ... --pdf` (ou `--pdf caminho.pdf`) gera um PDF 1.4 mínimo usando apenas a biblioteca padrão: páginas A4, fonte Helvetica/Helvetica-Bold com codificação WinAnsi (acentos em português suportados), quebra de linha e rodapé com paginação. O PDF contém título, metadados, gates/evidências, achados, decisões, limitações e instruções de verificação; ele não é assinado separadamente. A validade está no JSON canônico.

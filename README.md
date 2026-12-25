# Mandos

Mandos is a local Python CLI and library for reproducible repository snapshots, read-only static analysis, explicit human review, and verifiable process certificates. It records findings and human decisions against an exact repository tree, blocks certificate issuance when required process gates are missing, and signs the canonical JSON certificate with Ed25519.

The project is named after Mandos, the keeper of the halls of the dead in Tolkien's legendarium. The process is organized around three roles and a seal:

| Role | Module | Responsibility |
| --- | --- | --- |
| **Aulë** — Builder | `mandos/papeis/aulie.py` | Snapshot inventory, languages/dependencies, requirements/ADR/prompt artifacts |
| **Vairë** — Reviewer | `mandos/papeis/vaire.py` | Conservative traceability matrix, explicit gaps, human decision structures |
| **Oromë** — Auditor | `mandos/papeis/orome.py` | Read-only adversarial checks with versioned rules |
| **Mandos** — The Seal | `mandos/core.py` | Gate evaluation, canonical certificate generation, Ed25519 signing and verification |

No AI agent approves or signs on behalf of a person. Every decision and gate confirmation requires an identified human reviewer, a non-empty justification, and a timestamp.

## Requirements

- Python 3.12 or newer
- `cryptography>=43` (declared in `pyproject.toml`)
- `git` on `PATH` for repository snapshots (local Git repositories and remote clones)

## Installation and running

Run from the repository root without installing:

```bash
python3 -m mandos --help
python3 -m unittest discover -s testes -v
```

Or create a virtual environment and install in editable mode (recommended; do not use `--break-system-packages`):

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -e .
mandos --help
```

## Typical workflow

```bash
# 1. Create a reproducible snapshot (absolute local path or Git URL)
python3 -m mandos snapshot --repo /absolute/path/to/project
# python3 -m mandos snapshot --repo git@github.com:org/project.git --ref refs/tags/v1.0.0
# optional: --output DIR, --run-id ID, --inventario-only (local path only)

# 2. Run read-only static analysis on the snapshot
python3 -m mandos analisar --repo <run-id>

# 3. Review findings and confirm gates interactively (or use --decisoes JSON)
python3 -m mandos revisar <run-id>
python3 -m mandos revisar <run-id> --status

# 4. Generate a local Ed25519 key pair once (private key mode 0600)
python3 -m mandos chave gerar

# 5. Issue the signed certificate (JSON by default; optional PDF)
python3 -m mandos emitir --run-id <run-id> --emissor "Review Team" --pdf

# 6. Verify the issued certificate (embedded public key or --chave publica.pem)
python3 -m mandos verificar <run-id> --caminho <certificado.json>
```

Non-interactive review file example:

```json
{
  "revisor": "Maria Revisora",
  "decisoes": [
    {
      "achado_id": "achado-0001",
      "decisao": "risco_aceito",
      "justificativa": "Accepted temporarily; fix planned.",
      "severidade_ajustada": "media"
    }
  ],
  "confirmacoes": {
    "registros": {"confirmado": true, "justificativa": "Records checked."},
    "rastreabilidade": {"confirmado": true, "justificativa": "Matrix checked."},
    "achados": {"confirmado": true, "justificativa": "Findings and decisions checked."}
  }
}
```

```bash
python3 -m mandos revisar <run-id> --decisoes decisoes.json
```

## Commands

| Command | Description |
| --- | --- |
| `mandos snapshot --repo <url\|path> [--ref REF] [--output DIR] [--run-id ID] [--inventario-only]` | Creates a run with a safe snapshot, deterministic SHA-256 `tree_hash`, initial inventory, and history. Remote clones use a temporary bare clone plus `git archive`; repository hooks/scripts are never executed. |
| `mandos analisar --repo <run-id\|run-path> [--interativo]` | Runs Aulë (inventory/artifacts), Oromë (versioned static rules), and Vairë (traceability/gaps) without executing repository code. |
| `mandos revisar [run-id] [--revisor NAME] [--decisoes FILE] [--status]` | Interactive incremental human review, non-interactive JSON review, or gate status report. Defaults to the most recent run. |
| `mandos emitir [--run-id ID] [--emissor NAME] [--output JSON] [--pdf [PDF]] [--chave PRIVADA] [--norma VERSAO]` | Blocks if G1–G5 are pending; marks G6 met, signs canonical JSON with Ed25519, saves `<run_dir>/certificado-mandos.json` by default, optionally generates a readable PDF. |
| `mandos verificar [run-id] [--caminho JSON] [--chave PUBLICA]` | Verifies schema, required fields, gates, norm, status/expiry, fingerprint, and Ed25519 signature. Exit code `0` valid, `1` invalid/error. |
| `mandos chave gerar [--output DIR] [--forcar]` / `mandos chave listar` | Generates/lists local Ed25519 keys under `${XDG_CONFIG_HOME:-~/.config}/mandos/chaves/`. |
| `mandos norma --ver [VERSAO]` / `--listar` / `--atualizar` / `--reemitir RUN_ID [--norma VERSAO]` | Shows packaged norms, checks the remote norm index with offline fallback/cache, or reissues a certificate under another norm while preserving history. |

## Norm and gates

Norm files live under `mandos/normas/<version>/` (`norma.md`, `checklist.md`, `regras.json`, `regras_estaticas.json`). The active version is loaded from the highest packaged semantic version; `0.1.0` is immutable once published. To change process rules, add a new version directory.

Norm `0.1.0` defines six gates:

| Gate | Requirement |
| --- | --- |
| G1 | Snapshot with valid SHA-256 tree hash |
| G2 | Complete inventory: languages, files, modules, dependencies |
| G3 | Requirements/ADR/prompt records reviewed and confirmed |
| G4 | Human review of the traceability matrix confirmed |
| G5 | Findings, decisions, and accepted risks recorded; all findings decided |
| G6 | Canonical JSON certificate generated and signed with a local Ed25519 key |

G1–G5 are evaluated before emission; G6 is the emission/signature step itself. Any pending required gate blocks emission with a report of pending items. `mandos norma --atualizar` checks `MANDOS_NORMA_URL` or the default `https://brunogiubilei.github.io/mandos/normas/index.json`, caches the last result, and degrades to offline mode on network errors.

## Certificate

The certificate schema is `mandos-certificado-0.1.0`. It embeds:

- `esquema`, `emissor`, `revisor`, `repo_url`, `repo_ref`, `commit`, `tree_hash`, `run_id`, `norma_versao`, `ferramenta_versao`, `criado_em`;
- `achados` (id, type, severity, file/line, evidence, recommendation, rule/version, file hash) and `decisoes` (decision, reviewer, justification, timestamp, optional adjusted severity);
- `gates` G1–G6 with status/evidence;
- `assinatura_tipo = "ed25519-local"`, `chave_publica` PEM, `chave_publica_fingerprint` (SHA-256 of DER SubjectPublicKeyInfo), and `assinatura` base64;
- `status`, `validade`, `valido_ate`, and `limitacoes`.

Canonical signing covers every field except `assinatura`, using sorted keys, fixed separators, UTF-8, sorted findings/decisions. Verification can use the embedded public key, a matching local key fingerprint, or an explicit `--chave`, and distinguishes invalid signature, missing fields, unknown key, expired/revoked certificate, unknown norm, and pending gates. Older certificates remain valid under the `norma_versao` they declare; reissuance preserves prior emissions in `emissoes_anteriores`.

The optional PDF is a readable representation (A4, Helvetica/WinAnsi, multiple pages) generated with the standard library; cryptographic validity remains in the signed canonical JSON.

## Storage

- Runs: `${XDG_DATA_HOME:-~/.local/share}/mandos/runs/<run-id>/run.json` plus extracted snapshot under `<run-id>/repo/` (unless `--inventario-only` on a local path)
- Keys: `${XDG_CONFIG_HOME:-~/.config}/mandos/chaves/` (`privada.pem` mode `0600`, `publica.pem`, `fingerprint`)
- Norm update cache: `${XDG_DATA_HOME:-~/.local/share}/mandos/norma-remota.json`
- Default certificate: `<run_dir>/certificado-mandos.json` (plus `.pdf` when `--pdf` is used)

JSON state is written atomically with mode `0600` via `utilitarios.escrever_json_atomico`. Generated runs and certificates are gitignored.

## Static site and documentation

```bash
python3 ferramentas/gerar-site.py   # regenerates self-contained site/ (no required JS)
bash ferramentas/rodar-testes.sh    # compileall + unittest suite
```

- `site/index.html`, `site/normas/index.html`, `site/normas/index.json`, `site/normas/0.1.0/` — generated static norm pages
- `docs/arquitetura.md` — roles, flow, modules, security invariants
- `docs/fluxo-revisao.md` — review workflow, decisions, gates G1–G6
- `docs/certificado.md` — schema, canonicalization, signing, verification, historical validity
- `docs/norma.md` — packaged norm structure, update checks, adding new versions
- `docs/limitacoes.md` — self-declaration scope and MVP limitations
- `docs/exemplo-validacao.md` — end-to-end validation example on a local repository

## Project structure

```text
mandos/
  cli.py            Command-line interface
  core.py           Mandos seal, certificate emission and verification
  modelo.py         Evidence, human decisions, single CertificadoMandos
  analise.py        Orchestrates Aulë, Oromë, Vairë
  revisao.py        Interactive/JSON human review and gates status
  snapshot.py       Safe snapshots and deterministic tree_hash
  armazenamento.py  XDG paths, run resolution and atomic persistence
  normas.py         Versioned norms, gate evaluation, update check
  pdf.py            Minimal stdlib PDF generator
  chaves.py         Local Ed25519 keys and fingerprints
  arquivos.py       Safe snapshot file iteration/reading
  inventario.py     Static inventory and manifest parsing
  utilitarios.py    Atomic writes, canonical JSON, helpers
  papeis/
    aulie.py        Aulë — Builder
    vaire.py        Vairë — Reviewer
    orome.py        Oromë — Auditor
  normas/0.1.0/     Norm rules, static rules, checklist, documentation
testes/             unittest suite with isolated XDG and synthetic Git repos
ferramentas/        Test runner and static site generator
site/               Generated static norm site
docs/               Portuguese architecture/certificate/norm/limitations docs
```

## Limitations

This is a local MVP and a **verifiable self-declaration**, not an independent audit. Static analysis is heuristic, read-only, never executes repository code, and cannot prove the absence of defects. Documentation files (`.md`, `.rst`, `.txt`, etc.) are skipped by default so illustrative examples do not become findings; a rule can opt in via `incluir_documentacao` or `extensoes`. Binary/large files, symlinks, ignored dependency/build directories, and submodules are not analyzed. The certificate confirms integrity and authorship by the embedded key/fingerprint, not civil identity; there is no distributed revocation list or timestamp authority. See `docs/limitacoes.md` for details (in Portuguese).

## License

MIT

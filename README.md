# Mandos

Mandos is a local Python tool for collecting evidence, supporting human review, and certifying the review process of software projects. It takes a reproducible snapshot of a Git repository, runs lightweight static analysis, records findings and human decisions, and issues a canonical JSON certificate tied to the exact repository tree.

The project is named after Mandos, the keeper of the halls of the dead in Tolkien's legendarium. The review process is organized around three roles:

| Role | Module | Responsibility |
| --- | --- | --- |
| **Aulë** — Builder | `mandos/papeis/aulie.py` | Repository snapshot, language and dependency inventory, collection of build artifacts |
| **Vairë** — Reviewer | `mandos/papeis/vaire.py` | Requirements-to-code traceability, review gaps, explicit human decisions |
| **Oromë** — Auditor | `mandos/papeis/orome.py` | Adversarial checks: privileged invocation, TOCTOU patterns, sensitive paths |

The seal itself (`Mandos` in `mandos/core.py`) applies the norm rules and generates/verifies certificates.

## Requirements

- Python 3.12 or newer
- `git` available on `PATH` (required for repository snapshots)
- `cryptography` for key generation and Ed25519 signing (optional at runtime, but not yet declared in `pyproject.toml`)

## Running

Run directly from the repository root without installing:

```bash
python3 -m mandos --help
```

Or install it in editable mode:

```bash
pip install -e .
mandos --help
```

## Usage

Typical workflow:

```bash
# 1. Create a snapshot of a repository (URL or absolute local path)
python3 -m mandos snapshot --repo https://github.com/example/project.git
python3 -m mandos snapshot --repo https://github.com/example/project.git --ref refs/tags/v1.0.0
python3 -m mandos snapshot --repo /absolute/path/to/local/repo

# 2. Run static analysis on an existing snapshot run
python3 -m mandos analisar --repo <run-id>

# 3. Inspect the active norm version and its gates
python3 -m mandos norma --ver

# 4. Issue a certificate for a run
python3 -m mandos emitir --emissor "Review Team" --output certificate.json

# 5. Verify an issued certificate
python3 -m mandos verificar <run-id> --caminho certificate.json
```

### Commands

| Command | Status | Description |
| --- | --- | --- |
| `mandos snapshot --repo <url\|path> [--ref REF]` | Working | Clones/reads the repository, computes the tree hash, builds a basic inventory, and saves a run under the XDG data directory. `--output/-o` is currently accepted but ignored. |
| `mandos analisar --repo <run-id>` | Working | Scans snapshot `.py` files for risky patterns (`pkexec`, `apt-get install`, tar extraction, symlink checks, writes without `O_NOFOLLOW`) and saves role states. |
| `mandos emitir [--emissor NAME] [--output FILE] [--chave KEY]` | Partial | Generates and "signs" a certificate. The default output path calls an unimported helper (`NameError`), and the `--chave` option is ignored by the core SHA-256 signer. |
| `mandos verificar <run-id> [--caminho FILE]` | Working | Checks required certificate fields and prints a summary. Signature verification is simplified. |
| `mandos norma --ver` | Working | Shows norm `0.1.0` gates. `--atualizar` only prints a notice. |
| `mandos revisar` | Not implemented | Mentioned in the CLI docstring, but no handler exists. |
| `mandos chave gerar\|listar` | Broken | Dispatch compares `parsed.acao` instead of `parsed.comando`, and `gerar` references a nonexistent `serialization.PrivateFormatTraditionalOpenSSL`. |

## Norm 0.1.0

The norm is packaged under `mandos/normas/0.1.0/` (`norma.md`, `checklist.md`, `regras.json`). It defines six gates:

| Gate | Requirement |
| --- | --- |
| G1 | Repository snapshot with SHA-256 tree hash |
| G2 | Inventory of languages, files, modules, and dependencies |
| G3 | Registration of requirements, ADRs, and build prompts |
| G4 | Human review of the traceability matrix |
| G5 | Record of findings, decisions, and accepted risks |
| G6 | Canonical JSON certificate generated and signed with a local Ed25519 key |

Gates are currently evaluated in simplified form in `Mandos.avaliar_gates`. To change process rules, add a new version directory rather than editing `0.1.0` in place.

## Storage

Mandos writes state to the user's XDG directories:

- Runs: `${XDG_DATA_HOME:-~/.local/share}/mandos/runs/<run-id>/run.json` (plus the cloned repository under `<run-id>/repo/`)
- Keys: `${XDG_CONFIG_HOME:-~/.config}/mandos/chaves/` according to `armazenamento.chaves_dir()`, while the CLI key commands hardcode `~/.mandos/keys`

JSON files are written atomically with mode `0600` via `utilitarios.escrever_json_atomico`. Generated runs and certificates (`mandos-certificado/`, `certificado-mandos/`) are gitignored.

## Project structure

```text
mandos/
  cli.py            Command-line interface and command handlers
  snapshot.py       Safe clone, tree hashing, and repository inventory
  core.py           Mandos seal, certificate generation, hashing-based signing
  modelo.py         Evidence, human decisions, and Ed25519 certificate model
  armazenamento.py  XDG paths and run persistence
  utilitarios.py    Shared helpers (atomic writes, canonical JSON, subprocess runner)
  papeis/
    aulie.py        Aulë — Builder
    vaire.py        Vairë — Reviewer
    orome.py        Oromë — Auditor
    mandos.py       Dead code with broken imports; do not use
  normas/0.1.0/     Norm rules, checklist, and documentation
```

There are two divergent classes named `CertificadoMandos`:

- `mandos/modelo.py` — schema `ed25519-local`; `assinar()` returns a signature string and imports `cryptography`. Used by the CLI.
- `mandos/core.py` — schema `hash-sha256-local`; `assinar()` returns `(signature_b64, fingerprint)` from a SHA-256 hash. Used by `mandos.core.Mandos`.

## Limitations

This is an early MVP. Expect rough edges:

- No test suite, linter, type checker, or CI configuration is present yet (`testes/`, `docs/`, `ferramentas/`, and `site/normas/0.1.0/` are empty placeholders).
- Certificate signatures are not cryptographically verified end to end; key storage paths are inconsistent.
- PDF output from `Mandos.emitir` depends on a nonexistent `core_pdf` module and is silently skipped.
- `mandos snapshot` treats only an absolute existing path as local; anything else is passed to `git clone`.
- `mandos analisar --repo` expects a `run_id` stored in the XDG runs directory, not a repository path.

## License

MIT

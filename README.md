# Mandos

**English** | [Português (Brasil)](README.pt-BR.md) | [Español](README.es.md)

Mandos is a local Python CLI and library for reproducible repository snapshots, read-only static analysis, explicit human review, and verifiable process certificates. It records findings and human decisions against an exact repository tree, blocks certificate issuance when required process gates are missing, and signs the canonical JSON certificate with Ed25519.

This is an independent free software project, not affiliated with the Tolkien Estate, Middle-earth Enterprises, or their licensees.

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
- Optional desktop GUI: GTK 3 and PyGObject (system packages such as `python3-gi` and `gir1.2-gtk-3.0`); the CLI works without them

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

## Desktop GUI (optional)

An optional GTK 3 desktop interface covers the full workflow using native widgets, the system theme (light/dark, fonts and icons), and no fixed palette.

To prepare the environment, install Mandos and create an application-menu shortcut in one step from the repository root:

```bash
./scripts/instalar-gui.sh
```

The script verifies Python 3.12+, `git` (warning only if missing) and GTK 3/PyGObject; creates or updates `.venv` with `--system-site-packages`; installs Mandos in editable mode; creates the `~/.local/bin/mandos-gui` launcher; and writes the icon and `${XDG_DATA_HOME:-~/.local/share}/applications/mandos.desktop`. It never uses `sudo` or installs system packages. Useful options: `--sem-atalho` (prepare `.venv` only), `--recriar-venv`, `--remover` and `--ajuda`. After running it, look for **Mandos** in the application menu. System packages are still required for GTK 3 + PyGObject (for example `python3-gi` and `gir1.2-gtk-3.0` on Debian/Ubuntu, `python-gobject` and `gtk3` on Fedora, `python-gobject` and `gtk3` on Arch).

You can also open the GUI directly:

```bash
python3 -m mandos gui
python3 -m mandos gui --run-id <run-id>
```

The GUI provides snapshot creation (with optional analysis), run list and G1–G6 gate strip, findings filters/detail and explicit human decisions, review of G3/G4/G5 confirmations, JSON/PDF certificate emission, certificate verification, Ed25519 key management, and standard viewing/update/reissue. It reuses the same core logic and shared `mandos/servicos.py` helpers as the CLI. PyGObject is optional and lazily imported; if GTK 3/PyGObject or a display is unavailable, `mandos gui` fails gracefully with guidance while the CLI keeps working.

Long operations run off the GTK main thread and update the UI via `GLib.idle_add`; the reviewer name, decisions, gate confirmations and signing are never filled or approved automatically. See `docs/guia-uso.md` (usage guide, Portuguese) and `docs/interface-grafica.md` (architecture and limitations, Portuguese).

## Commands

| Command | Description |
| --- | --- |
| `mandos snapshot --repo <url\|path> [--ref REF] [--output DIR] [--run-id ID] [--inventario-only]` | Creates a run with a safe snapshot, deterministic SHA-256 `tree_hash`, initial inventory, and history. Remote clones use a temporary bare clone plus `git archive`; repository hooks/scripts are never executed. |
| `mandos analisar --repo <run-id\|run-path> [--interativo]` | Runs Aulë (inventory/artifacts), Oromë (versioned static rules), and Vairë (traceability/gaps) without executing repository code. |
| `mandos revisar [run-id] [--revisor NAME] [--decisoes FILE] [--status]` | Interactive incremental human review, non-interactive JSON review, or gate status report. Defaults to the most recent run. |
| `mandos emitir [--run-id ID] [--emissor NAME] [--output JSON] [--pdf [PDF]] [--chave PRIVADA] [--norma VERSAO]` | Blocks if any of gates G1–G5 is pending; marks G6 met, signs canonical JSON with Ed25519, saves `<run_dir>/certificado-mandos.json` by default, optionally generates a readable PDF. |
| `mandos verificar [run-id] [--caminho JSON] [--chave PUBLICA]` | Verifies schema, required fields, gates, standard, status/expiry, fingerprint, and Ed25519 signature. Exit code `0` valid, `1` invalid/error. |
| `mandos chave gerar [--output DIR] [--forcar]` / `mandos chave listar` | Generates/lists local Ed25519 keys under `${XDG_CONFIG_HOME:-~/.config}/mandos/chaves/`. |
| `mandos norma --ver [VERSAO]` / `--listar` / `--atualizar` / `--reemitir RUN_ID [--norma VERSAO]` | Shows packaged standards, checks the remote standard index with offline fallback/cache, or reissues a certificate under another standard while preserving history. |
| `mandos gui [--run-id ID]` | Opens the optional GTK 3 desktop GUI selecting the given run (ID, unique prefix or run path). Requires GTK 3 + PyGObject. |

## Standard and gates

Standard files live under `mandos/normas/<version>/` (`norma.md`, `checklist.md`, `regras.json`, `regras_estaticas.json`). The active version is loaded from the highest packaged semantic version; `0.1.0` is immutable once published. To change process rules, add a new version directory.

Standard `0.1.0` defines six gates:

| Gate | Requirement |
| --- | --- |
| G1 | Snapshot with valid SHA-256 tree hash |
| G2 | Complete inventory: languages, files, modules, dependencies |
| G3 | Requirements/ADR/build-prompt records reviewed and confirmed |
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

Canonical signing covers every field except `assinatura`, using sorted keys, fixed separators, UTF-8, sorted findings/decisions. Verification can use the embedded public key, a matching local key fingerprint, or an explicit `--chave`, and distinguishes invalid signature, missing fields, unknown key, expired/revoked certificate, unknown standard, and pending gates. Older certificates remain valid under the `norma_versao` they declare; reissuance preserves prior emissions in `emissoes_anteriores`.

The optional PDF is a readable representation (A4, Helvetica/WinAnsi, multiple pages) generated with the standard library; cryptographic validity remains in the signed canonical JSON. Mandos does not run tests; the team may run them on its own, and doing so is optional and does not affect eligibility in the MVP. Mandos does not replace SAST or DAST: SAST analyzes code without executing it, and DAST tests the running application.

## Storage

- Runs: `${XDG_DATA_HOME:-~/.local/share}/mandos/runs/<run-id>/run.json` plus extracted snapshot under `<run-id>/repo/` (unless `--inventario-only` on a local path)
- Keys: `${XDG_CONFIG_HOME:-~/.config}/mandos/chaves/` (`privada.pem` mode `0600`, `publica.pem`, `fingerprint`)
- Standard update cache: `${XDG_DATA_HOME:-~/.local/share}/mandos/norma-remota.json`
- Default certificate: `<run_dir>/certificado-mandos.json` (plus `.pdf` when `--pdf` is used)

JSON state is written atomically with mode `0600` via `utilitarios.escrever_json_atomico`. Generated runs and certificates are gitignored.

## Static site and documentation

```bash
python3 ferramentas/gerar-site.py   # regenerates self-contained multilingual site/
bash ferramentas/rodar-testes.sh    # compileall + unittest suite
```

- `site/index.html`, `site/en/index.html`, `site/es/index.html` — localized homepages with animated SVG infographics, light/dark theme and language switcher
- `site/documentacao/` — published documentation pages rendered from `docs/`; `site/en/documentacao/` and `site/es/documentacao/` are localized documentation hubs
- `site/normas/index.html`, `site/normas/index.json`, `site/normas/0.1.0/` — generated static standard pages and update index
- `ferramentas/site/` — site source assets: CSS, theme script, SVG diagrams and pt/en/es text catalogs (stdlib-only generator)
- `docs/arquitetura.md` — roles, flow, modules, security invariants
- `docs/fluxo-revisao.md` — review workflow, decisions, gates G1–G6
- `docs/certificado.md` — schema, canonicalization, signing, verification, historical validity
- `docs/norma.md` — packaged standard structure, update checks, adding new versions
- `docs/limitacoes.md` — self-declaration scope and MVP limitations
- `docs/origem-e-referencias.md` — origin, inspiration, translation credits and references (Portuguese)
- `docs/exemplo-validacao.md` — end-to-end validation example on a local repository
- `docs/interface-grafica.md` — GTK 3 GUI architecture, screens, review guarantees and limitations (Portuguese)
- `docs/guia-uso.md` — step-by-step GUI usage guide and troubleshooting (Portuguese)
- `README.pt-BR.md` and `README.es.md` — Portuguese and Spanish translations of this README

## Project structure

```text
mandos/
  cli.py            Command-line interface
  core.py           Mandos seal, certificate emission and verification
  modelo.py         Evidence, human decisions, single CertificadoMandos
  analise.py        Orchestrates Aulë, Oromë, Vairë
  revisao.py        Interactive/JSON human review and gates status
  servicos.py       Shared emission/reissue/certificate-path helpers for CLI and GUI
  snapshot.py       Safe snapshots and deterministic tree_hash
  armazenamento.py  XDG paths, run resolution and atomic persistence
  normas.py         Versioned standards, gate evaluation, update check
  pdf.py            Minimal stdlib PDF generator
  chaves.py         Local Ed25519 keys and fingerprints
  arquivos.py       Safe snapshot file iteration/reading
  inventario.py     Static inventory and manifest parsing
  utilitarios.py    Atomic writes, canonical JSON, helpers
  papeis/
    aulie.py        Aulë — Builder
    vaire.py        Vairë — Reviewer
    orome.py        Oromë — Auditor
  gui/              Optional GTK 3 GUI (lazy PyGObject import, no gi on CLI import)
    aplicacao.py    Gtk.Application and display check
    janela.py       Main window, run list, gates, reviewer, background tasks
    dialogos.py     Snapshot, verification, keys and standard dialogs
    controladores.py GTK-free presentation logic (states, filters, validation)
    telas/          Summary, findings, review and emission screens
    widgets.py      Native GTK widget helpers
  normas/0.1.0/     Standard rules, static rules, checklist, documentation
scripts/
  instalar-gui.sh   Venv setup, editable install and application-menu shortcut
  mandos.svg        Application icon installed by the GUI setup script
testes/             unittest suite with isolated XDG and synthetic Git repos
ferramentas/        Test runner, static site generator and site source assets
site/               Generated static site (pt/en/es homepages, docs and standards)
docs/               Portuguese architecture/certificate/standard/limitations docs
```

## Inspiration and references

Mandos was inspired by the article **["Vibe Coding: From Function Points to Trust Metrics"](https://ifpug.org/2026/12/16/metricviews-article-vibe-coding-from-function-points-to-trust-metrics-now-translated-into-four-additional-languages)** by **Tetyana Komarova** (IFPUG MetricViews), translated into Spanish by **Ivan Pinedo**. The project does not implement the article's proposed trust-metric clusters, does not calculate Function Points or SNAP, and is not affiliated with or endorsed by IFPUG, the author or the translator. A Portuguese reading version was produced with AI assistance for study only and is not published. See [`docs/origem-e-referencias.md`](docs/origem-e-referencias.md) (in Portuguese) for the full credits and the scope of that inspiration.

## Limitations

This is a local MVP and a **verifiable self-declaration**, not an independent audit. Static analysis is heuristic, read-only, never executes repository code, and cannot prove the absence of defects. Documentation files (`.md`, `.rst`, `.txt`, etc.) are skipped by default so illustrative examples do not become findings; a rule can opt in via `incluir_documentacao` or `extensoes`. Binary/large files, symlinks, ignored dependency/build directories, and submodules are not analyzed. The certificate confirms integrity and authorship by the embedded key/fingerprint, not civil identity; there is no distributed revocation list or timestamp authority. The GUI is optional and depends on the system GTK 3 theme/display; the run list scans the XDG runs directory, so runs created with a custom output directory outside XDG are not listed after restarting. The `scripts/instalar-gui.sh` shortcut is local user configuration, not a Flatpak or system package. See `docs/limitacoes.md` for details (in Portuguese).

## License

MIT

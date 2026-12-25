# AGENTS.md

Mandos is a Portuguese-language Python CLI/library (>=3.12, stdlib at runtime) for repository snapshots, human review, static findings, and signed JSON certificates. Keep code, CLI output, docs, and accented identifiers/class names (`Aulë`/`Aule`, `Vairë`, `Oromë`) in Portuguese.

## Running and verifying

- Run from the repo root without installing: `python3 -m mandos <cmd>` (entry point is `mandos.cli:main`; `python3 -m mandos --help`).
- There is no test suite (`testes/` is empty), no lint/typecheck/CI config, and no `README.md` (though `pyproject.toml` declares `readme = "README.md"`). Verify changes with focused `python3 -m mandos ...` runs or `python3 -m compileall mandos`; don't assume pytest/ruff/mypy are configured.
- `docs/`, `ferramentas/`, `testes/`, and `site/normas/0.1.0/` are currently empty placeholders.
- `cryptography` is imported by `mandos/modelo.py` and `mandos chave gerar` but is **not** a declared dependency in `pyproject.toml`.

## State and filesystem side effects

- Runs are stored under `${XDG_DATA_HOME:-~/.local/share}/mandos/runs/<run_id>/run.json` (`mandos/armazenamento.py`). Never commit generated runs or certificates (`mandos-certificado/`, `certificado-mandos/` are gitignored).
- Key directories disagree: `armazenamento.chaves_dir()` points to `${XDG_CONFIG_HOME:-~/.config}/mandos/chaves`, while `mandos chave gerar/listar` hardcode `~/.mandos/keys`. Check both when debugging key lookup.
- `mandos snapshot --repo` only treats an **absolute existing path** as local; anything else is passed to `git clone` (external `git` required). `--output/-o` is accepted but ignored: snapshots always go to the XDG runs dir.
- Use `utilitarios.escrever_json_atomico` (atomic, creates parent dirs, mode 0600). `modelo.salvar_json_atomico` is older: no parent `mkdir`, uses `os.rename`, and has an `UnboundLocalError` risk if `mkstemp` fails.

## Architecture and traps

- CLI (`mandos/cli.py`) wires `snapshot.py` + three role modules in `mandos/papeis/` (`Aule`, `Vairë`, `Oromë`) + `core.Mandos` (the seal). Norm rules live under `mandos/normas/<version>/` (`regras.json` gates G1–G6, `checklist.md`, `norma.md`), packaged via `[tool.setuptools.package-data]`. To change process rules, add a new version directory; don't edit prior versions in place. `cmd_norma_ver` currently hardcodes `0.1.0`.
- There are **two divergent `CertificadoMandos` classes** with the same name:
  - `mandos/modelo.py`: schema `ed25519-local`; `assinar()` returns a `str` and calls `cryptography`; used by the CLI (`cli.py`).
  - `mandos/core.py`: schema `hash-sha256-local`; `assinar()` is a SHA-256 hash and returns `(assinatura_b64, fingerprint)`; used by `mandos.core.Mandos`.
  Pick the right one before editing signing/certificate logic.
- `mandos/papeis/mandos.py` is dead code with broken relative imports (`.papeis.aulie`, `.armazenamento`, `.cert_pdf`); don't import or extend it. `mandos/__init__.py` re-exports `Mandos` from `mandos.cli`, which happens to import it from `mandos.core`.
- Known broken/unfinished CLI paths — verify before relying on them:
  - `mandos chave ...` dispatch tests `parsed.acao == "chave"` instead of `parsed.comando == "chave"`, so subcommands are unreachable.
  - `cmd_emitir` calls unimported `escrever_json_atomico` (`NameError`); its "last run" is actually the oldest because `listar_runs()` sorts descending and it uses `runs[-1]`.
  - `cmd_chave_gerar` uses nonexistent `serialization.PrivateFormatTraditionalOpenSSL`.
  - `--chave` passed to `mandos emitir` is ignored by the core hash signer; `core.emitir` tries to import nonexistent `core_pdf` (silently ignored) and `papeis/mandos.py` references nonexistent `cert_pdf`.
  - `mandos analisar --repo` expects a `run_id` present in the XDG runs dir, not a repo path.

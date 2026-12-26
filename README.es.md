# Mandos

[English](README.md) | [Português (Brasil)](README.pt-BR.md) | **Español**

Mandos es una CLI y biblioteca de Python local para snapshots reproducibles de repositorios, análisis estático de solo lectura, revisión humana explícita y certificados de proceso verificables. Registra hallazgos y decisiones humanas contra un árbol exacto del repositorio, bloquea la emisión de certificados cuando faltan gates obligatorios del proceso y firma el certificado JSON canónico con Ed25519.

Proyecto independiente de software libre, sin vínculo con Tolkien Estate, Middle-earth Enterprises ni sus licenciatarios.

El proyecto toma el nombre de Mandos, el guardián de las estancias de los muertos en el legendario de Tolkien. El proceso se organiza en tres roles y un sello:

| Rol | Módulo | Responsabilidad |
| --- | --- | --- |
| **Aulë** — Constructor | `mandos/papeis/aulie.py` | Inventario del snapshot, lenguajes/dependencias, artefactos de requisitos/ADR/prompts |
| **Vairë** — Revisor | `mandos/papeis/vaire.py` | Matriz conservadora de trazabilidad, brechas explícitas, estructuras de decisiones humanas |
| **Oromë** — Auditor | `mandos/papeis/orome.py` | Comprobaciones adversarias de solo lectura con reglas versionadas |
| **Mandos** — El Sello | `mandos/core.py` | Evaluación de gates, generación del certificado canónico, firma y verificación con Ed25519 |

Ningún agente de IA aprueba ni firma en nombre de una persona. Toda decisión y confirmación de gate exige una persona revisora identificada, una justificación no vacía y un timestamp.

## Requisitos

- Python 3.12 o superior
- `cryptography>=43` (declarado en `pyproject.toml`)
- `git` en el `PATH` para snapshots de repositorios (repositorios Git locales y clones remotos)
- GUI de escritorio opcional: GTK 3 y PyGObject (paquetes del sistema como `python3-gi` y `gir1.2-gtk-3.0`); la CLI funciona sin ellos

## Instalación y ejecución

Ejecutar desde la raíz del repositorio sin instalar:

```bash
python3 -m mandos --help
python3 -m unittest discover -s testes -v
```

O crear un entorno virtual e instalar en modo editable (recomendado; no use `--break-system-packages`):

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -e .
mandos --help
```

## Flujo típico

```bash
# 1. Crear un snapshot reproducible (ruta local absoluta o URL Git)
python3 -m mandos snapshot --repo /ruta/absoluta/al/proyecto
# python3 -m mandos snapshot --repo git@github.com:org/proyecto.git --ref refs/tags/v1.0.0
# opcional: --output DIR, --run-id ID, --inventario-only (solo ruta local)

# 2. Ejecutar análisis estático de solo lectura sobre el snapshot
python3 -m mandos analisar --repo <run-id>

# 3. Revisar hallazgos y confirmar gates de forma interactiva (o usar --decisoes JSON)
python3 -m mandos revisar <run-id>
python3 -m mandos revisar <run-id> --status

# 4. Generar una pareja de claves Ed25519 local una vez (clave privada en modo 0600)
python3 -m mandos chave gerar

# 5. Emitir el certificado firmado (JSON por defecto; PDF opcional)
python3 -m mandos emitir --run-id <run-id> --emissor "Equipo de Revisión" --pdf

# 6. Verificar el certificado emitido (clave pública integrada o --chave publica.pem)
python3 -m mandos verificar <run-id> --caminho <certificado.json>
```

Ejemplo de archivo de revisión no interactiva:

```json
{
  "revisor": "María Revisora",
  "decisoes": [
    {
      "achado_id": "achado-0001",
      "decisao": "risco_aceito",
      "justificativa": "Aceptado temporalmente; corrección planificada.",
      "severidade_ajustada": "media"
    }
  ],
  "confirmacoes": {
    "registros": {"confirmado": true, "justificativa": "Registros verificados."},
    "rastreabilidade": {"confirmado": true, "justificativa": "Matriz verificada."},
    "achados": {"confirmado": true, "justificativa": "Hallazgos y decisiones verificados."}
  }
}
```

```bash
python3 -m mandos revisar <run-id> --decisoes decisoes.json
```

## GUI de escritorio (opcional)

Una interfaz de escritorio opcional en GTK 3 cubre el flujo completo usando widgets nativos, el tema del sistema (claro/oscuro, fuentes e iconos) y sin paleta fija.

Para preparar el entorno, instalar Mandos y crear el atajo en el menú de aplicaciones en un solo paso, desde la raíz del repositorio:

```bash
./scripts/instalar-gui.sh
```

El script verifica Python 3.12+, `git` (solo avisa si falta) y GTK 3/PyGObject; crea o actualiza `.venv` con `--system-site-packages`; instala Mandos en modo editable; crea el lanzador `~/.local/bin/mandos-gui`; y escribe el icono y `${XDG_DATA_HOME:-~/.local/share}/applications/mandos.desktop`. No usa `sudo` ni instala paquetes del sistema. Opciones útiles: `--sem-atalho` (prepara solo el `.venv`), `--recriar-venv`, `--remover` y `--ajuda`. Después de ejecutarlo, busque **Mandos** en el menú de aplicaciones. Los paquetes del sistema siguen siendo necesarios para GTK 3 + PyGObject (por ejemplo `python3-gi` y `gir1.2-gtk-3.0` en Debian/Ubuntu, `python-gobject` y `gtk3` en Fedora y Arch).

También se puede abrir la GUI directamente:

```bash
python3 -m mandos gui
python3 -m mandos gui --run-id <run-id>
```

La GUI ofrece creación de snapshots (con análisis opcional), lista de ejecuciones y franja de gates G1–G6, filtros/detalle de hallazgos y decisiones humanas explícitas, revisión de confirmaciones G3/G4/G5, emisión de certificados JSON/PDF, verificación de certificados, gestión de claves Ed25519 y visualización/actualización/reemisión de normas. Reutiliza la misma lógica central y los mismos ayudantes de `mandos/servicos.py` que la CLI. PyGObject es opcional y se importa de forma diferida; si GTK 3/PyGObject o un display no están disponibles, `mandos gui` falla con orientación amigable mientras la CLI sigue funcionando.

Las operaciones largas se ejecutan fuera del hilo principal de GTK y actualizan la interfaz mediante `GLib.idle_add`; el nombre de la persona revisora, las decisiones, las confirmaciones de gate y la firma nunca se completan ni aprueban automáticamente. Véase `docs/guia-uso.md` (guía de uso, portugués) y `docs/interface-grafica.md` (arquitectura y limitaciones, portugués).

## Comandos

| Comando | Descripción |
| --- | --- |
| `mandos snapshot --repo <url\|path> [--ref REF] [--output DIR] [--run-id ID] [--inventario-only]` | Crea una ejecución con snapshot seguro, `tree_hash` SHA-256 determinista, inventario inicial e historial. Los clones remotos usan un clon bare temporal más `git archive`; los hooks/scripts del repositorio nunca se ejecutan. |
| `mandos analisar --repo <run-id\|run-path> [--interativo]` | Ejecuta Aulë (inventario/artefactos), Oromë (reglas estáticas versionadas) y Vairë (trazabilidad/brechas) sin ejecutar código del repositorio. |
| `mandos revisar [run-id] [--revisor NAME] [--decisoes FILE] [--status]` | Revisión humana incremental interactiva, revisión no interactiva por JSON o informe de estado de los gates. Por defecto, la ejecución más reciente. |
| `mandos emitir [--run-id ID] [--emissor NAME] [--output JSON] [--pdf [PDF]] [--chave PRIVADA] [--norma VERSAO]` | Bloquea si cualquiera de los gates G1–G5 está pendiente; marca G6 como cumplido, firma el JSON canónico con Ed25519, guarda `<run_dir>/certificado-mandos.json` por defecto y genera opcionalmente un PDF legible. |
| `mandos verificar [run-id] [--caminho JSON] [--chave PUBLICA]` | Verifica esquema, campos obligatorios, gates, norma, estado/vigencia, huella digital y firma Ed25519. Código de salida `0` válido, `1` inválido/error. |
| `mandos chave gerar [--output DIR] [--forcar]` / `mandos chave listar` | Genera/lista claves Ed25519 locales en `${XDG_CONFIG_HOME:-~/.config}/mandos/chaves/`. |
| `mandos norma --ver [VERSAO]` / `--listar` / `--atualizar` / `--reemitir RUN_ID [--norma VERSAO]` | Muestra normas incluidas, consulta el índice remoto de normas con respaldo/caché sin conexión o reemite un certificado bajo otra norma preservando el historial. |
| `mandos gui [--run-id ID]` | Abre la GUI de escritorio opcional en GTK 3 seleccionando la ejecución indicada (ID, prefijo único o ruta de la ejecución). Requiere GTK 3 + PyGObject. |

## Norma y gates

Los archivos de la norma viven en `mandos/normas/<version>/` (`norma.md`, `checklist.md`, `regras.json`, `regras_estaticas.json`). La versión activa se carga desde la mayor versión semántica incluida; `0.1.0` es inmutable una vez publicada. Para cambiar reglas de proceso, agregue un nuevo directorio de versión.

La norma `0.1.0` define seis gates:

| Gate | Requisito |
| --- | --- |
| G1 | Snapshot con hash de árbol SHA-256 válido |
| G2 | Inventario completo: lenguajes, archivos, módulos, dependencias |
| G3 | Registros de requisitos/ADR/prompts de construcción revisados y confirmados |
| G4 | Revisión humana de la matriz de trazabilidad confirmada |
| G5 | Hallazgos, decisiones y riesgos aceptados registrados; todos los hallazgos decididos |
| G6 | Certificado JSON canónico generado y firmado con una clave Ed25519 local |

G1–G5 se evalúan antes de la emisión; G6 es la propia etapa de emisión/firma. Cualquier gate obligatorio pendiente bloquea la emisión con un informe de pendientes. `mandos norma --atualizar` consulta `MANDOS_NORMA_URL` o la dirección predeterminada `https://brunogiubilei.github.io/mandos/normas/index.json`, almacena en caché el último resultado y degrada al modo sin conexión ante errores de red.

## Certificado

El esquema del certificado es `mandos-certificado-0.1.0`. Incluye:

- `esquema`, `emissor`, `revisor`, `repo_url`, `repo_ref`, `commit`, `tree_hash`, `run_id`, `norma_versao`, `ferramenta_versao`, `criado_em`;
- `achados` (id, tipo, severidad, archivo/línea, evidencia, recomendación, regla/versión, hash del archivo) y `decisoes` (decisión, revisor, justificación, timestamp, severidad ajustada opcional);
- `gates` G1–G6 con estado/evidencias;
- `assinatura_tipo = "ed25519-local"`, `chave_publica` PEM, `chave_publica_fingerprint` (SHA-256 del DER SubjectPublicKeyInfo) y `assinatura` en base64;
- `status`, `validade`, `valido_ate` y `limitacoes`.

La firma canónica cubre todos los campos excepto `assinatura`, con claves ordenadas, separadores fijos, UTF-8 y hallazgos/decisiones ordenados. La verificación puede usar la clave pública integrada, una huella digital de clave local coincidente o `--chave` explícito, y distingue firma inválida, campos ausentes, clave desconocida, certificado expirado/revocado, norma desconocida y gates pendientes. Los certificados antiguos siguen siendo válidos bajo la `norma_versao` que declaran; la reemisión preserva emisiones anteriores en `emissoes_anteriores`.

El PDF opcional es una representación legible (A4, Helvetica/WinAnsi, varias páginas) generada con la biblioteca estándar; la validez criptográfica permanece en el JSON canónico firmado. Mandos no ejecuta pruebas; el equipo puede ejecutarlas por su cuenta, y hacerlo es opcional y no afecta la elegibilidad en el MVP. Mandos no sustituye a SAST ni a DAST: SAST analiza el código sin ejecutarlo y DAST prueba la aplicación en ejecución.

## Almacenamiento

- Ejecuciones: `${XDG_DATA_HOME:-~/.local/share}/mandos/runs/<run-id>/run.json` más el snapshot extraído en `<run-id>/repo/` (salvo `--inventario-only` en una ruta local)
- Claves: `${XDG_CONFIG_HOME:-~/.config}/mandos/chaves/` (`privada.pem` modo `0600`, `publica.pem`, `fingerprint`)
- Caché de actualización de la norma: `${XDG_DATA_HOME:-~/.local/share}/mandos/norma-remota.json`
- Certificado predeterminado: `<run_dir>/certificado-mandos.json` (más `.pdf` cuando se usa `--pdf`)

El estado JSON se escribe de forma atómica con modo `0600` mediante `utilitarios.escrever_json_atomico`. Las ejecuciones y certificados generados están en `.gitignore`.

## Sitio estático y documentación

```bash
python3 ferramentas/gerar-site.py   # regenera el sitio/ multilingüe autocontenido
bash ferramentas/rodar-testes.sh    # compileall + suite unittest
```

- `site/index.html`, `site/en/index.html`, `site/es/index.html` — páginas de inicio localizadas con infografías SVG animadas, tema claro/oscuro, selector de idioma y sección "Empezar"
- `site/documentacao/` — páginas de documentación publicadas desde `docs/`; `site/en/documentacao/` y `site/es/documentacao/` son centros de documentación localizados
- `site/normas/index.html`, `site/normas/index.json`, `site/normas/0.1.0/` — páginas estáticas de normas e índice de actualización generados
- `ferramentas/site/` — recursos fuente del sitio: CSS, script de tema, diagramas SVG y catálogos de texto pt/en/es (generador solo con biblioteca estándar)
- `docs/arquitetura.md` — roles, flujo, módulos e invariantes de seguridad
- `docs/fluxo-revisao.md` — flujo de revisión, decisiones y gates G1–G6
- `docs/certificado.md` — esquema, canonicalización, firma, verificación y validez histórica
- `docs/norma.md` — estructura de la norma incluida, consulta de actualización y nuevas versiones
- `docs/limitacoes.md` — alcance de la autodeclaración y limitaciones del MVP
- `docs/origem-e-referencias.md` — origen, inspiración, créditos de traducción y referencias (en portugués)
- `docs/exemplo-validacao.md` — ejemplo de validación completo en un repositorio local
- `docs/interface-grafica.md` — arquitectura de la GUI GTK 3, pantallas, garantías de revisión y limitaciones
- `docs/guia-uso.md` — guía paso a paso de uso de la GUI y solución de problemas
- `README.md` y `README.pt-BR.md` — versiones en inglés y portugués de este README

## Estructura del proyecto

```text
mandos/
  cli.py            Interfaz de línea de comandos
  core.py           Sello Mandos, emisión y verificación de certificados
  modelo.py         Evidencia, decisiones humanas, único CertificadoMandos
  analise.py        Orquesta Aulë, Oromë y Vairë
  revisao.py        Revisión humana interactiva/JSON y estado de los gates
  servicos.py       Ayudantes compartidos de emisión/reemisión/ruta de certificado para CLI y GUI
  snapshot.py       Snapshots seguros y tree_hash determinista
  armazenamento.py  Rutas XDG, resolución de ejecuciones y persistencia atómica
  normas.py         Normas versionadas, evaluación de gates y consulta de actualización
  pdf.py            Generador PDF mínimo con la biblioteca estándar
  chaves.py         Claves Ed25519 locales y huellas digitales
  arquivos.py       Iteración/lectura segura de archivos del snapshot
  inventario.py     Inventario estático y lectura de manifests
  utilitarios.py    Escrituras atómicas, JSON canónico y ayudantes
  papeis/
    aulie.py        Aulë — Constructor
    vaire.py        Vairë — Revisor
    orome.py        Oromë — Auditor
  gui/              GUI GTK 3 opcional (importación diferida de PyGObject, sin gi al importar la CLI)
    aplicacao.py    Gtk.Application y verificación de display
    janela.py       Ventana principal, lista de ejecuciones, gates, revisor y tareas en segundo plano
    dialogos.py     Diálogos de snapshot, verificación, claves y norma
    controladores.py Lógica de presentación sin GTK (estados, filtros, validación)
    telas/          Pantallas de resumen, hallazgos, revisión y emisión
    widgets.py      Ayudantes de widgets GTK nativos
  normas/0.1.0/     Reglas de la norma, reglas estáticas, checklist y documentación
scripts/
  instalar-gui.sh   Preparación del venv, instalación editable y atajo en el menú de aplicaciones
  mandos.svg        Icono de la aplicación instalado por el script de la GUI
testes/             Suite unittest con XDG aislado y repositorios Git sintéticos
ferramentas/        Ejecutor de pruebas, generador del sitio estático y recursos fuente del sitio
site/               Sitio estático generado (páginas pt/en/es, docs y normas)
docs/               Documentación en portugués de arquitectura/certificado/norma/limitaciones
```

## Inspiración y referencias

Mandos se inspiró en el artículo **["Vibe Coding: From Function Points to Trust Metrics"](https://ifpug.org/2026/12/16/metricviews-article-vibe-coding-from-function-points-to-trust-metrics-now-translated-into-four-additional-languages)**, de **Tetyana Komarova** (IFPUG MetricViews), traducido al español por **Ivan Pinedo**. El proyecto no implementa los clústeres de métricas de confianza propuestos en el artículo, no calcula Puntos de Función ni SNAP y no tiene vínculo ni endoso de IFPUG, de la autora ni del traductor. Se produjo una versión de lectura en portugués con apoyo de IA solo para estudio y no se publica. Consulte [`docs/origem-e-referencias.md`](docs/origem-e-referencias.md) (en portugués) para los créditos completos y los límites de esa inspiración.

## Limitaciones

Este es un MVP local y una **autodeclaración verificable**, no una auditoría independiente. El análisis estático es heurístico, de solo lectura, nunca ejecuta código del repositorio y no puede probar la ausencia de defectos. Los archivos de documentación (`.md`, `.rst`, `.txt`, etc.) se omiten por defecto para que los ejemplos ilustrativos no se conviertan en hallazgos; una regla puede optar por incluirlos mediante `incluir_documentacao` o `extensoes`. Archivos binarios/grandes, symlinks, directorios de dependencia/build ignorados y submódulos no se analizan. El certificado confirma integridad y autoría mediante la clave/huella digital integradas, no identidad civil; no hay lista de revocación distribuida ni autoridad de timestamp. La GUI es opcional y depende del tema/display GTK 3 del sistema; la lista de ejecuciones recorre el directorio XDG de ejecuciones, por lo que las ejecuciones creadas con un directorio de salida personalizado fuera de XDG no aparecen tras reiniciar. El atajo de `scripts/instalar-gui.sh` es configuración local del usuario, no un Flatpak ni un paquete del sistema. Véase `docs/limitacoes.md` para más detalles.

## Licencia

MIT

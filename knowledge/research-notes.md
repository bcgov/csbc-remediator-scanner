Investigación del 13–14 de octubre de 2026. Template agnóstico de herramienta (Claude Code, GitHub Copilot, Codex/ChatGPT, Cursor, Gemini CLI, modelos locales).
**Leyenda**
- ✅ Verificado en fuente primaria o independiente
- ⚠️ Afirmado por el autor o el proveedor, sin verificación independiente
- ❓ No verificado / inferencia propia
---
## 1. Resumen
- **Decisión:** usar **un solo agente** que recorre una **estructura de carpetas** (método ICM), en vez de un sistema multi-agente o un framework.
- **Por qué:** es más barato en tokens, se puede auditar en git, no depende de un framework que quede obsoleto y funciona con cualquier herramienta que lea archivos.
- **Memoria:** carpeta `knowledge/` con formato estilo OKF (markdown + YAML, versionado en git).
- **Mejora continua:** si un problema se repite, se corrige la fuente (instrucciones), no solo el output.
- **Multi-agente** se reserva para tareas grandes y paralelizables, cuando haya evidencia de que hace falta.
---
## 2. Hallazgos
### 2.1 Un agente vs. multi-agente
- ✅ Anthropic: muchos equipos invirtieron meses en arquitecturas multi-agente y luego vieron que mejorar el prompt de un solo agente daba resultados equivalentes. Los sistemas multi-agente usan entre **3 y 10 veces más tokens**. Multi-agente rinde mejor en tres casos: contexto contaminado, tareas paralelizables o especialización que mejora la selección de herramientas.
- ✅ Cognition (Devin) publicó "Don't Build Multi-Agents": los sistemas multi-agente son frágiles, difíciles de depurar y los agentes con contexto parcial toman decisiones que chocan. Meses después matizó: implementaron algunos flujos multi-agente específicos.
### 2.2 Ruflo (antes Claude Flow)
- ✅ Capa de orquestación open source (MIT) **sobre** Claude Code/Codex: swarms con agente "queen", más de 60 agentes, memoria propia, más de 300 herramientas MCP.
- ⚠️ Las cifras de ahorro (50–75% de tokens) vienen del proyecto o de guías que lo promocionan. No hay benchmarks independientes.
- **Conclusión:** no sirve como base; agrega complejidad. Como mucho, un experimento acotado.
### 2.3 ICM — Interpretable Context Methodology (Jake Van Clief)
- ✅ Paper en arXiv (2603.16021, v2 del 18-mar-2026), con coautor David McDermott, afiliación "Eduba, University of Edinburgh". Es un **preprint, sin revisión de pares**.
- ✅ Idea central: carpetas numeradas = etapas; archivos markdown = instrucciones y contexto; un agente lee los archivos correctos en el momento correcto; scripts locales hacen lo que no necesita IA.
- ✅ **5 capas de contexto:**
| Capa | Archivo | Pregunta que responde | Tokens aprox. ⚠️ |
|---|---|---|---|
| 0 | Archivo de identidad (CLAUDE.md en el paper) | ¿Dónde estoy? | ~800 |
| 1 | CONTEXT.md raíz | ¿Adónde voy? | ~300 |
| 2 | CONTEXT.md de cada etapa | ¿Qué hago? (Inputs / Process / Outputs) | 200–500 |
| 3 | references/, governance/ | ¿Qué reglas aplican? (estable entre corridas) | 500–2.000 |
| 4 | output/ | ¿Con qué trabajo? (cambia en cada corrida) | varía |
- ⚠️ Según el paper, cada etapa carga 2.000–8.000 tokens, contra más de 40.000 si se carga todo de una vez. Son ejemplos del autor, no una medición controlada.
- ✅ **Límites que reconoce el propio paper:** datos informales de una comunidad de 52 miembros, solo por invitación (sesgo de selección y de entusiasmo); ninguna comparación controlada contra cargar todo el contexto; probado solo con Claude Opus/Sonnet 4.6.
- ✅ **Dónde no sirve, según el paper:** colaboración multi-agente en tiempo real, sistemas con muchos usuarios concurrentes y ramificación automática compleja.
- ✅ **Principio "edita la fuente":** corregir el output es como parchar el binario (arregla esta corrida); corregir la instrucción o la referencia arregla todas las futuras. Si se corrige lo mismo varias veces, eso indica que hay que cambiar la fuente.
- ✅ **Quién es Jake:** ex marine de EE.UU. (enlistado en 2015), graduado de Flagler College en ciencia política. Tiene una comunidad en Skool (Clief Notes) con nivel gratis y un VIP de $97/mes. ❓ No confirmé su cargo exacto en Edinburgh.
- ❓ Casi no hay opinión independiente: lo que aparece viene de su comunidad o de gente que lo adoptó. No encontré críticas en Reddit ni Hacker News.
### 2.4 OKF — Open Knowledge Format (memoria)
- ✅ Especificación de Google Cloud (v0.1, junio 2026; algunas implementaciones ya usan v0.2): una carpeta de archivos markdown con encabezado YAML, enlazados entre sí, con un `index.md` por carpeta.
- ✅ Pros: portable, legible por humanos y agentes, versionable en git, y los enlaces forman un grafo.
- ⚠️ Contras: es muy nuevo; no está claro que este formato sea el que sobreviva (aunque markdown + git es una apuesta segura); la memoria puede acumular basura si nadie la cuida.
- **ICM y OKF son complementarios:** ICM = flujo de trabajo, OKF = memoria. El flujo lee de la memoria y escribe de vuelta.
### 2.5 Context engineering según Anthropic (sept. 2025)
- ✅ El contexto es un recurso finito; más tokens puede significar peor rendimiento.
- ✅ Técnicas para tareas largas: **compactar** (resumir y reiniciar), **notas estructuradas** fuera del contexto (tipo NOTES.md) y **sub-agentes** con contexto limpio.
- ✅ Advertencia: los resúmenes demasiado agresivos pueden perder detalles importantes. Conviene priorizar no perder nada y después afinar.
### 2.6 Cuándo se carga el contexto (Claude Code como referencia)
- ✅ Al iniciar: el archivo de instrucciones raíz, más el nombre y la descripción de cada skill (~100 tokens por skill según la documentación oficial).
- ⚠️ Hay reportes en GitHub de que en la práctica se carga más que eso (un usuario midió 4–5 mil tokens con 81 skills).
- ✅ A demanda: el cuerpo del skill cuando se usa, los archivos extra cuando la tarea llega a ellos, y los archivos de las carpetas solo cuando el agente los abre.
- ✅ Después de compactar se vuelve a leer el archivo raíz.
- ❓ Las demás herramientas tienen mecanismos parecidos, pero no los verifiqué en detalle.
### 2.7 Archivos de entrada por herramienta
| Herramienta | Archivos que lee |
|---|---|
| Claude Code ✅ | CLAUDE.md (admite `@imports`) |
| GitHub Copilot ✅ | AGENTS.md, .github/copilot-instructions.md, .github/instructions/*.instructions.md (Copilot CLI además lee CLAUDE.md y GEMINI.md) |
| Codex / ChatGPT ✅ | AGENTS.md (jerárquico: manda el más cercano) |
| Cursor ✅ | AGENTS.md, CLAUDE.md, .cursor/rules/*.mdc |
| Gemini CLI ✅ | GEMINI.md, AGENTS.md |
| Aider / OpenCode / Goose ✅ | AGENTS.md o su propio archivo |
| Modelo local (Ollama) ❓ | Depende del agente que lo use. El chat de Open WebUI por sí solo no navega carpetas. |
- ✅ **Riesgo:** reglas que se contradicen entre AGENTS.md y CLAUDE.md confunden al agente.
- ✅ **Mitigación:** AGENTS.md como fuente única; los demás archivos son adaptadores de una línea; herramientas como `whichrules` detectan conflictos (y pueden hacer fallar el CI).
### 2.8 Complementos evaluados
| Herramienta | Qué hace | Estado | Uso recomendado |
|---|---|---|---|
| **ASD-STE100** (inglés técnico simplificado) | Estándar aeroespacial: frases cortas, voz activa, una acción por oración | ✅ estándar real; ⚠️ mejoras reportadas por autores de skills | Escribir las instrucciones de las carpetas |
| **Ponytail** | Skill que evita que el agente sobre-construya (escalera de decisiones) | ✅ 162k estrellas, v5 del 7-oct-2026; ⚠️ benchmarks del autor | Opcional para tareas de código |
| **Caveman** | Acorta las respuestas; caveman-compress comprime archivos de memoria (~45%) | ⚠️ cifras del autor; agrega 1–1,5k tokens por turno; la prosa es ~6% de una sesión típica | Comprimir archivos grandes de referencia |
| **Jev** (TypeSafe AI) | Modelo de decisiones tipadas, no genera texto; $0,042/M entrada, salida gratis | ✅ evaluaciones independientes: bueno en decisiones simples, débil en multi-paso; solo nube | Ruteo y clasificación baratos. ❓ Revisar política de datos antes de usarlo |
| **n8n** | Automatización visual | ✅ útil para flujos definidos e integraciones | Disparadores e integraciones, no la lógica del agente |
| **JEPA** (LeCun) | Arquitectura de investigación (visión/video/robótica) | ✅ no hay modelo usable para código o chat | No aplica hoy |
### 2.9 Métricas
- ✅ Tiempo: el agente puede registrarlo exacto con `date -Iseconds` al inicio y fin de cada etapa.
- ✅ Tokens: **el agente no puede contar sus propios tokens con fiabilidad**. Hay que sacarlos de la herramienta. Claude Code guarda las sesiones en JSONL en `~/.claude/projects/` y soporta OpenTelemetry.
- ❓ Copilot, Codex, Cursor y modelos locales: no verifiqué dónde exponen el uso de tokens.
---
## 3. Template
### 3.1 Estructura
```
project/
├── AGENTS.md                 # Capa 0: fuente única de instrucciones
├── adapters/                 # Copiar solo los que use cada herramienta
│   ├── CLAUDE.md             #   → raíz del repo
│   ├── copilot-instructions.md  # → .github/
│   └── GEMINI.md             #   → raíz del repo
├── CONTEXT.md                # Capa 1: ruteo de tareas a etapas
├── governance/                  # Capa 3: estable entre corridas
│   ├── rules.md              #   reglas globales (STE, minimalismo, seguridad)
│   └── prompts/
│       ├── CONTEXT.md        #   índice de la librería de prompts
│       ├── review.md
│       └── summarize.md
├── knowledge/                   # Memoria estilo OKF
│   ├── index.md
│   └── decisions/
│       └── example-decision.md
├── pipeline/
│   ├── 01_discover/
│   │   ├── CONTEXT.md        # Capa 2: contrato de la etapa
│   │   ├── references/       # Capa 3: solo para esta etapa
│   │   └── output/           # Capa 4: resultado + summary.md
│   ├── 02_build/
│   │   └── ...
│   └── 03_review/
│       └── ...
└── run-log.md                # Tiempos y tokens por corrida
```
### 3.2 `AGENTS.md`
```markdown
# Project agent instructions
## Where you are
This is a folder-based workflow. One agent runs all stages in order.
## How to start
1. Read CONTEXT.md. Find the stage for the task.
2. Read only that stage's CONTEXT.md and the files in its Inputs table.
3. Do not read other stage folders.
## Rules
Read governance/rules.md before the first stage. Follow it in every stage.
## Before you build
Ask the user up to 3 questions until the goal, the input, and the output are clear.
Do not start until the user answers.
## Memory
- Read knowledge/index.md at the start of a run.
- Read a memory file only when the current stage needs it.
- When the user confirms a decision, write it to knowledge/ in the format of knowledge/decisions/example-decision.md.
- Do not write guesses to memory.
## Context
- Each stage writes output/summary.md (max 15 lines). The next stage reads the summary first, and the full output only if it needs more.
- If the tool supports context compaction, compact between stages. Never compact in the middle of a stage.
## Metrics
- At stage start and stage end, run `date -Iseconds`. Write both times and the duration to run-log.md.
- At the end of the run, get token counts from the tool's own usage data. Do not estimate tokens. If no data exists, write "tokens: not available".
## Fix the source, not the output
If the user corrects the same kind of problem more than once, propose a change to the stage CONTEXT.md or to governance/. Do not only fix the output.
## End of each run
Report in 4 lines: what you did, what you skipped, what you did not verify, total time and tokens.
```
### 3.3 Adaptadores (una línea cada uno)
`adapters/CLAUDE.md` → copiar a la raíz:
```markdown
@AGENTS.md
```
`adapters/copilot-instructions.md` → copiar a `.github/`:
```markdown
Follow the instructions in AGENTS.md at the repository root.
```
`adapters/GEMINI.md` → copiar a la raíz:
```markdown
Follow the instructions in AGENTS.md at the repository root.
```
> Codex y Cursor leen AGENTS.md directamente. Para Copilot y Gemini, AGENTS.md también es leído según las fuentes; el adaptador es por si acaso. No pongas reglas propias en los adaptadores.
### 3.4 `CONTEXT.md` (capa 1, ruteo)
```markdown
# Routing
| If the task is... | Go to stage |
|---|---|
| Understand a new request or codebase | pipeline/01_discover |
| Write or change code or documents | pipeline/02_build |
| Check work against done criteria | pipeline/03_review |
Shared resources: governance/rules.md, governance/prompts/CONTEXT.md, knowledge/index.md
```
### 3.5 `governance/rules.md`
```markdown
# Global rules
## Writing
Write all instructions and reports in ASD-STE100 style: short sentences, active voice, one action per sentence.
## Minimal work
Before you write code or files:
1. Does this need to exist? If no, skip it.
2. Does the project already have it? Use it.
3. Does the standard library or platform do it? Use it.
4. Only then, write the minimum that works.
## Never cut
Validation, error handling, security, accessibility.
```
### 3.6 `governance/prompts/CONTEXT.md` (índice de la librería)
```markdown
# Prompt library
| File | Use when |
|---|---|
| review.md | Checking output against done criteria |
| summarize.md | Writing output/summary.md at the end of a stage |
Load a prompt only when a stage's Inputs table lists it.
```
### 3.7 `pipeline/01_discover/CONTEXT.md` (capa 2, contrato)
```markdown
# Stage 01: Discover
## Inputs
| Layer | File | Why |
|---|---|---|
| 3 | ../../governance/rules.md | Global rules |
| 3 | references/ | Stage-specific references |
| 4 | User request | The task |
## Process
1. Ask the user up to 3 questions (see identity/AGENTS.md).
2. Write the goal, input, output, and done criteria.
## Outputs
- output/brief.md
- output/summary.md (max 15 lines)
## Verify
- The brief has a goal, an input, an output, and done criteria.
- The user confirmed the brief.
```
### 3.8 `pipeline/03_review/CONTEXT.md`
```markdown
# Stage 03: Review
## Inputs
| Layer | File | Why |
|---|---|---|
| 3 | ../../governance/prompts/review.md | Review method |
| 4 | ../01_discover/output/brief.md | Done criteria |
| 4 | ../02_build/output/summary.md | What was built |
## Process
1. Compare each output with the done criteria.
2. Check for bugs, missing validation, and security problems.
3. List each problem: what it is, where it is, how to fix it.
Do not fix problems here. Report them.
## Outputs
- output/review.md
- output/summary.md
## Verify
- Each done criterion has a pass or fail.
```
### 3.9 `knowledge/` (estilo OKF)
`knowledge/index.md`:
```markdown
# Memory index
| File | Type | Summary |
|---|---|---|
| decisions/example-decision.md | decision | Example format |
```
`knowledge/decisions/example-decision.md`:
```markdown
---
type: decision
tags: [example]
updated: 2026-10-14
source: user confirmation
---
# Example decision
One agent with folders, not multi-agent.
Related: [[../index.md]]
```
### 3.10 `run-log.md`
```markdown
# Run log
## Run YYYY-MM-DD
| Stage | Start | End | Duration | Tokens |
|---|---|---|---|---|
| 01_discover | | | | |
| 02_build | | | | |
| 03_review | | | | |
| Total | | | | |
```
### 3.11 Cómo usarlo por herramienta
| Herramienta | Qué hacer |
|---|---|
| Claude Code | Copiar `adapters/CLAUDE.md` a la raíz |
| GitHub Copilot | Copiar `adapters/copilot-instructions.md` a `.github/` |
| Codex / ChatGPT | Nada extra: lee AGENTS.md |
| Cursor | Nada extra: lee AGENTS.md |
| Gemini CLI | Copiar `adapters/GEMINI.md` a la raíz |
| Modelo local | Usar un agente que lea archivos (Aider, OpenCode, Goose) ❓ compatibilidad con Ollama no verificada |
---
## 4. Por qué cada pieza
| Pieza | Justificación | Fuente |
|---|---|---|
| Un agente | Multi-agente usa 3–10x más tokens; un agente bien guiado suele bastar | Anthropic; Cognition |
| Carpetas numeradas | El orden de ejecución se ve en la estructura; cambiar el orden = renombrar carpetas | Paper ICM |
| AGENTS.md como fuente única | Es el archivo que comparten más herramientas; evita reglas contradictorias | whichrules; estándares por herramienta |
| Adaptadores de una línea | Las herramientas que no leen AGENTS.md apuntan a él sin duplicar reglas | Docs de Claude Code (@imports) |
| CONTEXT.md por etapa con tabla de Inputs | Hace explícito, editable y auditable qué carga cada etapa | Paper ICM, capa 2 |
| Capa 3 separada de capa 4 | Reglas estables vs. material de cada corrida; el modelo las trata distinto | Paper ICM |
| Cargar solo la etapa actual | Menos contexto irrelevante = mejor rendimiento | Anthropic; paper ICM ("lost in the middle") |
| `summary.md` entre etapas | Notas estructuradas fuera del contexto; facilita compactar | Anthropic (context engineering) |
| Límite de 15 líneas en el resumen | Equilibrio entre ahorro y no perder detalles; ❓ ajustable, sin medir | Advertencia de Anthropic sobre resúmenes agresivos |
| Sección Verify | La IA revisa contra un criterio definido antes de entregar | Paper ICM (propuesta a futuro) |
| Preguntas antes de empezar | Evita trabajo sobre supuestos equivocados | ICM (cuestionario); Grill Me |
| Librería de prompts con índice | Reutilizar sin cargar todo; cada etapa referencia solo lo que usa | Paper ICM (ruteo dentro de capa 3) |
| `knowledge/` estilo OKF | Memoria portable, legible y versionada | Especificación OKF |
| Reglas STE | Menos ambigüedad en las instrucciones | ASD-STE100 |
| Escalera minimalista | Evita sobre-construir | Ponytail |
| Métricas con `date` y la herramienta | El agente no puede contar sus tokens; el tiempo sí lo mide exacto | Docs de OpenTelemetry en Claude Code |
| Corregir la fuente | Un arreglo en la instrucción vale para todas las corridas futuras | Paper ICM, sección 6.3 |
---
## 5. Riesgos y lo no verificado
- ICM solo se probó con modelos Claude. Con otros modelos, sobre todo locales y chicos, hay que medir. ❓
- No hay comparación controlada que demuestre que ICM mejora la calidad. ⚠️
- La evidencia sobre ICM viene casi toda de su autor y su comunidad. ⚠️
- OKF es muy nuevo y puede cambiar. ⚠️
- Las cifras de ahorro de Ruflo, Caveman y Ponytail las miden sus propios autores. ⚠️
- Dónde ver el uso de tokens fuera de Claude Code. ❓
- La política de datos de Jev para uso en gobierno. ❓
- Con multi-etapa sin humano entre etapas, los errores se acumulan; el paper está diseñado con revisión humana en cada etapa. ✅
---
## 6. Fuentes
**Un agente vs. multi-agente**
- Anthropic — Building multi-agent systems: https://www.claude.com/blog/building-multi-agent-systems-when-and-how-to-use-them
- Cognition — Don't Build Multi-Agents: https://cognition.ai/blog/dont-build-multi-agents
- Resumen del debate: https://patmcguinness.substack.com/p/the-ai-agent-architecture-debate
**ICM y Jake Van Clief**
- Paper ICM (arXiv): https://arxiv.org/abs/2603.16021
- ICM Architect (GitHub): https://github.com/RinDig/icm-architect
- Flagler College sobre Jake: https://www.flagler.edu/news-events/news/uncovering-benefits-ai-education-flagler-grads-journey
- Reseña de Clief Notes: https://aifunnelinsider.com/clief-notes-review-2026/
- ICM vs OKF (comunidad): https://www.skool.com/cliefnotes/icm-vs-okf?p=42282a25
**OKF**
- Resumen de la especificación: https://agentic-ai.readthedocs.io/en/latest/Standards/open-knowledge-format/
- OKF explicado: https://alexop.dev/posts/open-knowledge-format-markdown-frontmatter-agent-knowledge/
## What we learned making evidence end to end (2026-11-26)
- `identity/AGENTS.md` was not read through the layer door (`FIXED_FILES`), and Copilot auto-loaded the root `AGENTS.md`. Fixed: door read and `--no-custom-instructions` (eda19d9, ed6dce8).
- The Rust gate decision and the container exit and time were not recorded. Fixed: `toolrun` event (7e89b47).
- A scan dispatch had no recorded reason. Fixed: optional `why` field (290e72e).
- The Garage claim was not stored. Fixed: `hypothesis` event with refutation result (290e72e).

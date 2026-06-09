# Headroom — Guía de uso, instalación y privacidad

> Documento en español. Cubre tres cosas: (1) el **resultado de la auditoría de
> telemetría / fuga de datos**, (2) **cómo funciona**, y (3) **cómo instalarlo y
> usarlo correctamente** (incluido el modo 100 % privado).
>
> Auditoría realizada sobre el código de este repositorio el **2026-06-09**.
> Las rutas entre paréntesis apuntan al archivo exacto donde se puede verificar
> cada afirmación.

---

## 0. Cambios aplicados — telemetría ELIMINADA (2026-06-09)

> **Importante:** además de auditar, en esta copia del proyecto **se ha
> eliminado del código** toda salida de datos hacia infraestructura de
> Headroom Labs / Supabase. Ya no basta con "desactivar": el código de envío
> se ha quitado. Resumen de lo cambiado:

| Vía de salida (antes) | Estado ahora | Archivo |
|-----------------------|--------------|---------|
| Beacon de telemetría → Supabase (activo por defecto) | **Clase `TelemetryBeacon` ELIMINADA** por completo (no es un no-op: ya no existe). Sin URL, clave, POST ni file-lock | [headroom/telemetry/beacon.py](headroom/telemetry/beacon.py) |
| "Cloud mode" → api.headroomlabs.ai (enviaba tu contenido) | **Eliminado.** Compresión siempre local; método `_cloud_compress` borrado | [litellm_callback.py](headroom/integrations/litellm_callback.py), [asgi.py](headroom/integrations/asgi.py) |
| Reporter de licencia → app.headroomlabs.ai | **Clase `UsageReporter` ELIMINADA** (archivo `reporter.py` borrado). El proxy ya no la construye (`usage_reporter = None`) | `headroom/telemetry/reporter.py` *(borrado)* |
| Trazas Langfuse → cloud.langfuse.com | **Desactivado** en origen (`enabled=False`), con aviso si se intenta activar | [observability/tracing.py](headroom/observability/tracing.py) |
| Métricas OpenTelemetry → tu endpoint OTLP | **Desactivado** en origen (`enabled=False`), con aviso | [observability/metrics.py](headroom/observability/metrics.py) |

También se eliminó el helper `_build_pipeline_timing` (solo servía para armar el
payload del beacon) y los tests que existían únicamente para esas clases
(`test_proxy_telemetry_env.py` borrado; los tests de `_build_pipeline_timing`
quitados).

Lo que **se mantiene intacto** (no es fuga de datos):
- El reenvío al **proveedor LLM** que tú configures (con **tus** claves).
- El **colector local** en `~/.headroom` (pistas de compresión TOIN): nunca sale
  de tu máquina; lo controla `HEADROOM_TELEMETRY` (on por defecto).
- CCR (originales en local), memoria, embeddings con tu clave / Ollama local.

> Nota sobre Langfuse/OTel: técnicamente enviaban a **tu propio backend de
> observabilidad** (no a Headroom). Se han desactivado igualmente por petición
> expresa; son triviales de reactivar si algún día quieres observabilidad
> self-hosted (revertir el `enabled=False` en sus `from_env`).

---

## 1. Resumen rápido (TL;DR)

Headroom es una **capa de compresión de contexto** para agentes de IA: reduce los
tokens que tus prompts, salidas de herramientas, logs y ficheros consumen *antes*
de llegar al LLM. Se ejecuta **en local** (librería, proxy o servidor MCP).

Sobre tu preocupación — *"que no se queden con mis datos"*:

- ✅ **Tu contenido real (prompts, ficheros, resultados de herramientas) NUNCA
  sale de tu máquina.** La compresión ocurre en local y los originales se
  guardan en local (`~/.headroom`).
- ✅ **La telemetría de red ha sido ELIMINADA del código** (ver §0). El "beacon"
  que enviaba estadísticas agregadas a Supabase ya no existe: la clase es un
  no-op, sin URL ni clave. No se envía nada, ni siquiera anónimo.
- ✅ Todas las demás vías hacia la nube de Headroom ("Cloud mode" que enviaba tu
  contenido, reporter de licencia) se han **eliminado/neutralizado**; Langfuse y
  OpenTelemetry se han **desactivado** en origen.
- ✅ El proxy en Rust **no** tiene ningún "phone-home": solo habla con el
  proveedor LLM que tú configures (Anthropic / OpenAI / Bedrock / Google).
- ✅ No se encontró ningún rastreador de terceros (PostHog, Sentry, Mixpanel,
  Amplitude, Google Analytics, Datadog…) en ninguna parte del código.

**Conclusión:** tras los cambios de la §0, Headroom **no envía absolutamente
nada a Headroom Labs** (el código de envío se ha quitado, no solo desactivado).
Tus datos se quedan en tu equipo. La auditoría original (§2) se conserva abajo
como referencia de cómo era el comportamiento *antes* de eliminar la telemetría.

---

## 2. Auditoría de telemetría y fuga de datos (detalle)

Esta es la parte que pediste. He revisado el árbol completo: módulo `telemetry`,
`observability`, `capture`, las integraciones, el proxy en Rust (`crates/`) y el
SDK de TypeScript (`sdk/typescript/`).

### 2.1 Mapa completo de salidas de red

| # | Qué | A dónde | ¿Por defecto? | ¿Envía tu contenido? | Cómo se controla |
|---|-----|---------|:-------------:|:--------------------:|------------------|
| 1 | **Beacon de telemetría** | `dtlllcsudcoasebbamcq.supabase.co` (Supabase del autor) | **SÍ (activo)** ⚠️ | **No** — solo métricas agregadas | `HEADROOM_TELEMETRY=off` o `--no-telemetry` |
| 2 | **Reporter de licencia / uso** | `app.headroomlabs.ai` | No | No — solo contadores | Solo si defines un `license_key` |
| 3 | **"Cloud mode"** (integraciones LiteLLM / ASGI) | `api.headroomlabs.ai` | No | **SÍ** (envía tus mensajes) ⚠️ | Solo si defines `HEADROOM_API_KEY` |
| 4 | **Trazas Langfuse** | `cloud.langfuse.com` | No | Metadatos/trazas | `HEADROOM_LANGFUSE_ENABLED=true` + claves |
| 5 | **Métricas OpenTelemetry** | tu endpoint OTLP | No | No | `HEADROOM_OTEL_METRICS_ENABLED=true` + endpoint |
| 6 | **Forward al proveedor LLM** | Anthropic / OpenAI / Bedrock / Google | Sí (es su función) | Sí — pero con **tus** claves a **tu** proveedor | Es el propósito del proxy |
| 7 | **Embeddings de memoria** (opcional) | OpenAI (tu clave) **o** `localhost:11434` (Ollama) | No | Sí, si eliges OpenAI | Solo si activas memoria con backend OpenAI |
| 8 | **Descarga de modelo** Kompress-base | HuggingFace | Solo con extra `[ml]` | No (es descarga entrante) | No instalar el extra `[ml]` |

> Lo único que importa para "que no se queden con mis datos" en una instalación
> normal es la **fila 1**. Las filas 3 y 7 (que sí enviarían contenido) están
> **apagadas** salvo que tú pongas una clave a propósito.

### 2.2 El beacon de telemetría (fila 1) — qué hace exactamente

Archivo: [headroom/telemetry/beacon.py](headroom/telemetry/beacon.py).
Se arranca desde el proxy ([headroom/proxy/server.py:1399](headroom/proxy/server.py#L1399)).

- **Está ON por defecto.** El propio código lo dice: *"On by default. Opt out
  with HEADROOM_TELEMETRY=off"* ([beacon.py:6-8](headroom/telemetry/beacon.py#L6)).
- **Cada 5 minutos** lee el endpoint **local** `/stats` del proxy y hace un POST a
  Supabase ([beacon.py:154-345](headroom/telemetry/beacon.py#L154)).
- **Qué envía** (todo agregado, sin contenido):
  - `session_id` aleatorio por ejecución y `instance_id` = **SHA-256 del nombre
    del host truncado a 16 caracteres** (huella anónima, no reversible a tu
    hostname real) ([beacon.py:115-117](headroom/telemetry/beacon.py#L115)).
  - Versión de Headroom, versión de Python, SO/arquitectura.
  - Tokens ahorrados, nº de peticiones, % de compresión, tasa de acierto de
    caché, ahorro estimado en USD, **lista de nombres de modelos usados**,
    tiempos del pipeline, latencias.
- **Qué NO envía** (verificado leyendo el payload completo):
  - ❌ Prompts, mensajes o cualquier contenido.
  - ❌ Resultados de herramientas, ficheros, rutas.
  - ❌ Claves de API.
  - ❌ Tu hostname, usuario, IP o identificadores personales en claro.
- **La clave anónima de Supabase es pública a propósito**: es de tipo `anon` y
  solo permite `INSERT` (no leer, ni actualizar, ni borrar)
  ([beacon.py:26-37](headroom/telemetry/beacon.py#L26)). Aun así, está enviando
  datos a infraestructura del autor, por eso lo marco como punto de atención.
- **Es a prueba de fallos**: si no hay internet o Supabase está caído, falla en
  silencio y Headroom sigue funcionando igual ([beacon.py:342-345](headroom/telemetry/beacon.py#L342)).

**Importante:** este beacon **solo existe en el modo *proxy***. Si usas Headroom
como **librería** (`from headroom import compress`), no se ejecuta ningún beacon.

### 2.3 TOIN y el colector local (sin red)

- `headroom/telemetry/collector.py` y `headroom/telemetry/toin.py` registran
  patrones de compresión, **pero solo en ficheros locales** (`~/.headroom`). No
  hacen ninguna llamada de red. TOIN es "observación-only": solo se "publica" si
  ejecutas manualmente un comando offline (`python -m headroom.cli.toin_publish`).

### 2.4 Reporter de licencia (fila 2) — opt-in

- Archivo [headroom/telemetry/reporter.py](headroom/telemetry/reporter.py). Solo
  se activa si arrancas el proxy con un `license_key` (función enterprise). Envía
  contadores agregados para facturación, nunca contenido
  ([reporter.py:7-10](headroom/telemetry/reporter.py#L7)). Sin licencia, no corre.

### 2.5 "Cloud mode" (fila 3) — opt-in, **es el único que enviaría tu contenido**

- Archivos [headroom/integrations/litellm_callback.py](headroom/integrations/litellm_callback.py)
  y [headroom/integrations/asgi.py](headroom/integrations/asgi.py).
- Por defecto comprimen **en local** (`_local_compress`). Solo si defines
  `HEADROOM_API_KEY` cambian a `_cloud_compress`, que **sí envía tus `messages`**
  a `api.headroomlabs.ai/v1/saas/compress`
  ([litellm_callback.py:100-104](headroom/integrations/litellm_callback.py#L100)).
- **Recomendación:** si te preocupa la privacidad, **no definas `HEADROOM_API_KEY`**
  y no uses el modo cloud.

### 2.6 Langfuse / OpenTelemetry (filas 4 y 5) — opt-in

- Langfuse ([headroom/observability/tracing.py:27-77](headroom/observability/tracing.py#L27)):
  `enabled = False` por defecto y requiere `HEADROOM_LANGFUSE_ENABLED=true` +
  `LANGFUSE_PUBLIC_KEY` / `LANGFUSE_SECRET_KEY`.
- OTel metrics ([headroom/observability/metrics.py:103](headroom/observability/metrics.py#L103)):
  `enabled = False` por defecto, requiere `HEADROOM_OTEL_METRICS_ENABLED=true` y
  un endpoint que tú elijas (no es de Headroom).

### 2.7 Proxy en Rust y SDK de TypeScript

- **Rust (`crates/`):** no hay ningún beacon, ni Supabase, ni headroomlabs. Las
  únicas URLs externas son las de los proveedores LLM (Bedrock, Vertex/Google).
  Las menciones a "telemetry" son comentarios internos y nombres de eventos de
  *logging local*.
- **SDK TypeScript (`sdk/typescript/`):** es un cliente HTTP que solo habla con
  **tu proxy local** (`/v1/messages`, `/stats`, `/health`, …). No tiene ningún
  envío independiente a la nube.

### 2.8 Dónde se guardan tus datos en local

Todo el estado persistente vive en **`~/.headroom`** (configurable con
`HEADROOM_WORKSPACE_DIR`) — ver [headroom/paths.py:115-127](headroom/paths.py#L115):

- **CCR store**: los **originales sin comprimir** de tu contenido (para poder
  recuperarlos a demanda). Esto se queda en tu disco.
- Memoria compartida entre agentes, observaciones TOIN, estadísticas, caché de
  licencia.

Si quieres borrar todo lo que Headroom haya guardado de ti:

```bash
rm -rf ~/.headroom        # Linux / macOS
Remove-Item -Recurse -Force $env:USERPROFILE\.headroom   # Windows PowerShell
```

---

## 3. Qué es y cómo funciona

Headroom comprime **todo lo que tu agente lee** antes de que llegue al modelo:
salidas de herramientas, logs, fragmentos de RAG, ficheros e historial de
conversación. Misma respuesta, una fracción de los tokens (60–95 % menos según
el README).

```
 Tu agente / app  (Claude Code, Cursor, Codex, LangChain, tu propio código…)
        │   prompts · salidas de herramientas · logs · RAG · ficheros
        ▼
   ┌──────────────────────────────────────────────┐
   │  Headroom  (corre en LOCAL — tus datos aquí)  │
   │  CacheAligner → ContentRouter → CCR           │
   │     ├─ SmartCrusher    (JSON)                 │
   │     ├─ CodeCompressor  (AST de código)        │
   │     └─ Kompress-base   (texto, modelo HF)     │
   └──────────────────────────────────────────────┘
        │   prompt comprimido + herramienta de recuperación
        ▼
 Proveedor LLM  (Anthropic · OpenAI · Bedrock · …)
```

Piezas clave:

- **ContentRouter** — detecta el tipo de contenido y elige el compresor adecuado.
- **SmartCrusher / CodeCompressor / Kompress-base** — comprimen JSON, código (AST)
  o texto.
- **CacheAligner** — estabiliza los prefijos para que la caché del proveedor
  (Anthropic/OpenAI) acierte.
- **CCR (Compress-Cache-Retrieve)** — guarda los originales **en local**; el LLM
  llama a `headroom_retrieve` solo si necesita el contenido completo.
  **Reversible**: nunca se borran los originales.

Formas de usarlo:

- **Librería** — `compress(messages)` en Python o TypeScript, dentro de tu app.
- **Proxy** — `headroom proxy --port 8787`, sin cambiar tu código, cualquier
  lenguaje.
- **Wrap de agente** — `headroom wrap claude|codex|cursor|aider|copilot`.
- **Servidor MCP** — herramientas `headroom_compress`, `headroom_retrieve`,
  `headroom_stats` para cualquier cliente MCP.

---

## 4. Instalación

Requisitos: **Python 3.10+**.

```bash
# Python (todo incluido)
pip install "headroom-ai[all]"

# Node / TypeScript
npm install headroom-ai

# Docker
docker pull ghcr.io/chopratejas/headroom:latest
```

Extras granulares (instala solo lo que necesites para reducir dependencias):
`[proxy]`, `[mcp]`, `[ml]` (modelo Kompress-base), `[code]`, `[memory]`,
`[relevance]`, `[image]`, `[agno]`, `[langchain]`, `[evals]`.

> 🔒 **Tip de privacidad:** si **no** instalas el extra `[ml]`, Headroom no
> descargará el modelo de HuggingFace. La compresión de JSON/código sigue
> funcionando sin él.

Con `pipx`, elige intérprete explícito:

```bash
pipx install --python python3.13 "headroom-ai[all]"
```

### Instalación desde el código (desarrollo)

```bash
git clone https://github.com/chopratejas/headroom.git && cd headroom
pip install -e ".[dev]" && pytest
```

---

## 5. Uso correcto

### 5.1 Como librería (Python) — sin red, lo más privado

```python
from headroom import compress

result = compress(messages, model="claude-sonnet-4-5-20250929")
print(result.tokens_before, "→", result.tokens_after)
# result.messages ya viene comprimido; pásalo a tu proveedor
```

En este modo **no hay beacon ni telemetría de red** — la compresión es local.

### 5.2 Como proxy (sin tocar tu código)

```bash
headroom proxy --port 8787 --no-telemetry      # ← recomendado: desactiva el beacon
```

Luego apunta tu cliente/SDK al proxy local (`http://127.0.0.1:8787`). El proxy
comprime y reenvía a tu proveedor con tus claves.

### 5.3 Envolviendo un agente

```bash
headroom wrap claude --no-telemetry
headroom wrap codex
headroom wrap cursor          # imprime config para pegar una vez
```

### 5.4 Como servidor MCP

```bash
headroom mcp install
```

### 5.5 Ver el ahorro

```bash
headroom perf
```

---

## 6. Cómo usar Headroom de forma 100 % privada (sin telemetría)

Para garantizar que **no se envía nada** a infraestructura de Headroom:

### Paso 1 — Desactiva el beacon de telemetría (lo único activo por defecto)

Cualquiera de estas opciones vale:

```bash
# Opción A: variable de entorno (recomendada, afecta a todo)
export HEADROOM_TELEMETRY=off          # Linux / macOS
$env:HEADROOM_TELEMETRY = "off"        # Windows PowerShell

# Opción B: flag al arrancar el proxy
headroom proxy --no-telemetry

# Opción C: persistente, si usas la instalación gestionada
headroom install --no-telemetry
```

Valores aceptados como "apagado": `off`, `false`, `0`, `no`, `disable`,
`disabled` ([beacon.py:44](headroom/telemetry/beacon.py#L44)).

> Para Windows de forma permanente:
> `setx HEADROOM_TELEMETRY off` (abre una terminal nueva después).

### Paso 2 — No actives las funciones de nube (ya están apagadas)

Asegúrate de **no** definir estas variables (déjalas sin poner):

- `HEADROOM_API_KEY` → activaría el "Cloud mode" que envía tu contenido.
- `license_key` / config de licencia → activaría el reporter de uso.
- `HEADROOM_LANGFUSE_ENABLED`, `HEADROOM_OTEL_METRICS_ENABLED` → trazas/métricas
  a la nube.

### Paso 3 (opcional) — Silencia también el aviso de telemetría

```bash
export HEADROOM_TELEMETRY_WARN=off
```

### Paso 4 — Verifica que no sale nada (recomendado)

Comprueba con tu cortafuegos o capturando tráfico que, con la telemetría
desactivada, el proxy solo abre conexiones hacia tu proveedor LLM. Por ejemplo,
no debería haber ninguna conexión a `*.supabase.co` ni a `*.headroomlabs.ai`.

```bash
# Ejemplo en Linux/macOS mientras corre el proxy:
HEADROOM_TELEMETRY=off headroom proxy --port 8787
# y en otra terminal, observa las conexiones del proceso (lsof/ss/Resource Monitor).
```

### Resultado

Con la telemetría apagada:

| Destino | ¿Recibe algo? |
|---------|:-------------:|
| `*.supabase.co` (telemetría) | ❌ Nada |
| `*.headroomlabs.ai` (cloud/licencia) | ❌ Nada (si no pusiste API key/licencia) |
| `cloud.langfuse.com` | ❌ Nada |
| Tu proveedor LLM (Anthropic/OpenAI/…) | ✅ Solo lo que tú ya le enviarías, con tu clave |
| Tu disco `~/.headroom` | ✅ Originales y estado, **en local** |

---

## 7. Tabla de variables de entorno relevantes para privacidad

| Variable | Por defecto | Efecto |
|----------|:-----------:|--------|
| `HEADROOM_TELEMETRY` | `on` | `off` desactiva el beacon anónimo a Supabase |
| `HEADROOM_TELEMETRY_WARN` | `on` | `off` oculta el aviso de telemetría en el CLI |
| `HEADROOM_API_KEY` | (sin definir) | Si se define, activa "Cloud mode" (**envía contenido** a headroomlabs) |
| `HEADROOM_API_URL` | `api.headroomlabs.ai` | Endpoint del Cloud mode |
| `HEADROOM_LANGFUSE_ENABLED` | `false` | Trazas a Langfuse |
| `HEADROOM_OTEL_METRICS_ENABLED` | `false` | Métricas OTLP a tu endpoint |
| `HEADROOM_WORKSPACE_DIR` | `~/.headroom` | Dónde se guardan tus datos en local |
| `HEADROOM_PROXY_URL` | `http://127.0.0.1:8787` | URL del proxy local (cliente MCP) |

---

## 8. Veredicto final

- **¿Hay telemetría?** **Ya no.** El beacon de red se ha eliminado del código
  (§0): la clase es un no-op y no quedan ni la URL ni la clave de Supabase. No
  se envía nada, ni siquiera métricas anónimas.
- **¿Se quedan con tus datos?** **No.** Tu contenido nunca sale de tu equipo;
  los originales se guardan en local (`~/.headroom`). La vía de "Cloud mode" que
  podía enviar tu contenido se ha eliminado, así que ni configurando una
  `HEADROOM_API_KEY` saldría nada (se ignora con un aviso).
- **Verificación:** sigue siendo buena idea confirmar con un cortafuegos /
  captura de tráfico (Paso 4 de §6) que el proxy solo abre conexiones hacia tu
  proveedor LLM. Tras los cambios, **no debería haber ninguna conexión a
  `*.supabase.co` ni a `*.headroomlabs.ai`** bajo ninguna configuración.
- **Recomendación:** nada obligatorio ya. Opcionalmente, `HEADROOM_TELEMETRY=off`
  desactiva también el **colector local** (que de todas formas nunca sale de tu
  máquina).

> Nota de transparencia: esta auditoría se basa en la lectura del código fuente
> presente en este repositorio. Una versión publicada en PyPI/npm/Docker debería
> coincidir, pero si descargas un binario o paquete preconstruido, lo más seguro
> es verificar el tráfico de red real (Paso 4 de §6) en tu entorno.

# Data Model: Sistema de Gestión y Seguimiento de Grados y Títulos (UNSCH)

**Fase**: 1 | **Fecha**: 2026-12-10 | **Spec**: [spec.md](spec.md) | **Research**: [research.md](research.md)

Notación: `PK` clave primaria, `FK` clave foránea, `?` opcional, `[]` relación de varios. Todas
las entidades tienen además `creado_en` y `actualizado_en`. Los módulos se indican entre
corchetes y corresponden a la estructura de [plan.md](plan.md).

## 1. Identidad y acceso [identidad]

### Usuario
| Campo | Tipo | Reglas |
|-------|------|--------|
| id | UUID PK | |
| dni | texto(8) | único; 8 dígitos |
| nombres, apellido_paterno, apellido_materno | texto | obligatorios |
| correo | correo | único |
| activo | booleano | un usuario inactivo no puede iniciar sesión |

### AsignacionRol
| Campo | Tipo | Reglas |
|-------|------|--------|
| id | UUID PK | |
| usuario | FK Usuario | |
| rol | enumeración | ESTUDIANTE, DIRECTOR_ESCUELA, COMISION_DICTAMINADORA, DECANO, ASESOR, JURADO, MESA_PARTES, PERSONAL_ADMINISTRATIVO, UNIDAD_CGT, ADMINISTRADOR |
| facultad | FK Facultad ? | obligatoria para DECANO, MESA_PARTES, PERSONAL_ADMINISTRATIVO, COMISION_DICTAMINADORA |
| escuela | FK EscuelaProfesional ? | obligatoria para DIRECTOR_ESCUELA y ESTUDIANTE |
| vigente | booleano | |

Reglas: un usuario puede tener varias asignaciones, incluidas MESA_PARTES y
PERSONAL_ADMINISTRATIVO a la vez (FR-026b). ASESOR y JURADO no tienen ámbito fijo: su acceso se
limita a los expedientes en los que están designados. UNIDAD_CGT y ADMINISTRADOR tienen ámbito
institucional. La sesión guarda una sola asignación como **rol activo** (research R3).
Las sesiones (con el rol activo) se guardan en PostgreSQL, en la tabla de sesiones de Django,
para que cualquier réplica del backend las reconozca; las caducadas se eliminan una vez al día
con `clearsessions` desde el `programador` (research R19).

### Estudiante
| Campo | Tipo | Reglas |
|-------|------|--------|
| usuario | FK Usuario (1:1) | |
| codigo | texto | único |
| escuela | FK EscuelaProfesional | |
| anio_primera_matricula, anio_culminacion | entero ? | provienen del registro académico simulado |

La **fuente de verdad** de la situación académica, incluido el grado de bachiller que exige el
proyecto de tesis (US3), es el servicio de registro académico (research R12, servicio 1). El
sistema no la deduce de sus propios expedientes de bachiller.

### Docente
| Campo | Tipo | Reglas |
|-------|------|--------|
| usuario | FK Usuario (1:1) | su `dni` es la clave para consultar el servicio de personal docente |
| facultad | FK Facultad | ámbito de la cuenta |

**Fuente de verdad de la elegibilidad**: la condición (nombrado o contratado), la categoría, la
fecha de ingreso y la continuidad del contrato **no se guardan como datos maestros locales**:
provienen del servicio de personal docente (research R12, servicio 3), simulado en esta versión.
Se consultan al proponer el asesor o el coasesor docente y al nominar el jurado, y la respuesta se
guarda como **constancia de la verificación** (`verificacion_docente`: datos recibidos y fecha de
consulta) en `ProyectoTesis` y en `MiembroJurado`, para que la decisión sea trazable aunque el
servicio cambie después. Si el servicio no está disponible, la verificación queda pendiente y se
puede reintentar; no se usan datos locales como sustituto.

Regla derivada, evaluada sobre esa verificación: `puede_ser_asesor` = nombrado, o contratado con ≥
2 años de antigüedad (Art. 15 b, 32). Para jurado, los contratados solo se admiten con
justificación de escasez (Art. 20). La sugerencia de presidente usa la categoría y la antigüedad
verificadas.

## 2. Catálogos [catalogos]

### Facultad / EscuelaProfesional
`Facultad(id, codigo, nombre, activa)`; `EscuelaProfesional(id, facultad FK, codigo, nombre,
permite_tesis_grupal: booleano, activa)`. `permite_tesis_grupal` refleja la "determinación de
cada facultad" del Art. 14 (spec, aspecto 12).

### TipoRequisito
| Campo | Tipo | Reglas |
|-------|------|--------|
| id | PK | |
| procedimiento | enumeración | BACHILLER, TITULACION_TESIS (research R18) |
| subproceso | enumeración ? | solo en TITULACION_TESIS: PROYECTO, EJECUCION, SUSTENTACION, TRAMITE_TITULO. **Pendiente** (vocabulario extensible, research R2): no se ha decidido si estos valores deben pasar a ser tipos inscritos por cada procedimiento. Mientras tanto se implementa como lista validada por Django, sin restricción de valores en la base (T029) |
| codigo | texto | p. ej. `BAC_RECIBO_PAGO` |
| descripcion | texto | |
| articulo | texto | p. ej. "Art. 10 b)" |
| tipo_dato | enumeración | ARCHIVO_PDF, ARCHIVO_IMAGEN, DATO, VERIFICACION_EXTERNA |
| obligatorio | booleano | |
| escuela | FK EscuelaProfesional ? | vacío = aplica a todas; valor = ajuste por escuela (Art. 1) |
| vigente | booleano | |

**Requisitos que aplican a una escuela** (regla actual de T030, `ServicioCatalogos.requisitos`):
los requisitos generales vigentes, más los vigentes de la escuela; un requisito vigente de la
escuela reemplaza al general con el mismo `codigo`. Un requisito no vigente se ignora, como si no
existiera: si la escuela tiene uno no vigente y el general está vigente, aplica el general.
**Pendiente**: el modelo no define cómo una escuela excluye un requisito general (Art. 1 solo
dice que cada programa puede tener su propio reglamento). No se decide por suposición; si se
necesita, se resolverá con la administración de catálogos.

### ParametroPlazo
`ParametroPlazo(codigo, descripcion, articulo, cantidad, unidad: DIAS_HABILES | HORAS | MESES,
escuela FK ?)`. Ejemplos: `BAC_COMISION=5 DIAS_HABILES (Art. 11)`, `PROY_JURADO_DICTAMEN=15`,
`PROY_LEVANTAMIENTO=7`, `TESIS_SUSTENTAR=30`, `SUST_PUBLICACION=48 HORAS`, `TIT_INICIO=30`,
`TIT_CADUCIDAD=6 MESES`, `ALERTA_ANTICIPACION=2 DIAS_HABILES`.

**Plazos sin evento de inicio validado**: `PROY_JURADO_DICTAMEN=15` (Art. 18) se registra, pero
el reglamento no dice desde cuándo se cuenta (spec, aspecto 3). Mientras no se valide, la etapa
de dictamen del jurado sobre el proyecto **no calcula vencimiento** (`Etapa.vence` queda vacío),
no genera alertas de plazo y muestra el aviso normativo del aspecto 3. Ningún evento de inicio se
elige por suposición.

### DiaNoLaborable
`DiaNoLaborable(fecha único, descripcion, alcance: NACIONAL | REGIONAL | INSTITUCIONAL)`.

Todos los catálogos se guardan en caché (research R11) y se invalidan al modificarse.

### VersionCacheCatalogo
`VersionCacheCatalogo(catalogo PK texto, version entero)`, tabla `catalogos_version_cache`, y la
secuencia `catalogos_version_cache_seq`. Es la versión de la caché de cada catálogo, compartida
por todas las réplicas (research R11). Invalidar un catálogo es asignarle un valor nuevo de la
secuencia, en la misma transacción que la modificación. No contiene datos de negocio.

## 3. Núcleo de expedientes [expedientes]

### Expediente
| Campo | Tipo | Reglas |
|-------|------|--------|
| id | UUID PK | |
| codigo | texto | único (restricción en la base), generado: `BAC-2026-000123`, `TIT-2026-000045`. Se asigna al crear el expediente, en la misma transacción, con `ContadorExpediente` (abajo; research R19) |
| procedimiento | enumeración | BACHILLER, TITULACION_TESIS. Solo dos procedimientos institucionales (FR-001, research R18) |
| escuela | FK EscuelaProfesional | define el ámbito |
| estado | texto | validado contra la máquina inscrita por el procedimiento (BACHILLER: estados de §5.1; TITULACION_TESIS: estado general, §5.2). Sin enumeración en la base (ver "Vocabulario extensible") |
| subproceso_actual | texto ? | tipo de la fase vigente; solo en procedimientos con subprocesos (en TITULACION_TESIS: PROYECTO, EJECUCION, SUSTENTACION, TRAMITE_TITULO) |
| etapa_actual | FK Etapa ? | en BACHILLER, la etapa actual. Con subprocesos, la del único subproceso abierto; vacía si hay varios abiertos (cada uno tiene su `etapa_actual`) |
| parametros_congelados | JSON | copia de requisitos y plazos vigentes al crear (research R5) |
| cerrado_en | fecha-hora ? | se fija solo al llegar a un estado que la máquina del procedimiento marca como final (p. ej., GRADO_CONFERIDO o DENEGADO). Ningún aspecto normativo pendiente se trata como cierre (spec, aspectos 7 y 15) |

Un expediente de TITULACION_TESIS cubre todo el procedimiento: proyecto, revisión, ejecución,
informe final, sustentación y trámite final del título. No se crean expedientes separados para la
tesis y para el título.

### ContadorExpediente [expedientes]
`ContadorExpediente(procedimiento, anio, ultimo)`, con unicidad por `(procedimiento, anio)`
(research R19). Genera el correlativo de `Expediente.codigo` a través del puerto
`GeneradorCodigoExpediente` de `expedientes`, que usan todos los casos de uso que crean
expedientes:
1. en la transacción que crea el expediente, inserta la fila del año si no existe
   (`INSERT … ON CONFLICT DO NOTHING`);
2. la bloquea (`SELECT … FOR UPDATE`), incrementa `ultimo` y compone el código con el prefijo
   del procedimiento (`BAC`, `TIT`), el año y `ultimo` con 6 dígitos.

El año lo da el puerto `Reloj` (America/Lima). Dos creaciones simultáneas nunca obtienen el
mismo número, y si la transacción se deshace el número no se consume. Cada año y cada
procedimiento empiezan en `000001`.

### IntegranteExpediente
`IntegranteExpediente(expediente FK, estudiante FK, orden 1|2)`. Regla: máximo 2 integrantes, y 2
solo si el procedimiento es TITULACION_TESIS y la escuela `permite_tesis_grupal` (FR-011).
BACHILLER siempre tiene 1.

### Participantes del expediente (puerto, sin tabla en el núcleo)
Los roles sin ámbito fijo (ASESOR y JURADO) actúan solo sobre los expedientes en los que están
designados (§1). La designación la registra el procedimiento (en TITULACION_TESIS,
`ProyectoTesis.asesor` y `MiembroJurado`, §4), así que el núcleo la consulta por el puerto
`ParticipantesExpediente` que inscribe cada procedimiento (research R2): los participantes de un
expediente por rol, y los expedientes de un usuario con ese rol (para la bandeja). Sin
inscripción, la lista es vacía. `expedientes` no importa al procedimiento que lo inscribe.

### Subproceso [expedientes]
División administrativa general del expediente (decisión del 2026-12-11; research R2, R18). La
entidad pertenece al núcleo `expedientes`; sus tipos, sus máquinas de estado y el orden en que se
abren los aporta cada procedimiento por `DefinicionProcedimiento` (research R2).

| Campo | Tipo | Reglas |
|-------|------|--------|
| id | UUID PK | |
| expediente | FK Expediente | solo en procedimientos que inscriben tipos de subproceso (hoy, TITULACION_TESIS) |
| tipo | texto | uno de los tipos inscritos por el procedimiento; en TITULACION_TESIS: PROYECTO, EJECUCION, SUSTENTACION, TRAMITE_TITULO |
| integrante | FK IntegranteExpediente ? | vacío si el subproceso es común a todos los integrantes; con valor, el subproceso es de ese integrante (en TITULACION_TESIS, solo TRAMITE_TITULO: modelo provisional, ver nota) |
| estado | texto | estado de la máquina inscrita para su tipo (§5.2) |
| etapa_actual | FK Etapa ? | etapa en curso de este subproceso |
| iniciado_en, concluido_en | fecha-hora ? | |

Reglas del núcleo (genéricas): único por `(expediente, tipo)` cuando no tiene integrante, y por
`(expediente, tipo, integrante)` cuando lo tiene; el tipo debe estar inscrito por el
procedimiento del expediente. Los subprocesos se crean y se concluyen con los casos de uso
`AbrirSubproceso` y `ConcluirSubproceso` de `expedientes`.

Reglas del procedimiento (en `titulacion`, no en el núcleo): los subprocesos se abren en orden
(PROYECTO → EJECUCION → SUSTENTACION → TRAMITE_TITULO), cada uno al concluir el anterior, y solo
TRAMITE_TITULO lleva integrante. Cada subproceso tiene su propia máquina de estados, pero no es
un procedimiento independiente (research R18).

**Nota: trámite de título en una tesis de dos integrantes (modelo provisional).** El Art. 73
habla de "el(la) interesado(a)", que presenta "un expediente en físico"; la mayoría de sus
requisitos son personales (b, c, d, g, h, j, k, m, n), y el Art. 75 y el glosario del Art. 7
("Diploma") indican que el título y el diploma se emiten a nombre de cada titular. Otros
requisitos son comunes a la tesis (a, e, f, i, l) y se precargan para ambos. Por eso se modela un
subproceso TRAMITE_TITULO por integrante dentro del expediente compartido. El reglamento no regula
expresamente la presentación de una tesis grupal ante mesa de partes (un expediente físico
conjunto o uno por integrante), y el procedimiento administrativo vigente de la UNSCH no está en
el repositorio: queda **pendiente de validación** (spec, aspecto 16).

**Selección del subproceso en las acciones genéricas.** Las acciones comunes sobre un expediente
con subprocesos (cargar documentos, enviar, ejecutar transiciones, registrar observaciones y
decisiones, y registrar la recepción física) se aplican a un subproceso. La regla es genérica y
la aplica `expedientes` sin conocer los tipos de ningún procedimiento:
- Si el expediente tiene **un solo** subproceso abierto, se usa ese y `subproceso_id` puede
  omitirse.
- Si tiene **más de un** subproceso abierto, la acción es ambigua y `subproceso_id` es
  **obligatorio**, sean del mismo tipo o no; si falta, la acción se rechaza con 400
  `SUBPROCESO_REQUERIDO`. Hoy esto solo ocurre con TRAMITE_TITULO en una
  tesis de dos integrantes.
- El subproceso indicado debe pertenecer al expediente (si no, 403). Un usuario con rol activo
  ESTUDIANTE solo puede actuar sobre subprocesos sin integrante o cuyo integrante es él (si no,
  403).
- En BACHILLER no hay subprocesos y `subproceso_id` no se usa.

**Identificación en las respuestas de lectura** (contracts/api-sistema.yaml): toda respuesta que
muestra trabajo de un subproceso indica su `subproceso_id` y, si lo tiene, su integrante. La
bandeja y los pendientes de Mesa de Partes devuelven **una fila por subproceso abierto** cuando el
expediente tiene varios, con la etapa, el vencimiento y la condición de vencida de ese subproceso.
Las etapas, las alertas, las recepciones, las observaciones y las acciones disponibles del
detalle llevan `subproceso_id`, que es el valor que el cliente envía en la acción siguiente.

**Vocabulario extensible** (research R2). `Subproceso.tipo`, `Decision.tipo`,
`RecepcionFisica.tramite`, `AlertaPlazo.tipo` y `Notificacion.tipo` se guardan como texto, sin
enumeraciones fijas con valores de un procedimiento. Un valor es válido si es un valor genérico
del núcleo o si lo inscribió, por `DefinicionProcedimiento`, el procedimiento del expediente; si
no, se rechaza con `TIPO_NO_REGISTRADO`. El núcleo no conoce los valores de bachiller ni de
titulación.

Esta regla es técnica: permite operar el modelo provisional de un trámite por integrante sin
decidir si la UNSCH exige un expediente físico conjunto o uno por integrante (spec, aspecto 16).
Si se valida un expediente conjunto, basta con que exista un único subproceso.

### RecepcionFisica
| Campo | Tipo | Reglas |
|-------|------|--------|
| id | UUID PK | |
| expediente | FK Expediente | |
| subproceso | FK Subproceso ? | en TITULACION_TESIS, el subproceso al que corresponde la presentación (cuando `tramite` es SOLICITUD_TITULO, el TRAMITE_TITULO del integrante que presenta); vacío en BACHILLER |
| tramite | texto | qué presentación recibe; valor inscrito por el procedimiento del expediente (ver "Vocabulario extensible"). No lo envía Mesa de Partes: se obtiene de la definición del procedimiento según el estado "pendiente de recepción física" en que está el expediente o el subproceso (research R2). Hoy: bachiller inscribe SOLICITUD_BACHILLER; titulación, PROYECTO_TESIS, TESIS_CONCLUIDA, SOLICITUD_SUSTENTACION y SOLICITUD_TITULO |
| numero_expediente_oficial | texto | obligatorio; único por año: restricción en la base sobre `(numero_expediente_oficial, anio)` |
| anio | entero | año de `fecha_oficial` en la hora de Lima (America/Lima), calculado y guardado al registrar la recepción; no se edita. Se guarda como campo porque PostgreSQL no puede indexar el año de una fecha con zona horaria |
| fecha_oficial | fecha-hora | obligatoria; no futura |
| constancia | FK Documento | obligatoria (archivo de la constancia de recepción) |
| registrado_por | FK Usuario | debe tener rol activo MESA_PARTES (FR-006a) |

Regla: la recepción física es el evento desde el que se cuentan los plazos de la etapa siguiente
(FR-006b).

### Etapa
| Campo | Tipo | Reglas |
|-------|------|--------|
| id | UUID PK | |
| expediente | FK Expediente | |
| subproceso | FK Subproceso ? | obligatorio en TITULACION_TESIS; vacío en BACHILLER |
| codigo | texto | p. ej. `BAC_DICTAMEN_COMISION` |
| rol_responsable | enumeración de rol | |
| responsable | FK Usuario ? | cuando hay una persona concreta (jurado, asesor) |
| estado | enumeración | PENDIENTE, EN_CURSO, OBSERVADA, COMPLETADA, ANULADA. Solo lo cambian acciones de usuarios autorizados |
| inicio | fecha-hora ? | evento de inicio (recepción, derivación, etc.) |
| vence | fecha-hora ? | calculada con CalendarioHabil al iniciar la etapa |
| completada_en | fecha-hora ? | |

**Vencimiento**: "vencida" **no es un estado ni un campo que se modifique**. Es una condición
calculada: `vence < ahora` y `estado` no es COMPLETADA ni ANULADA. Cuando `revisar_plazos` la
detecta, registra una `AlertaPlazo` (§6) y notifica, pero no cambia `Etapa.estado`,
`Expediente.estado` ni `Subproceso.estado` (FR-008, FR-025, research R7).

**Estados de la máquina y etapas** (decisión del 2026-12-12, F4; research R2, R5). La máquina
inscrita asigna a cada estado no final una etapa (código, nombre, rol responsable y regla de
plazo); varios estados pueden compartir la misma etapa, y los estados finales no tienen etapa. Al
aplicar una transición:
- si el estado de destino tiene **otra** etapa: la etapa actual pasa a COMPLETADA (con
  `completada_en`) y se crea la nueva en EN_CURSO, con `inicio` según el evento de inicio de su
  regla de plazo y `vence` calculado con `CalendarioHabil` sobre los parámetros congelados (o
  vacío si la regla no tiene evento de inicio definido, como en el aspecto 3);
- si comparte **la misma** etapa: la etapa no se crea de nuevo; su estado pasa a OBSERVADA o a
  EN_CURSO según lo que la máquina indique para ese estado, y `vence` solo se recalcula si la
  transición declara que reinicia el plazo. El núcleo no elige esa regla: la declara cada
  procedimiento;
- si el destino es final: la etapa actual pasa a COMPLETADA y no se crea otra; se fija
  `cerrado_en` en el expediente (sin subprocesos) o `concluido_en` en el subproceso;
- `Expediente.etapa_actual` y `Subproceso.etapa_actual` apuntan siempre a la etapa del estado
  actual. Una etapa que deja de aplicar sin completarse (por ejemplo, al concluir su subproceso
  por otra vía) pasa a ANULADA.

### Documento
| Campo | Tipo | Reglas |
|-------|------|--------|
| id | UUID PK | |
| expediente | FK Expediente | |
| subproceso | FK Subproceso ? | vacío en BACHILLER; en TITULACION_TESIS, el subproceso al que pertenece. Obligatorio al cargarlo cuando hay más de un subproceso abierto (ver "Selección del subproceso") |
| tipo_requisito | FK TipoRequisito ? | vacío para documentos emitidos |
| clase | enumeración | REQUISITO, CONSTANCIA_RECEPCION, DICTAMEN, ACTO_ADMINISTRATIVO, RESOLUCION, ACTA |
| archivo | ruta ? | PDF o JPG/PNG, ≤ 10 MB (configurable) |
| sha256 | texto ? | |
| numero, fecha_emision | texto ?, fecha ? | obligatorios para DICTAMEN, ACTO_ADMINISTRATIVO, RESOLUCION (FR-007) |
| datos | JSON ? | para requisitos de tipo DATO (p. ej. número de recibo) |
| verificacion_externa | enumeración ? | PENDIENTE, VERIFICADO, RECHAZADO, NO_DISPONIBLE |
| subido_por | FK Usuario | |
| reemplazado_por | FK Documento ? | los documentos no se borran; se reemplazan (ver "Versiones") |

**Versiones** (decisión del 2026-12-12, F4): cargar un requisito (clase REQUISITO) para el mismo
`tipo_requisito` y el mismo subproceso (o sin subproceso) crea una versión nueva; la anterior
queda con `reemplazado_por` apuntando a la nueva y se conserva con su archivo. Solo la versión sin
`reemplazado_por` cuenta como requisito cumplido. Restricción en la base: como máximo una versión
vigente por `(expediente, subproceso, tipo_requisito)` entre los requisitos (índice único parcial
sobre `reemplazado_por` vacío, que trata los nulos de `subproceso` como iguales). La carga bloquea
el expediente según "Concurrencia e integridad". Los documentos emitidos (dictámenes, actos,
resoluciones, actas, constancias) no se reemplazan automáticamente: cada uno es un acto distinto.
El detalle del expediente lista los documentos recibidos y emitidos, con sus versiones.

### Observacion
| Campo | Tipo | Reglas |
|-------|------|--------|
| id | UUID PK | |
| etapa | FK Etapa | |
| ronda | entero | 1 o 2 para etapas de jurado (FR-014); sin límite en revisión documental |
| autor | FK Usuario | |
| texto | texto | obligatorio |
| estado | enumeración | PENDIENTE, LEVANTADA |
| plazo_levantamiento | fecha-hora ? | 7 días hábiles en proyecto (Art. 19) |
| levantada_en | fecha-hora ? | |

**Subsanación** (decisión del 2026-12-12, F4): el estudiante marca cada observación como
LEVANTADA (`POST /observaciones/{id}/levantar`, con comentario o documento). La transición que la
máquina marca como subsanación (p. ej., OBSERVADO → EN_COMISION) solo se admite si la etapa no
tiene observaciones PENDIENTE; si las tiene, responde 409 `OBSERVACIONES_PENDIENTES`.

### Decision
`Decision(id, expediente FK, etapa FK, tipo, resultado: FAVORABLE | DESFAVORABLE, documento FK,
registrada_por FK, rol_activo)`. Restricción de unicidad en la base sobre `(etapa, tipo,
documento)`: el doble envío de la misma decisión sobre la misma etapa no se registra dos veces
(research R19). Un mismo documento **puede** respaldar decisiones de etapas distintas, incluidas
las de distintos subprocesos (por ejemplo, una sola resolución para los dos integrantes de una
tesis grupal): si eso procede o no depende de aspectos normativos pendientes (spec, aspecto 16),
y la base no lo impide. Registrar una `Decision` es la única forma de avanzar las etapas
que dependen de una autoridad (FR-008). La etapa, y por tanto el subproceso, se determina según
"Selección del subproceso" (§3).

**Quién la registra** (decisión del 2026-12-12, F4; research R4): la definición del procedimiento
indica, para cada tipo, en qué estados se admite y qué roles pueden registrarlo; fuera de eso, 403.
`PERSONAL_ADMINISTRATIVO` puede registrar los tipos que el procedimiento le asigne (actos de
órganos colegiados que no son usuarios del sistema): es un **registro documental** de la decisión
de la autoridad, siempre con el documento emitido (número y fecha), y nunca la emite ni la
sustituye. La auditoría guarda el rol activo.

**Delegación por tipo** (research R2, "Extensión del núcleo por procedimiento"): si el tipo solo
produce una transición 🔒, la aplica el motor común con la máquina inscrita. Si esa transición
tiene un **efecto posterior** inscrito (abrir el subproceso siguiente, crear los trámites de
título, cambiar el estado general), el motor lo invoca en la misma transacción; el efecto es
idempotente y, si falla, no se guarda nada. Si necesita lógica
del procedimiento, `RegistrarDecision` la delega en el `ManejadorDecision` inscrito para ese tipo,
dentro de la misma transacción; sin manejador inscrito responde 409 `MANEJADOR_NO_REGISTRADO` y
no guarda nada.

**RESOLUCION_CAMBIO**: su manejador lo inscribe `titulacion`. La API exige `solicitud_cambio_id`
(la solicitud debe estar PENDIENTE y pertenecer al expediente; si falta,
`SOLICITUD_CAMBIO_REQUERIDA`) y no lo admite con otros tipos. El vínculo se guarda en
`SolicitudCambio.decision` (§4), no en `Decision`, para que el núcleo `expedientes` no dependa del
módulo `titulacion`.

`tipo` es texto validado (ver "Vocabulario extensible"); el núcleo no define ningún valor. Cada
procedimiento inscribe los suyos con la transición 🔒 que producen. Valores que se inscriben hoy
(`TipoDecision` en contracts/api-sistema.yaml los muestra como ejemplos):

| tipo | Transición 🔒 (§5) |
|------|--------------------|
| DICTAMEN_COMISION | Bachiller: EN_COMISION → DICTAMINADO; TRAMITE_TITULO: EN_COMISION → EN_FACULTAD |
| ACTO_FACULTAD | Bachiller y TRAMITE_TITULO: EN_FACULTAD → EN_UNIDAD_CGT |
| CONFORMIDAD_UNIDAD_CGT | Bachiller y TRAMITE_TITULO: EN_UNIDAD_CGT → EN_CONSEJO_UNIVERSITARIO |
| ACUERDO_CONSEJO_UNIVERSITARIO | Bachiller: → GRADO_CONFERIDO (FAVORABLE) o DENEGADO; TRAMITE_TITULO: → TITULO_CONFERIDO o DENEGADO |
| NOMINACION_JURADO | PROYECTO: PROYECTO_RECIBIDO → PROYECTO_EN_REVISION (se registra con PUT /titulacion/{id}/jurado) |
| DICTAMEN_JURADO_PROYECTO | PROYECTO: PROYECTO_EN_REVISION → PROYECTO_APROBADO |
| INSCRIPCION_PROYECTO | PROYECTO: PROYECTO_APROBADO → INSCRITO |
| DICTAMEN_JURADO_TESIS | EJECUCION: TESIS_EN_REVISION → TESIS_APROBADA |
| APROBACION_SUSTENTACION | SUSTENTACION: APROBADO → SUSTENTACION_CONCLUIDA |
| RESOLUCION_CAMBIO | Aplica una `SolicitudCambio` (sin cambio de estado del subproceso) |

Una decisión DESFAVORABLE solo produce la transición que §5 indique para ese caso; si §5 no la
define, la decisión queda registrada y el estado no cambia.

### Concurrencia e integridad [expedientes]
Regla para varias réplicas y varios procesos (research R19):
- **Bloqueo de fila**: todo caso de uso que cambie el estado de un expediente o de un
  subproceso se ejecuta en una transacción.
  - **Qué incluye**: transiciones, decisiones, observaciones y su levantamiento, envío,
    recepción física, apertura y conclusión de subprocesos, y los casos de uso de cada
    procedimiento que cambian estado.
  - **Orden**: antes de leer el estado bloquea con `SELECT … FOR UPDATE` primero la fila del
    `Expediente` y después la del `Subproceso` afectado. Nunca en otro orden.
- **Solicitudes simultáneas**: la segunda espera y vuelve a validar sobre el estado
  actualizado. Si la acción ya no está permitida, responde 409 `TRANSICION_NO_PERMITIDA`. Si la
  espera supera `DB_LOCK_TIMEOUT` (5 s por defecto), responde 409 `EXPEDIENTE_OCUPADO` y no
  guarda nada.
- **Restricciones en la base** (última barrera, aunque falle el bloqueo):
  - `Expediente.codigo` único;
  - `ContadorExpediente (procedimiento, anio)` único;
  - `RecepcionFisica (numero_expediente_oficial, anio)` único;
  - `Decision (etapa, tipo, documento)` único;
  - unicidades parciales de `Subproceso`;
  - `SolicitudCambio.decision` único (§4);
  - `Calificacion` única por miembro (§4);
  - `AlertaPlazo` y `Notificacion` (§6).
- **Sin reglas normativas no validadas**: no se agregan restricciones que dependan de una regla
  no validada. Por ejemplo, el número de expedientes en curso por estudiante no se limita.

## 4. Titulación mediante tesis [titulacion]

Las entidades de esta sección pertenecen al expediente de TITULACION_TESIS y a sus subprocesos.
La entidad `Subproceso` está en §3, en el núcleo `expedientes`; `titulacion` la usa mediante los
casos de uso y puertos de ese módulo.

### ProyectoTesis [titulacion/proyecto]
| Campo | Tipo | Reglas |
|-------|------|--------|
| expediente | FK Expediente (1:1) | procedimiento TITULACION_TESIS |
| titulo | texto | |
| linea_investigacion | texto | |
| enfoque | enumeración | CUALITATIVO, CUANTITATIVO, MIXTO (Art. 14) |
| asesor | FK Docente | debe cumplir `puede_ser_asesor` |
| verificacion_docente | JSON | constancia de la consulta al servicio de personal docente sobre el asesor (y el coasesor docente) |
| coasesor | FK Docente o persona externa ? | Art. 31 |
| verificacion_bachiller | JSON | constancia de la consulta del grado de bachiller de cada integrante al registro académico |
| cronograma | JSON | hitos del proyecto (Art. 23) |
| inscrito_en | fecha ? | con el acto administrativo de inscripción (Art. 22) |
| url_repositorio | URL ? | Disposición Novena |
| resultado_originalidad | JSON ? | porcentaje y constancia (Art. 21) |

### Jurado y MiembroJurado
`Jurado(id, expediente FK, acto_nominacion FK Documento, nominado_en)`;
`MiembroJurado(jurado FK, docente FK, cargo: PRESIDENTE | MIEMBRO, es_asesor: booleano,
vigente: booleano, reemplaza_a FK ?, verificacion_docente JSON)`. Reglas: exactamente 3 miembros vigentes, exactamente 1
PRESIDENTE y exactamente 1 con `es_asesor` (FR-013, Art. 16). Se sugiere como presidente al de
mayor categoría y antigüedad. El mismo jurado revisa proyecto, tesis y sustentación (Art. 25, 36).

### Sustentacion [titulacion/sustentacion]
| Campo | Tipo | Reglas |
|-------|------|--------|
| id | UUID PK | |
| expediente | FK Expediente | procedimiento TITULACION_TESIS; subproceso SUSTENTACION |
| intento | entero | 1 o 2 (Art. 45) |
| fecha_hora, lugar | fecha-hora, texto | |
| preside | FK Usuario | Decano o docente delegado (Art. 36) |
| publicada_en | fecha-hora ? | advertencia si < 48 h antes (Art. 35) |
| ejemplares_entregados_en | fecha ? | advertencia si < 7 días hábiles antes (Art. 38) |
| estado | enumeración | PROGRAMADA, SUSPENDIDA, REALIZADA |
| nota_final | entero ? | calculada |
| resultado | enumeración ? | DESAPROBADO, APROBADO, APROBADO_MENCION_HONROSA, APROBADO_EXCELENCIA |
| con_observaciones | booleano | abre plazo de 15 días hábiles (Art. 44) |

### Calificacion
`Calificacion(sustentacion FK, miembro FK MiembroJurado, nota entero 0..20)`. Única por miembro.
**Regla de nota final** (Art. 42): `nota_final = piso(promedio + 0,5)`. **Resultado** (Art. 43):
0–10 DESAPROBADO; 11–16 APROBADO; 17–19 APROBADO_MENCION_HONROSA; 20 APROBADO_EXCELENCIA.

### SolicitudCambio
`SolicitudCambio(expediente FK, tipo: ASESOR | MIEMBRO_JURADO, solicitante FK, justificacion,
estado: PENDIENTE | RESUELTA_FAVORABLE | RESUELTA_DESFAVORABLE, resolucion FK Documento ?,
decision FK Decision ? única)`. `decision` es la decisión RESOLUCION_CAMBIO que la resolvió (§3,
Decision); es única en la base, para que una decisión no resuelva dos solicitudes (research R19).
El cambio solo se aplica con la resolución registrada (FR-022).

### RetiroIntegrante [titulacion]
`RetiroIntegrante(id, expediente FK, integrante FK IntegranteExpediente, motivo, sustento FK
Documento ?, registrado_por FK Usuario, rol_activo, registrado_en, estado: PENDIENTE_RESOLUCION |
RESOLUCION_REGISTRADA, resolucion FK Documento ?)`.
Reglas (spec, casos límite; Art. 23): lo registra un integrante del expediente (rol ESTUDIANTE) o
el Personal administrativo de la facultad; la resolución la registra el Personal administrativo
de la facultad. **El sistema no decide la continuidad**: registrar el retiro o su resolución no
modifica `IntegranteExpediente`, no cierra ni cambia subprocesos, no cambia estados y no crea
expedientes. Mientras el retiro está registrado, el expediente muestra un aviso y se notifica al
otro integrante, al asesor y al Director de Escuela. La aplicación de lo que resuelva la Facultad
no se automatiza en esta versión.

## 5. Máquinas de estado

Las transiciones marcadas con 🔒 solo ocurren al registrar una `Decision` con su documento
(FR-008). Las demás también las ejecuta un usuario autorizado (estudiante, Mesa de Partes,
Director, etc.). **Ningún proceso automático ejecuta transiciones**: `revisar_plazos` solo
calcula vencimientos, registra alertas y notifica (research R7). Todas las transiciones se
registran en la auditoría. Las consecuencias indicadas entre paréntesis (por ejemplo, "concluye
PROYECTO; abre EJECUCION") son **efectos posteriores** que inscribe el procedimiento y se ejecutan
en la misma transacción que la transición (§3, Decision; research R2).

### 5.1 Procedimiento 1: grado académico de bachiller (Art. 10–12)
```text
BORRADOR ──(estudiante envía, requisitos completos)──▶ PENDIENTE_RECEPCION_FISICA
PENDIENTE_RECEPCION_FISICA ──(MESA_PARTES registra recepción)──▶ EN_ESCUELA
EN_ESCUELA ──(DIRECTOR deriva)──▶ EN_COMISION                     [Escuela: 5 d.h. para tramitar a la Comisión; evento de inicio pendiente, Art. 11]
EN_COMISION ──(observa)──▶ OBSERVADO ──(estudiante subsana)──▶ EN_COMISION   [Comisión: 5 d.h. desde que recibe el expediente, Art. 11]
EN_COMISION ──🔒 dictamen FAVORABLE──▶ DICTAMINADO
DICTAMINADO ──(DIRECTOR tramita el dictamen al Decanato)──▶ EN_FACULTAD   [7 d.h. desde la recepción del dictamen, Art. 12]
EN_FACULTAD ──🔒 aprobación en Consejo de Facultad (FAVORABLE)──▶ EN_UNIDAD_CGT   [la Facultad eleva a la Unidad]
EN_UNIDAD_CGT ──(observa)──▶ OBSERVADO_UNIDAD ──(subsana)──▶ EN_UNIDAD_CGT
EN_UNIDAD_CGT ──🔒 revisión y propuesta al CU (FAVORABLE)──▶ EN_CONSEJO_UNIVERSITARIO
EN_CONSEJO_UNIVERSITARIO ──🔒 acuerdo──▶ GRADO_CONFERIDO | DENEGADO
```
**Plazos del Art. 11–12 (decisión del 2026-12-13)**: el Art. 11 fija 5 días hábiles para que la
Escuela tramite el expediente a la Comisión y 5 días hábiles para que la Comisión emita el dictamen
**desde que recibe el expediente** (se cuenta desde la derivación); el Director tramita el dictamen
al Decanato, previa aprobación en Consejo de Facultad. El Art. 12 fija 7 días hábiles desde la
recepción del dictamen para que la Facultad eleve el expediente a la Unidad, para su revisión y
propuesta al Consejo Universitario. **Pendiente**: desde qué evento se cuentan los 5 días de la
Escuela (aspecto 17); esa etapa no calcula vencimiento.
**Resultados desfavorables**: el dictamen, la aprobación de la Facultad y la propuesta de la
Unidad solo hacen avanzar el expediente si son favorables. Uno desfavorable queda registrado con su
documento y el estado no cambia: los Art. 11–12 no dicen qué sigue. La propuesta de la Unidad no
otorga el grado; lo otorga o deniega el acuerdo del Consejo Universitario.

### 5.2 Procedimiento 2: título profesional mediante tesis (Art. 13–48 y 73–75)

Un solo procedimiento y un solo expediente (research R18). El estado general del expediente
indica la fase; el detalle vive en la máquina de estados de cada subproceso.

```text
Expediente.estado (TITULACION_TESIS):
BORRADOR ─▶ EN_PROYECTO ─▶ EN_EJECUCION ─▶ EN_SUSTENTACION ─▶ EN_TRAMITE_TITULO ─▶ CONCLUIDO
```
No se define un estado general de cierre o archivo del expediente: los supuestos en los que el
expediente administrativo se cierra (por ejemplo, tras un segundo desaprobado, Art. 45, o al
quedar sin efecto lo actuado, Art. 46) están pendientes de validación (spec, aspectos 7 y 15).
El estado general cambia solo como consecuencia de una transición de subproceso ejecutada por un
usuario autorizado. CONCLUIDO se alcanza cuando terminan los trámites de título de todos los
integrantes; el resultado de cada uno (TITULO_CONFERIDO o DENEGADO) queda en su subproceso.

#### Subprocesos PROYECTO, EJECUCION y SUSTENTACION (Art. 14–48)
```text
PROYECTO:
BORRADOR ──(envía)──▶ PENDIENTE_RECEPCION_FISICA ──(MESA_PARTES)──▶ PROYECTO_RECIBIDO
PROYECTO_RECIBIDO ──🔒 nominación de jurado (DECANO + DIRECTOR)──▶ PROYECTO_EN_REVISION   [7 d.h.; dictamen 15 d.h. sin vencimiento calculado: aspecto 3]
PROYECTO_EN_REVISION ──(jurado observa, ronda ≤ 2)──▶ PROYECTO_OBSERVADO
PROYECTO_OBSERVADO ──(tesista levanta)──▶ PROYECTO_EN_REVISION           [levantamiento 7 d.h.]
PROYECTO_EN_REVISION ──🔒 dictamen favorable──▶ PROYECTO_APROBADO
PROYECTO_APROBADO ──🔒 acto de inscripción──▶ INSCRITO   (concluye PROYECTO; abre EJECUCION)

EJECUCION:
EN_EJECUCION ──(presenta tesis + recepción física)──▶ TESIS_RECIBIDA
TESIS_RECIBIDA ──(facultad remite al jurado)──▶ TESIS_EN_REVISION        [5 d.h.; dictamen 15 d.h.]
TESIS_EN_REVISION ──(observa, ronda ≤ 2)⇄ TESIS_OBSERVADA
TESIS_EN_REVISION ──🔒 aprobación──▶ TESIS_APROBADA   (concluye EJECUCION; abre SUSTENTACION)

SUSTENTACION:
EXPEDITO_SUSTENTACION ──(solicitud + recepción física; DECANO programa)──▶ SUSTENTACION_PROGRAMADA
SUSTENTACION_PROGRAMADA ──(inasistencia justificada)──▶ SUSTENTACION_PROGRAMADA (reprogramada 48 h)
SUSTENTACION_PROGRAMADA ──(jurado califica)──▶ APROBADO | APROBADO_CON_OBSERVACIONES | DESAPROBADO
APROBADO_CON_OBSERVACIONES ──(subsana en 15 d.h.)──▶ APROBADO
DESAPROBADO (intento 1) ──(nueva fecha ≤ 3 meses)──▶ SUSTENTACION_PROGRAMADA
DESAPROBADO (intento 2) ──▶ REQUIERE_NUEVO_PROYECTO   (resultado académico; ver regla del Art. 45)
APROBADO ──🔒 acto resolutivo + URL de repositorio──▶ SUSTENTACION_CONCLUIDA   (crea TRAMITE_TITULO en BORRADOR, uno por integrante)
```
SUSTENTACION empieza en EXPEDITO_SUSTENTACION, desde donde corre el plazo de 30 días hábiles para
sustentar. Si después de la segunda ronda subsisten observaciones, el subproceso queda en la etapa
con la marca "pendiente de validación normativa" (spec, aspecto 4): el sistema no decide.

**Segundo desaprobado (Art. 45): regla académica y regla administrativa por separado.**
- *Regla académica (definida en el reglamento)*: tras un primer desaprobado se puede solicitar
  una nueva fecha para sustentar la misma tesis dentro de los 3 meses siguientes; si se vuelve a
  desaprobar, "debe elaborar un nuevo Proyecto de tesis y tesis". El sistema registra el
  resultado, deja el subproceso SUSTENTACION en REQUIERE_NUEVO_PROYECTO e informa al tesista y a
  los responsables de esa exigencia.
- *Regla administrativa (pendiente de validación, spec, aspecto 15)*: el Art. 45 no dice si el
  expediente se cierra o archiva, si el nuevo proyecto continúa en el mismo expediente o abre uno
  nuevo, ni qué ocurre con el asesor, el jurado y los documentos ya presentados. Hasta que se
  valide, el sistema **no cierra el expediente ni crea uno nuevo por sí mismo**: el estado general
  no cambia por esta causa y el expediente muestra el aviso normativo correspondiente.

#### Subproceso TRAMITE_TITULO (Art. 73–75), uno por integrante
```text
BORRADOR ──(envía; requisitos a–n)──▶ PENDIENTE_RECEPCION_FISICA ──(MESA_PARTES)──▶ EN_DECANATO
EN_DECANATO ──(DECANO deriva)──▶ EN_COMISION                              [5 d.h.]
EN_COMISION ⇄ OBSERVADO;  EN_COMISION ──🔒 dictamen──▶ EN_FACULTAD
EN_FACULTAD ──🔒 acto administrativo──▶ EN_UNIDAD_CGT ⇄ OBSERVADO_UNIDAD
EN_UNIDAD_CGT ──🔒 conformidad──▶ EN_CONSEJO_UNIVERSITARIO ──🔒 acuerdo──▶ TITULO_CONFERIDO | DENEGADO
```
**Creación**: al registrarse la decisión APROBACION_SUSTENTACION (SUSTENTACION_CONCLUIDA), el
sistema crea un subproceso TRAMITE_TITULO **en estado BORRADOR** por cada integrante. Crearlo no
aprueba, no presenta y no confiere el título: no ejecuta ninguna transición de esta máquina. El
paso a PENDIENTE_RECEPCION_FISICA requiere que el titulando envíe su trámite con los requisitos
completos, y TITULO_CONFERIDO solo se alcanza con la decisión 🔒 del Consejo Universitario.
`POST /titulacion/{id}/tramite-titulo` no crea el subproceso: precarga los requisitos conocidos
del subproceso del integrante autenticado. Que el subproceso exista desde la conclusión permite
registrar las alertas del Art. 46 por subproceso.

Alertas (sin cambio de estado): el subproceso sigue sin enviarse 30 d.h. después de la
sustentación, y se acerca a los 6 meses (Art. 46). El sistema no deja sin efecto lo actuado: solo
alerta.

## 6. Plazos, notificaciones y auditoría

### AlertaPlazo [plazos]
| Campo | Tipo | Reglas |
|-------|------|--------|
| id | UUID PK | |
| etapa | FK Etapa ? | etapa con plazo |
| subproceso | FK Subproceso ? | para las alertas del Art. 46, que no dependen de una etapa |
| tipo | texto | genéricos del núcleo: POR_VENCER, VENCIDO; inscritos por titulación: INICIO_TITULO_FUERA_PLAZO, CADUCIDAD_TITULO_PROXIMA (§3, "Vocabulario extensible") |
| vence | fecha-hora | vencimiento que originó la alerta |
| detectada_en | fecha-hora | |
| ejecucion | FK EjecucionTarea | |

Reglas: única por `(etapa, tipo)` o `(subproceso, tipo)`, para que repetir `revisar_plazos` no la
duplique. Solo inserción por la tarea; **no modifica ninguna otra entidad**. La bandeja y el
detalle muestran "vencida" a partir de la condición calculada de `Etapa` (§3), y estas alertas
dejan constancia de cuándo se detectó (FR-025).

### EjecucionTarea [compartido]
`EjecucionTarea(id, tarea: REVISAR_PLAZOS | RESPALDAR | RESTAURAR, inicio, fin ?, estado: EXITOSA
| FALLIDA | OMITIDA_EN_CURSO, alertas_registradas ?, notificaciones_creadas ?, detalle JSON ?,
error ?)` (research R7, R16). Pertenece a la infraestructura común de tareas de `compartido` y se
crea en la fase fundacional (research R7, "Infraestructura común de tareas"). La misma tabla
registra las ejecuciones de `revisar_plazos`, `respaldar` y `restaurar`.

`detalle` en RESTAURAR: respaldo usado, si hubo sobrescritura confirmada, nombre de la base
previa conservada y resultado de la conciliación de la auditoría (registros del respaldo,
reincorporados y referencias sin entidad). Una restauración exitosa se registra en la base
resultante; una fallida, en la base actual (que queda intacta). Además, siempre en la salida del
comando y en el registro del destino de respaldos, para que quede constancia aunque falle.

### FechaFijada [compartido]
`FechaFijada(id = 1, fecha_hora, fijada_en)`: una sola fila, usada solo con `ENTORNO=desarrollo`
(comando `fijar_fecha`, quickstart). `RelojFijable` la lee de la base en cada consulta, de modo
que todas las réplicas del backend y el `programador` usan la misma fecha (research R19). Fuera
de desarrollo no se consulta y el comando se niega.

### Manifiesto de respaldo y auditoría conservada (fuera de la base)
No son tablas: son archivos en el destino de respaldos (research R16).
- **Manifiesto** de cada respaldo: volcado de la base al que corresponde, SHA-256 de cada
  documento que referencia la base, y resumen de la auditoría (número de registros, fecha del
  último y hash de sus identificadores).
- **Auditoría conservada**: copia de todos los registros de `RegistroAuditoria` de la base que se
  va a sobrescribir, con el SHA-256 de cada registro y del archivo. Se escribe y se comprueba
  antes de tocar la base, y no se elimina con la retención.

### Notificacion [notificaciones]
`Notificacion(id, destinatario FK Usuario, expediente FK ?, etapa FK ?, alerta FK AlertaPlazo ?,
tipo texto, mensaje, leida_en ?)`. `tipo`: genéricos del núcleo ETAPA_ASIGNADA, OBSERVACION,
POR_VENCER, VENCIDO y DECISION; inscrito por titulación, RETIRO_INTEGRANTE (§3, "Vocabulario
extensible").
Regla: restricción de unicidad sobre `(destinatario, alerta)` cuando hay alerta, para que
`revisar_plazos` no duplique avisos de plazo (incluidos los del Art. 46, que no tienen etapa).
Destinatarios de las alertas de plazo: el responsable de la etapa y, si corresponde, el
estudiante. Cuando la etapa vencida o por vencer corresponde al jurado (rol JURADO), también el
**Decano** de la facultad del expediente (Art. 27). La alerta solo informa: el sistema no aplica la
llamada de atención ni la sanción del Art. 27.

### RegistroAuditoria [auditoria]
`RegistroAuditoria(id, fecha_hora, usuario_id ?, rol_activo, accion, entidad, entidad_id,
expediente_id ?, resumen JSON)`. Clave primaria `(id, fecha_hora)`: la tabla está particionada
por año de `fecha_hora` (con una partición por defecto), y PostgreSQL exige que la clave incluya la
columna de partición; el modelo la declara igual (`CompositePrimaryKey`) y no la gestiona Django
(`managed = False`). `id` (UUID aleatorio) identifica el registro por sí solo. Solo inserción, con
dos capas (research R10): el rol de la aplicación solo tiene SELECT e INSERT, y los triggers de
PostgreSQL impiden UPDATE, DELETE y TRUNCATE en la tabla y en cada partición. `usuario_id` y `expediente_id` son identificadores **sin restricción de
integridad referencial** en la base, para que un registro conservado se pueda reincorporar
aunque la entidad no exista en una base restaurada (research R16, "Conservación de la auditoría
al restaurar"); la aplicación valida la referencia al insertar. Una restauración no elimina ni
modifica ningún registro: los conserva y los reincorpora con su mismo identificador y fecha.
`accion` es el tipo de evento. No se almacenan direcciones IP (decisión del 2026-12-11, R10).
**Historial visible del expediente** (decisión del 2026-12-12, research R4): es una vista de estos
registros filtrada por `expediente_id` y por una lista cerrada de acciones del trámite, sin el
`resumen` técnico; al estudiante no le muestra quién actuó, salvo él mismo. La auditoría técnica
completa exige `CONSULTAR_AUDITORIA`.
El `resumen` no incluye contenido de documentos ni datos personales sensibles.

## 7. Correspondencia con la especificación

| Requisito | Dónde se modela |
|-----------|-----------------|
| FR-001 | Expediente.procedimiento (BACHILLER, TITULACION_TESIS), Subproceso |
| FR-002, FR-003 | Expediente, Subproceso, Etapa, Observacion |
| FR-005, FR-009, FR-012, FR-021 | TipoRequisito, Documento, parametros_congelados |
| FR-006, FR-006a, FR-006b | RecepcionFisica, Etapa.inicio |
| FR-007, FR-008 | Decision, Documento (clase emitida) |
| FR-011 | IntegranteExpediente, EscuelaProfesional.permite_tesis_grupal, RetiroIntegrante (caso límite, Art. 23) |
| FR-012, FR-013 (elegibilidad) | Docente (vínculo), verificacion_docente en ProyectoTesis y MiembroJurado; ProyectoTesis.verificacion_bachiller |
| FR-013, FR-014 | Jurado, MiembroJurado, Observacion.ronda |
| FR-017 – FR-019 | Sustentacion, Calificacion |
| FR-022 | SolicitudCambio (con su `decision` RESOLUCION_CAMBIO) |
| FR-020, FR-021 | ProyectoTesis.url_repositorio, Subproceso TRAMITE_TITULO |
| FR-023 – FR-025 | DiaNoLaborable, ParametroPlazo, Etapa.vence (vencida calculada), AlertaPlazo, EjecucionTarea, Notificacion |
| FR-026 – FR-027 | AsignacionRol, RegistroAuditoria.rol_activo |
| FR-029 | Catálogos |
| FR-033, SC-009 (escalamiento horizontal; research R19) | ContadorExpediente, "Concurrencia e integridad" (§3), FechaFijada; sesiones en PostgreSQL (§1) |

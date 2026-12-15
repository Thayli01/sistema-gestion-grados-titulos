# Research: Sistema de Gestión y Seguimiento de Grados y Títulos (UNSCH)

**Fase**: 0 | **Fecha**: 2026-12-10 | **Plan**: [plan.md](plan.md)

Este documento resuelve las incógnitas del contexto técnico. El stack está fijado por la
Constitución (Principio II) y no se discute aquí; solo se eligen versiones, librerías de apoyo
dentro de ese stack y patrones. Las decisiones R2, R3, R10, R12, R13, R16 y R17 resolvían
"Aspectos pendientes de validación" de la Constitución y quedaron incorporadas, en su parte
obligatoria, en la **enmienda 1.1.0** (2026-12-11). Esta incorporación se indica en el título de
cada una. Los detalles de implementación (herramientas, porcentajes, proveedores, lista de
servicios simulados) siguen definidos aquí y no en la Constitución.

## R1. Versiones del stack

- **Decision**: Python 3.12, Django 5.2 LTS, Django REST Framework 3.16; Node.js 24 LTS, React 19,
  Vite 7, TypeScript 5.x; PostgreSQL 17; Redis 7; Docker Engine con Docker Compose v2.
- **Rationale**: Django 5.2 es la versión LTS vigente (soporte hasta abril de 2028), lo que evita
  migraciones de framework durante el proyecto. Python 3.12 es compatible con todo el ecosistema
  de Django. Node 24 es la LTS activa. Para un desarrollador único conviene priorizar versiones LTS.
- **Alternatives considered**: Django 6.0 (no es LTS: obliga a actualizar antes); Python 3.14
  (algunas librerías de apoyo pueden no publicar aún ruedas compatibles).

## R2. Arquitectura hexagonal sobre Django (incorporada: Constitución 1.1.0, Principio I)

- **Decision**: cada módulo del backend tiene cuatro capas:
  - `dominio/`: entidades, objetos de valor, reglas y máquinas de estado en Python puro. **No
    importa Django.**
  - `aplicacion/`: casos de uso que orquestan el dominio y declaran **puertos** (interfaces con
    `typing.Protocol`) para repositorios, servicios externos, reloj y notificaciones.
  - `infraestructura/`: modelos del ORM de Django, repositorios que implementan los puertos y
    adaptadores HTTP hacia los servicios externos.
  - `api/`: serializadores y vistas de DRF; solo llaman a casos de uso.
  El límite se verifica con una prueba automatizada que falla si `dominio/` o `aplicacion/`
  importan `django` o `rest_framework`. La prueba recorre esas carpetas **a cualquier
  profundidad**, incluidos los subprocesos de `titulacion` (`titulacion/proyecto/dominio/`,
  etc.); la configuración de mypy usa el mismo criterio.
  - **Registro en Django**: cada carpeta de primer nivel de `backend/modulos/` es una aplicación
    de Django (`modulos.<modulo>`, con `apps.py` en la raíz del módulo y entrada en
    `INSTALLED_APPS`); `demo` también lo es. Los subprocesos de `titulacion` son subpaquetes de la
    aplicación `modulos.titulacion`, no aplicaciones propias. Los modelos se definen en
    `infraestructura/modelos.py` (o en `<subproceso>/infraestructura/modelos.py`) y el archivo
    `models.py` de la raíz del módulo solo los importa, para que Django los descubra; las
    migraciones quedan en `migrations/` de cada módulo. Los comandos de gestión van en
    `management/commands/` en la raíz del módulo, que es donde Django los busca, y solo
    construyen los adaptadores e invocan un caso de uso; no contienen reglas de negocio.
  - **Límites entre módulos** (decisión del 2026-12-11): los módulos comunes (`compartido`,
    `identidad`, `catalogos`, `auditoria`, `notificaciones`, `integraciones`, `expedientes` y
    `plazos`) **no importan** los módulos de procedimiento (`bachiller`, `titulacion`) ni
    `mock_servicios`, ni los nombran en referencias diferidas del ORM (por ejemplo,
    `"titulacion.Modelo"`). `bachiller` y `titulacion` no se importan entre sí. Ningún módulo
    importa `mock_servicios`; solo `config/` lo enruta. `demo` puede usar todos los módulos porque
    solo carga datos ficticios. Una segunda prueba de arquitectura lo verifica analizando las
    importaciones y las referencias diferidas, sin herramientas nuevas.
  - **Extensión del núcleo por procedimiento** (decisión del 2026-12-11): `expedientes` declara
    en `aplicacion/puertos.py` los puertos por los que cada procedimiento le aporta sus reglas, y
    mantiene en `aplicacion/registro.py` un registro donde se inscriben:
    - `DefinicionProcedimiento`: tipos de subproceso válidos, máquinas de estado por tipo de
      subproceso (o del procedimiento, en BACHILLER), la transición que dispara la recepción
      física y el **vocabulario del procedimiento**: tipos de decisión (con la transición 🔒 que
      produce cada uno), tipos de trámite de recepción física, y los tipos de alerta y de
      notificación propios del procedimiento. Además (decisiones del 2026-12-12, F4):
      - **Estados y etapas** (data-model §3, "Estados de la máquina y etapas"): cada estado no
        final de una máquina indica la etapa que le corresponde (código, nombre, rol
        responsable y regla de plazo). Varios estados pueden compartir una etapa (por ejemplo,
        el estado de observación y el de revisión). Los estados finales no tienen etapa y se
        marcan como finales.
      - **Recepción física**: para cada estado "pendiente de recepción física", el trámite que
        se recibe (`RecepcionFisica.tramite`) y la transición que produce el registro. La API de
        Mesa de Partes no recibe el trámite: lo obtiene de esta definición y del estado actual.
      - **Decisiones**: para cada tipo, en qué estados se admite y qué roles pueden
        registrarlo.
      - **Efectos posteriores a una transición**: acciones del procedimiento que deben ocurrir
        cuando se aplica una transición concreta (por ejemplo, abrir el subproceso siguiente,
        crear los trámites de título o cambiar el estado general). Se ejecutan en la misma
        transacción que la transición; si fallan, no se guarda nada. Una transición tiene como
        máximo un efecto inscrito (una segunda inscripción falla al arrancar), y cada efecto
        debe ser idempotente: si lo que crea ya existe, no lo duplica. El núcleo solo los
        invoca; no conoce su contenido.
    - `ParticipantesExpediente`: quiénes participan en un expediente con un rol sin ámbito fijo
      (ASESOR y JURADO) y qué expedientes corresponden a un usuario con ese rol. Lo inscribe el
      procedimiento que designa a esos participantes (hoy, `titulacion`). Sin inscripción, la
      lista es vacía y esos roles no ven expedientes de ese procedimiento.
    - `ManejadorDecision`: los tipos de decisión que necesitan lógica propia del procedimiento
      (hoy, `RESOLUCION_CAMBIO`), los campos adicionales que admite (`solicitud_cambio_id`), su
      validación y su aplicación dentro de la misma transacción que la `Decision`.
    - `VerificadorRequisito`: los códigos de requisito que verifica con un servicio externo, para
      el reintento genérico.
    Cada módulo de procedimiento se inscribe desde su `infraestructura/registro.py`, que llama el
    `ready()` de su `apps.py`; `expedientes` nunca importa al módulo que se inscribe.
    Comportamiento definido:
    - Dos inscripciones para el mismo procedimiento, tipo de decisión o código de requisito
      producen un error al arrancar. Un mismo valor (por ejemplo, `DICTAMEN_COMISION`) puede
      inscribirlo más de un procedimiento, porque cada inscripción pertenece a su procedimiento.
    - Un valor de vocabulario que no es del núcleo ni está inscrito por el procedimiento del
      expediente se rechaza con 400 `TIPO_NO_REGISTRADO`.
    - Una decisión de un tipo que necesita manejador, sin manejador inscrito, se rechaza con 409
      `MANEJADOR_NO_REGISTRADO` y no se guarda nada.
    - Un campo adicional (como `solicitud_cambio_id`) que el manejador del tipo no declara, o
      enviado con un tipo sin manejador, se rechaza con 400.
    - El reintento de un requisito sin verificador inscrito responde 409
      `VERIFICADOR_NO_REGISTRADO` y el documento no cambia.
    - Una acción sobre un procedimiento o tipo de subproceso sin definición inscrita responde 409
      `PROCEDIMIENTO_NO_REGISTRADO`.
    - Dos efectos inscritos para la misma transición producen un error al arrancar.
    Las decisiones cuya única consecuencia es una transición 🔒 las resuelve el motor común con la
    máquina inscrita y no necesitan manejador.
  - **Vocabulario extensible** (decisión del 2026-12-11): `Decision.tipo`,
    `RecepcionFisica.tramite`, `AlertaPlazo.tipo` y `Notificacion.tipo` son textos validados, no
    enumeraciones fijas, igual que `Subproceso.tipo`. También los estados: `Expediente.estado` y
    `Subproceso.estado` son textos validados contra la máquina inscrita (decisión del
    2026-12-12), y la API no cierra la lista de tipos de subproceso. El núcleo solo define los valores genéricos
    (alertas `POR_VENCER` y `VENCIDO`; notificaciones `ETAPA_ASIGNADA`, `OBSERVACION`,
    `POR_VENCER`, `VENCIDO` y `DECISION`). Los valores de bachiller y de titulación los inscribe
    cada procedimiento por `DefinicionProcedimiento`. `plazos` y `notificaciones` validan contra el
    registro de `expedientes`, que es un módulo común, así que no dependen de ningún módulo de
    procedimiento. La base no guarda restricciones con valores de un procedimiento.
- **Rationale**: cumple el Principio I sin pelear con Django: el ORM se usa con normalidad, pero
  queda en la capa de infraestructura. Las reglas del reglamento (plazos, rondas, calificación)
  quedan en el dominio y se prueban con pruebas unitarias rápidas, sin base de datos
  (Principio V). La prueba de importaciones evita sumar una herramienta nueva (Principio II).
- **Alternatives considered**: Django "clásico" con lógica en modelos y vistas (viola el Principio
  I); hexagonal estricto con mapeo completo entidad↔modelo en todos los módulos (demasiado costo
  para una sola persona: los módulos CRUD simples, como catálogos, usan una versión ligera con
  servicios de aplicación sobre el ORM, sin capa de dominio propia); `import-linter` (otra
  herramienta, sin beneficio frente a una prueba de 20 líneas).

## R3. Autenticación y rol activo (incorporada: Constitución 1.1.0, Principio III)

- **Decision**: autenticación por **sesión de Django** con cookie `HttpOnly`, `Secure` y
  `SameSite=Lax`, y protección CSRF. El frontend y la API se sirven bajo el mismo dominio
  mediante un proxy inverso. Cada usuario elige su **rol activo** (y ámbito) al iniciar sesión o
  desde el menú; el rol activo se guarda en la sesión, se valida en cada solicitud y se registra
  en la auditoría de cada acción (FR-026b, FR-027). Las cuentas de la demostración se crean con los
  datos de demostración; no hay autorregistro. La integración con un sistema de identidad
  institucional queda pendiente de autorización (Principio IV).
- **Rationale**: no requiere librerías adicionales; el token nunca es accesible desde JavaScript;
  cerrar sesión o desactivar un usuario tiene efecto inmediato. El rol activo resuelve el caso de
  una persona con los roles Mesa de Partes y Personal administrativo: sus acciones quedan
  diferenciadas.
- **Alternatives considered**: JWT (`djangorestframework-simplejwt`): agrega dependencia, el
  almacenamiento del token en el navegador es delicado y la revocación es compleja; autorización
  por la unión de todos los roles del usuario: impide saber con qué rol se actuó.

## R4. Modelo de permisos

- **Decision**: tabla `AsignacionRol(usuario, rol, facultad?, escuela?, vigente)`. Los permisos se
  definen en código como un mapa `rol → acciones` (por ejemplo, `registrar_recepcion_fisica` solo
  para `MESA_PARTES`) y se evalúan en la capa de aplicación junto con el ámbito del expediente. Las
  vistas de DRF tienen una clase de permiso que delega en esa evaluación.
- **Registro de decisiones por Personal administrativo** (decisión del 2026-12-12, F4):
  `PERSONAL_ADMINISTRATIVO` tiene la acción `REGISTRAR_DECISION` para **registrar
  documentalmente** las decisiones o actos que emite la autoridad competente (Consejo de
  Facultad, Consejo Universitario; spec, supuestos). No emite ni sustituye la decisión: toda
  `Decision` exige el documento emitido por la autoridad, con número y fecha (FR-007, FR-008).
  Para todos los roles, el procedimiento indica qué tipos de decisión puede registrar cada rol y
  en qué estados (R2); el núcleo lo valida además del mapa general, del ámbito de la asignación
  y del rol activo, y la auditoría registra con qué rol se hizo.
- **Historial del expediente y auditoría técnica** (decisión del 2026-12-12, F4):
  - El **historial visible** (`GET /expedientes/{id}/historial`) lo consulta quien puede
    consultar el expediente (`CONSULTAR_EXPEDIENTE` y ámbito), incluido el estudiante sobre su
    propio expediente. Muestra los eventos del trámite (creación, envío, recepción física,
    transiciones, observaciones y su levantamiento, decisiones, documentos y subprocesos) con
    fecha, etapa y rol. No muestra el `resumen` técnico, los accesos denegados, las descargas ni
    ningún dato de seguridad. Al estudiante no le muestra quién actuó, salvo él mismo: solo el
    rol y la dependencia.
  - La **auditoría técnica completa** del expediente (`GET /expedientes/{id}/auditoria`) y la
    consulta general (`GET /auditoria`) exigen `CONSULTAR_AUDITORIA` (hoy, ADMINISTRADOR).
  - Ambas se leen de `RegistroAuditoria`; el historial es una vista filtrada, no otra tabla.
- **Rationale**: los permisos son parte de las reglas del negocio y deben ser probables con
  pruebas unitarias. El ámbito (facultad/escuela) no cabe en los grupos de Django.
- **Alternatives considered**: grupos y permisos de Django (no modelan ámbito);
  `django-guardian` (permisos por objeto: más complejo de lo necesario).

## R5. Motor de etapas del procedimiento

- **Decision**: el procedimiento de bachiller y cada subproceso del procedimiento de titulación
  (proyecto, ejecución, sustentación y trámite de título; R18) se definen en el dominio como una
  **máquina de estados explícita**: etapas, transiciones permitidas,
  rol que puede ejecutar cada transición, requisitos de la etapa y regla de plazo (días hábiles y
  evento desde el que se cuenta). Los valores numéricos de plazos y la lista de requisitos se leen
  del catálogo configurable (FR-029) y se **congelan en el expediente al crearse** (US2, escenario 3).
  Una regla de plazo cuyo evento de inicio el reglamento no define no calcula vencimiento: la
  etapa se sigue sin `vence`, sin alertas, y con el aviso normativo que corresponda. Es el caso del
  dictamen del jurado sobre el proyecto (Art. 18; spec, aspecto 3).
  - **Configurable, sin interpretación en el núcleo** (decisión del 2026-12-12, F4): cada regla de
    plazo declara su evento de inicio (la fecha oficial de una recepción física, la fecha de la
    transición que inicia la etapa o "sin evento definido") y si una transición que vuelve a la
    misma etapa reinicia el plazo. El núcleo no elige ninguno por defecto: lo declara cada
    procedimiento. Pendiente: el evento de inicio del plazo de la Comisión dictaminadora del
    Art. 11 (recepción en la Escuela o derivación a la Comisión) se confirma con el texto del
    reglamento antes de definir la máquina de bachiller (T067); no se resuelve por suposición.
  - **Subsanación**: una transición marcada como subsanación solo se admite si la etapa no tiene
    observaciones PENDIENTE; si las tiene, responde 409 `OBSERVACIONES_PENDIENTES`.
  - **Cierre**: `Expediente.cerrado_en` solo se fija al llegar a un estado que la máquina marca
    como final. Ningún aspecto pendiente (por ejemplo, el 15) se trata como estado final.
- **Rationale**: las transiciones y el "quién puede hacer qué" del reglamento quedan en un solo
  lugar, legible y probado. Congelar los parámetros evita que un cambio de catálogo altere
  expedientes en curso.
- **Alternatives considered**: librería de máquinas de estado (`django-fsm`, `transitions`): acopla
  el dominio a Django o suma dependencia; motor BPMN (Camunda, etc.): desproporcionado.

## R6. Cálculo de días hábiles

- **Decision**: servicio de dominio `CalendarioHabil` que excluye sábados, domingos y las fechas de
  la tabla `DiaNoLaborable` (administrada en catálogos). El vencimiento se calcula como "el N-ésimo
  día hábil posterior a la fecha del evento de inicio". El reloj se inyecta como puerto para poder
  simular el paso del tiempo en las pruebas y en la demostración.
- **Rationale**: es la interpretación usual del cómputo de plazos en días hábiles de la Ley N°
  27444 (marco legal del reglamento, Art. 4). Los plazos en "horas" (48 horas, Art. 35 y 37) se
  calculan como horas corridas y se marcan en pantalla como pendientes de validación (spec,
  aspecto 8).
- **Alternatives considered**: librería `holidays` (no conoce feriados regionales ni días no
  laborables decretados por la universidad).

## R7. Alertas de plazo y tareas periódicas

- **Decision**: comando de gestión de Django `revisar_plazos`, **sin Celery**. Su alcance es
  limitado: **calcula vencimientos, registra alertas y genera notificaciones**, y nada más.
  - **No ejecuta transiciones**: no modifica el estado de ninguna etapa, subproceso ni
    expediente, ni aplica consecuencias (FR-008, FR-025; US4, escenario 3). Las transiciones
    administrativas siguen dependiendo de los usuarios autorizados. "Vencida" es una condición
    calculada (`vence` ya pasó y la etapa no está completada ni anulada), no un estado
    (data-model.md §3).
  - **Qué registra**: una `AlertaPlazo` de tipo `POR_VENCER` (2 días hábiles antes,
    configurable) o `VENCIDO` por etapa, y las alertas del Art. 46 sobre el inicio y la caducidad
    del trámite de título; por cada alerta nueva, una notificación al responsable y, si
    corresponde, al estudiante (FR-024). Si la etapa es del jurado, también se notifica al
    Decano de la facultad (Art. 27); el sistema no aplica la llamada de atención ni la sanción.
  La lógica vive en un caso de uso (`RevisarPlazos`) que el comando invoca; así puede dispararse
  desde distintos programadores según el entorno (ver R16), siempre con las mismas garantías:
  - **Idempotencia**: el caso de uso decide qué alertas deben existir a partir de la fecha actual
    y de los datos, no de lo que hizo la ejecución anterior. Una alerta ya registrada no se
    vuelve a crear; ejecutarlo dos veces seguidas produce el mismo resultado que una vez.
  - **Prevención de ejecuciones simultáneas**: al iniciar, toma un bloqueo consultivo de
    PostgreSQL (`pg_try_advisory_lock` con una clave fija por tarea). Si otra ejecución lo tiene,
    termina de inmediato con estado `OMITIDA_EN_CURSO`. El bloqueo se libera solo al cerrarse la
    conexión, por lo que una ejecución interrumpida no lo deja tomado.
  - **Registro de última ejecución**: tabla `EjecucionTarea(tarea, inicio, fin, estado: EXITOSA |
    FALLIDA | OMITIDA_EN_CURSO, alertas_registradas, notificaciones_creadas, error)`. El administrador
    ve la última ejecución exitosa, y el sistema muestra una advertencia si pasaron más de 3 horas
    sin una.
  - **Sin alertas ni notificaciones duplicadas**: restricciones de unicidad en la base de datos
    sobre `AlertaPlazo (etapa, tipo)` o `(subproceso, tipo)` y sobre `Notificacion (destinatario,
    alerta)`. La inserción ignora el conflicto, de modo que ni dos ejecuciones ni un reintento
    pueden duplicar un aviso, aunque fallara el bloqueo.
  - **Transacciones**: cada etapa se procesa en su propia transacción (alerta y notificaciones
    juntas); un error en una no deshace las demás y queda en `EjecucionTarea.error`.
  - **Prueba obligatoria** (R13): tras ejecutar la tarea sobre expedientes vencidos, los estados
    de etapas, subprocesos y expedientes son idénticos a los de antes.
  En Docker Compose lo ejecuta cada hora el servicio `programador` (misma imagen del backend, bucle
  simple de shell que ejecuta las tareas inscritas una tras otra, nunca dos a la vez). El mismo servicio ejecuta el comando `respaldar` con su propia frecuencia
  (R16).
  - **Infraestructura común de tareas** (decisión del 2026-12-11): el modelo `EjecucionTarea`, el
    bloqueo consultivo por tarea, el bucle del `programador` (que ejecuta cada comando inscrito
    con su frecuencia por variable de entorno) y la consulta de la última ejecución pertenecen al
    módulo `compartido` y se construyen en la fase fundacional. `revisar_plazos` (US4) y
    `respaldar`/`restaurar` (respaldos) solo se inscriben en ella, de modo que los respaldos no
    dependen de US4.
- **Rationale**: los plazos son de días: una revisión por hora es suficiente. No suma tecnologías
  (Principio II). La unicidad en base de datos es la última barrera, independiente del bloqueo.
- **Alternatives considered**: Celery + Celery Beat (nueva tecnología, más contenedores y
  configuración, sin necesidad real); cron del sistema anfitrión (rompe la reproducibilidad de
  Docker, Principio VII); bloqueo en Redis (Redis no es fuente de verdad y puede no estar
  disponible, Principio VI).

## R8. Notificaciones

- **Decision**: notificaciones dentro del sistema (tabla `Notificacion`, contador de no leídas en
  la interfaz). El envío por correo queda definido como puerto `CanalNotificacion` con un adaptador
  de consola para desarrollo; un adaptador SMTP real queda fuera de esta versión.
- **Núcleo de expedientes** (decisión del 2026-12-12, F4): los casos de uso del núcleo
  notifican por el puerto `CanalNotificacion` (observación registrada y decisión registrada, al
  estudiante; etapa asignada, al responsable cuando la etapa tiene una persona concreta). En F4
  la infraestructura conecta el adaptador de consola; el modelo `Notificacion` y su adaptador
  (T048) se agregan en la fase de integraciones sin cambiar los casos de uso.
- **Rationale**: la especificación solo exige notificaciones en el sistema (supuestos de spec.md).
  El puerto permite sumar el correo sin tocar el dominio (Principio IV).
- **Alternatives considered**: correo desde el inicio (requiere servidor SMTP institucional y
  autorización).

## R9. Almacenamiento de documentos

- **Decision**: el dominio usa un puerto `AlmacenDocumentos` (guardar, abrir, existe, generar
  enlace temporal) y nunca conoce dónde se guardan los archivos. Se configuran dos adaptadores,
  elegidos por variable de entorno:
  - **Sistema de archivos** (`STORAGE_BACKEND=local`): volumen de Docker. Es el predeterminado en
    desarrollo local y sirve también en un despliegue con disco persistente (opción A de R16).
  - **Con más de un servidor** (research R19): `STORAGE_BACKEND=s3` es obligatorio, porque un
    volumen local no se comparte entre equipos. En un solo servidor, las réplicas del backend
    comparten el volumen local.
  - **Servicio de objetos compatible con S3** (`STORAGE_BACKEND=s3`): bucket privado de cualquier
    proveedor compatible (por ejemplo, Cloudflare R2 en la opción B de R16). Se implementa con la
    API de almacenamiento de Django (`STORAGES`) y `django-storages`, que es una librería de
    Python, no un servicio. **MinIO no se incorpora**; solo podría usarse, de forma opcional, para
    probar el adaptador S3 en local.
  Reglas comunes a ambos adaptadores:
  - **Persistencia**: los archivos nunca se guardan dentro del contenedor. El volumen o el bucket
    sobreviven a despliegues y reinicios; la CI verifica que la configuración de producción no
    use almacenamiento efímero.
  - **Acceso**: el bucket o la carpeta no son públicos. La descarga pasa por un endpoint
    autenticado que verifica permisos y registra la consulta en la auditoría; con S3, el endpoint
    responde con una URL firmada de corta duración (60 s) emitida solo tras esa verificación.
  - **Integridad**: se guarda el hash SHA-256 de cada archivo; los documentos no se borran ni se
    sobrescriben (se reemplazan por uno nuevo, data-model.md).
  - **Formatos**: PDF para documentos, JPG/PNG para fotografías; tamaño máximo de 10 MB por archivo
    (configurable).
  - **Respaldos**: copia periódica de los archivos a una ubicación distinta de la principal (otro
    bucket u otro proveedor), junto con el respaldo de PostgreSQL (R16). Un archivo sin el registro
    de la base, o al revés, no sirve: ambos respaldos se toman en la misma ventana y se prueban
    restaurándolos juntos. La copia de documentos es acumulativa y la retención no la elimina
    (R16). La frecuencia y la retención definitivas quedan pendientes de validación
    institucional.
- **Rationale**: permite elegir el almacenamiento del entorno de despliegue sin tocar el dominio
  (Principio IV) y protege los datos personales (Principio III).
- **Alternatives considered**: solo volumen de Docker (no sirve en plataformas sin disco
  persistente); MinIO obligatorio (otro servicio que operar, Principio II); guardar archivos en
  PostgreSQL (crecimiento de la base y respaldos pesados; en planes gratuitos el límite de
  almacenamiento de la base es de alrededor de 1 GB).

## R10. Auditoría (incorporada: Constitución 1.1.0, Principio III; conservación pendiente)

- **Decision**: tabla `RegistroAuditoria` de solo inserción. Una función disparadora (trigger) de
  PostgreSQL, creada en una migración, impide `UPDATE` y `DELETE` sobre ella.
  - **Protección** (decisión del 2026-12-12, al cerrar F2): dos capas. (1) **Privilegios**: las
    réplicas del backend se conectan con un rol de privilegios mínimos (`POSTGRES_APP_USER`), que
    no es superusuario ni propietario y solo tiene `SELECT` e `INSERT` sobre la auditoría (ningún
    privilegio sobre sus particiones ni `TRUNCATE` en ninguna tabla). Sin ser propietario no
    puede desactivar los triggers, cambiar `session_replication_role` ni borrar la tabla. El rol
    propietario (`POSTGRES_USER`) solo lo recibe el servicio `migrador`, que aplica las
    migraciones y los privilegios (`preparar_rol_aplicacion`). (2) **Triggers**: `UPDATE`,
    `DELETE` y `TRUNCATE` fallan en la tabla y en **cada partición** (un trigger de `TRUNCATE`
    en la tabla particionada no protege una partición vaciada directamente), también para el
    propietario. Un superusuario de PostgreSQL siempre puede saltarse ambas capas: su clave
    nunca está en los contenedores de la aplicación.
  - **Particiones anuales**: `auditoria_crear_particion_anual(año)` crea la partición del año con
    su trigger contra `TRUNCATE`. Debe crearse antes de que llegue el primer registro de ese año;
    si la partición por defecto ya tiene filas de ese rango, PostgreSQL no la crea, y nunca se
    mueven ni borran registros para lograrlo. **Decisión del 2026-12-13 (alternativa B)**: el
    `migrador`, con el rol propietario, crea en cada despliegue la partición del año actual y la
    del siguiente (`preparar_particiones_auditoria`, idempotente); si la partición por defecto ya
    tiene registros de un año, lo informa y no la crea. El `programador` no recibe la clave del
    propietario: solo comprueba que existan y avisa si falta alguna (T179). La retención sigue
    pendiente. Se auditan: inicio y
  cierre de sesión, intentos de acceso denegado, cambio de rol activo, toda transición de etapa,
  registro de recepción física, carga y descarga de documentos, registro de observaciones,
  dictámenes, calificaciones y decisiones, y cambios en catálogos, usuarios y roles. Cada registro
  guarda usuario, rol activo, acción (tipo de evento), entidad, identificador, fecha y hora y un
  resumen del cambio.
  - **Qué no se guarda nunca**: contraseñas (ni en texto ni en hash), tokens, identificadores de
    sesión, claves CSRF, direcciones IP, contenido de documentos, texto de observaciones ni datos
    personales del estudiante más allá del identificador interno. El resumen solo lleva nombres de campo, códigos
    y valores no sensibles (por ejemplo, `estado: EN_ESCUELA → EN_COMISION`). Un filtro central lo
    aplica y una prueba lo verifica.
  - **Retención**: **pendiente de validación institucional**. Mientras la universidad no defina el
    plazo, el sistema no elimina registros; esto es un comportamiento provisional y **no** una
    política de conservación indefinida. La tabla se diseña para admitir más adelante un
    archivado por antigüedad sin romper la regla de solo inserción (partición por año).
  - **Referencias que sobreviven a una restauración**: `usuario` y `expediente` se guardan como
    identificadores sin restricción de integridad referencial en la base, para que un registro
    se conserve aunque la entidad a la que apunta no exista en una base restaurada (R16,
    "Conservación de la auditoría al restaurar"). La aplicación sigue validando la referencia al
    insertar.
  - **Direcciones IP** (decisión del 2026-12-11): no se almacenan. La acción se identifica con
    usuario, rol activo, fecha y hora y tipo de evento, lo que basta según el Principio III. Solo
    se incorporarían si una justificación institucional o normativa lo exige, mediante una nueva
    decisión documentada.
- **Rationale**: define qué son las "operaciones relevantes" del Principio III de forma
  verificable (SC-007) y minimiza los datos personales en la auditoría.
- **Alternatives considered**: `django-simple-history` / `django-auditlog` (auditan cambios de
  modelo, no acciones del negocio con rol activo; suman dependencia).

## R11. Uso de Redis (Principio VI)

- **Decision**: Redis se usa como **caché de Django** (`django.core.cache.backends.redis`, con
  soporte de conexión TLS para servicios gestionados como el de la opción B de R16) solo
  para catálogos de consulta frecuente: facultades, escuelas, requisitos por procedimiento,
  parámetros de plazos y días no laborables. TTL de 1 hora; invalidación explícita al modificar el
  catálogo correspondiente. No se guardan expedientes, documentos ni datos personales. Las
  sesiones se guardan en PostgreSQL, no en Redis.
- **Coherencia entre réplicas** (T030): la clave incluye una versión por catálogo guardada en
  PostgreSQL (`catalogos:<catalogo>:v<versión>`, tabla `catalogos_version_cache`). Cada
  lectura consulta primero la versión (una fila por clave primaria) y después Redis. Invalidar
  es asignar a la versión un valor nuevo de una secuencia, en la misma transacción que la
  modificación y después de ella. Así:
  - una lectura que empezó antes de una modificación guarda los datos antiguos bajo la versión
    anterior, que ya nadie lee;
  - la invalidación no se pierde si Redis no responde ni si la réplica se reinicia, y no hay
    invalidaciones pendientes en memoria;
  - si la transacción se revierte, la versión también, y el valor de la secuencia no se
    reutiliza.
  Borrar la clave anterior solo libera memoria; si falla, la elimina el TTL. Los cambios con SQL
  directo se invalidan con `manage.py invalidar_cache_catalogos`.
  El rol de la aplicación (R10) solo tiene SELECT, INSERT y UPDATE sobre
  `catalogos_version_cache` y USAGE sobre su secuencia (`preparar_rol_aplicacion`): no puede
  borrar versiones ni reiniciar la secuencia con `setval`.
- **Rationale**: cumple TTL + invalidación y evita guardar información sensible en caché. Si
  Redis no está disponible, el sistema sigue funcionando leyendo de PostgreSQL.
- **Alternatives considered**: sesiones en Redis (son datos sensibles; contradice el Principio VI
  sin justificación).

## R12. Servicios externos simulados (incorporada: Constitución 1.1.0, Principio IV; la lista de servicios se define aquí)

- **Decision**: se simulan seis sistemas externos, cada uno con su puerto y su adaptador HTTP:
  1. Registro académico (situación del egresado, certificado de estudios, primera matrícula, año
     de culminación, idioma y grado de bachiller otorgado). Es la fuente de verdad del grado de
     bachiller que exige el proyecto de tesis (US3); el módulo `titulacion` no consulta al
     módulo `bachiller`.
  2. Pagos (verificación de recibos por concepto).
  3. Personal docente (condición, categoría y antigüedad, para validar asesores y jurados). Es la
     fuente de verdad de la elegibilidad: esos datos no se mantienen como maestros locales; cada
     consulta se guarda como constancia en el proyecto o en el miembro del jurado
     (data-model.md, Docente).
  4. Registro nacional de grados (consulta de inscripción del bachiller, requisito g del Art. 73).
  5. Verificación de originalidad (resultado y constancia).
  6. Repositorio institucional (registro y URL de la tesis).
  Los servicios simulados son un módulo `mock_servicios` del mismo código, que se ejecuta como
  **contenedor separado** con datos ficticios. Los adaptadores se comunican con él por HTTP.
  **Integrar un sistema real no consiste en cambiar la URL.** El contrato simulado es una
  suposición razonable, no el contrato del sistema institucional, que todavía no se conoce. Cada
  integración real requerirá su propio adaptador, que implemente según el contrato institucional:
  - la correspondencia de datos entre el formato del sistema externo y el modelo del puerto
    (códigos, nombres de campos, estados, fechas);
  - el mecanismo de autenticación que exija la institución (credenciales, certificados, VPN u
    otro);
  - el manejo de sus errores, tiempos de espera, reintentos y límites de uso;
  - sus propias pruebas de contrato contra el entorno de pruebas institucional.
  La dirección, el puerto de red, el protocolo y el formato del sistema real pueden ser distintos
  de los del servicio simulado. Lo que se mantiene **desacoplado es el dominio de negocio**:
  depende solo del puerto (la interfaz interna de la arquitectura hexagonal, no un puerto de red)
  que implementa cada adaptador, y no de los detalles técnicos del sistema externo. Si el sistema
  real no puede proporcionar un dato que el puerto exige, el puerto se revisa mediante una
  decisión documentada.
- **Rationale**: la comunicación HTTP real demuestra la interoperabilidad (Principio IV) y aísla
  el dominio de cada integración. Reutilizar el mismo código evita otro proyecto.
- **Alternatives considered**: simular en memoria dentro del backend (no demuestra
  interoperabilidad); un proyecto separado con otra tecnología (más mantenimiento).

## R13. Calidad, pruebas y CI (incorporada: Constitución 1.1.0, Principio V; los porcentajes se definen aquí)

- **Decision**:
  - Backend: `pytest` + `pytest-django`; `ruff` (estilo y errores); `mypy` en `dominio/` y
    `aplicacion/`.
  - Frontend: `Vitest` + Testing Library; `ESLint`; `tsc --noEmit`.
  - **Pruebas obligatorias** (Principio V), sin excepción y como condición para integrar:
    - pruebas unitarias de cada regla de negocio derivada del reglamento: transiciones de estado,
      permisos por rol y ámbito, rondas de observaciones, cálculo de días hábiles, nota final y
      resultado, idempotencia de `revisar_plazos` y que esta tarea no cambia ningún estado;
    - pruebas de integración de cada caso de uso con la API y la base de datos;
    - pruebas de cada adaptador de integración contra el servicio simulado, incluidos los casos
      de error y de servicio no disponible.
  - **Sin TDD obligatorio** (decisión del 2026-12-11): no se exige escribir las pruebas antes
    del código ni comprobar que fallen primero. Las pruebas obligatorias deben estar terminadas
    antes de cerrar cada historia y antes de integrar sus cambios a la rama principal.
  - **Cobertura como objetivo, no como requisito**: se apunta a 90 % en `dominio/`, 80 % global en
    el backend y 70 % en el frontend. Estos porcentajes se revisan tras las primeras historias,
    según su viabilidad para un solo desarrollador. Al principio la CI informa la cobertura sin
    bloquear; un umbral bloqueante se activa solo cuando se confirme que es viable. Bajar un
    porcentaje nunca exime de las pruebas obligatorias anteriores.
  - Pruebas de contrato: el esquema OpenAPI generado por la API se compara con
    `contracts/api-sistema.yaml`.
  - GitHub Actions: en cada pull request ejecuta lint, tipos, pruebas con servicios PostgreSQL y
    Redis, verificación de migraciones pendientes y construcción de imágenes Docker. La rama
    principal exige que el flujo pase antes de integrar.
- **Rationale**: son las herramientas estándar de cada ecosistema y hacen verificable el
  Principio V.
- **Alternatives considered**: Jest (más lento y con más configuración que Vitest sobre Vite);
  pruebas de extremo a extremo con navegador (Playwright): valiosas, pero quedan para una versión
  posterior por el tamaño del equipo.

## R14. Frontend

- **Decision**: React Router (rutas), TanStack Query (datos del servidor y caché del cliente),
  React Hook Form + Zod (formularios y validación con mensajes claros, FR-032), CSS Modules con
  diseño adaptable (mobile first). Tipos de la API generados desde el contrato OpenAPI con
  `openapi-typescript`.
- **Rationale**: son librerías del ecosistema React, no tecnologías nuevas de plataforma; cada una
  evita código propio frágil. Generar los tipos desde el contrato mantiene alineados frontend y
  backend.
- **Alternatives considered**: Redux (innecesario: el estado es casi todo del servidor); un
  framework de componentes completo (Material UI): pesado; queda abierto si se necesita
  accesibilidad avanzada.

## R15. Documentación de la API

- **Decision**: `drf-spectacular` genera el esquema OpenAPI 3 de la API; se publica en
  `/api/docs/` solo en desarrollo.
- **Rationale**: permite la prueba de contrato (R13) y la generación de tipos (R14).
- **Alternatives considered**: escribir el esquema a mano (se desincroniza).

## R16. Entornos y despliegue público de demostración (incorporada: Constitución 1.1.0, Principio VII; producción y respaldos pendientes)

**Alcance de esta decisión.** Se trata de un despliegue **público de demostración** con datos
ficticios (Principio X), no del entorno de producción institucional, que sigue sin definirse. Los
planes gratuitos **no son permanentes**: sus proveedores cambian límites y condiciones sin
garantía y sin acuerdo de nivel de servicio. Este despliegue **no ofrece disponibilidad
empresarial** ni sirve para datos reales. Los límites citados son los publicados a diciembre de
2026, y deben volver a comprobarse en la página oficial de cada proveedor al momento de desplegar.

**Decisión adoptada**: la **opción A** es la arquitectura objetivo de la demostración pública.
La opción B queda documentada solo como alternativa de contingencia, por si la opción A no
estuviera disponible (por ejemplo, sin capacidad gratuita en la región o si se rechaza el
registro); no es la opción principal ni se planifica su implementación.

Desarrollo y pruebas locales siguen con Docker Compose (`docker-compose.yml`, `.env` no
versionado, `.env.example` versionado). GitHub Actions construye las imágenes y ejecuta las
pruebas en ambos casos.

### Opción A (seleccionada): una máquina virtual gratuita con Docker Compose

- **Componentes**: una VM del nivel "Always Free" de un proveedor de nube (por ejemplo, Oracle
  Cloud: VM Arm con 2 OCPU y 12 GB de memoria, y hasta 200 GB de almacenamiento en bloque, según
  lo publicado en 2026). En ella corre el **mismo `docker-compose.yml`** que en local: proxy
  inverso, frontend (archivos estáticos compilados), backend, `programador`, `mock-servicios`,
  PostgreSQL y Redis.
- **Almacenamiento persistente**: volumen en bloque montado para PostgreSQL y para los documentos
  (`STORAGE_BACKEND=local`, R9). Sobrevive a reinicios y despliegues.
- **Respaldos** (obligatorios, Principio VII): `pg_dump` y copia de los documentos hacia un bucket
  S3 compatible de otro proveedor (por ejemplo, Cloudflare R2: 10 GB de almacenamiento al mes sin
  costo de salida, según su página de precios), con restauración probada. Para poner en marcha la
  demostración se usan **valores provisionales** (un respaldo diario, conservando los 7 últimos);
  la frecuencia y la retención están pendientes de validación (Constitución 1.1.0, pendiente 3).
  - **Mecanismo de ejecución periódica**: el mismo servicio `programador` de Compose (R7) ejecuta
    el comando de gestión `respaldar` con la frecuencia de `RESPALDO_FRECUENCIA`. Así el
    respaldo se reconstruye con el mismo `docker-compose.yml` en cualquier VM, sin depender del
    cron del anfitrión (Principio VII). Cada ejecución toma su propio bloqueo consultivo de
    PostgreSQL y queda en `EjecucionTarea` (tarea `RESPALDAR`); el administrador ve la última
    ejecución exitosa y una advertencia si supera el umbral configurado.
  - **Qué hace**: en la misma ventana, `pg_dump` de la base y copia al bucket externo de los
    documentos que aún no estén allí. El destino se abstrae con un puerto `DestinoRespaldo`, con
    un adaptador S3 compatible y otro de sistema de archivos para las pruebas.
  - **Todos los documentos siguen siendo restaurables aunque se aplique retención**: los
    documentos nunca se borran ni se sobrescriben (R9), así que la copia de documentos en el
    destino es **acumulativa**: cada archivo se guarda una vez, identificado por su SHA-256, y
    la retención **nunca** lo elimina. `RESPALDO_RETENCION` solo elimina volcados antiguos de la
    base. Cada respaldo incluye un **manifiesto** con el SHA-256 de todos los documentos que
    referencia la base en ese momento, y solo se marca EXITOSA si todos ellos están en el
    destino. Así, cualquier respaldo retenido se puede restaurar completo. Esta regla no fija
    ninguna frecuencia ni retención: ambas siguen siendo valores provisionales.
  - **Acceso del `programador`**: el servicio monta el mismo volumen persistente de documentos
    que el backend, **solo lectura**, porque solo respalda; recibe por variables de entorno las
    credenciales de la base y del bucket.
  - **Contenedor de restauración de un solo uso** (decisión del 2026-12-11): el servicio
    `restaurador` de `docker-compose.yml` usa la misma imagen del backend, monta el volumen de
    documentos con **lectura y escritura** y pertenece al perfil de Compose `restauracion`, de
    modo que `docker compose up` no lo inicia. Se ejecuta solo a mano con `docker compose
    --profile restauracion run --rm restaurador python manage.py restaurar ...`, después de
    detener `backend` y `programador`. Recibe por variables de entorno las credenciales del
    bucket y una credencial de mantenimiento de la base con permiso para crear y renombrar
    bases. No se agrega ninguna herramienta: los perfiles son parte de Docker Compose.
  - **`restaurar` protegido contra sobrescrituras accidentales**: por defecto se niega si la
    base de destino tiene datos. Solo sobrescribe una base con datos si recibe la opción
    `--confirmar-sobrescritura=<nombre exacto de la base>`. Antes de restaurar comprueba el
    manifiesto (todos los documentos presentes y con el SHA-256 correcto). Los documentos se
    restauran de forma **aditiva**: se copian los que faltan en el volumen y nunca se borra ni se
    sobrescribe un archivo existente; si un archivo existente tiene otro SHA-256, la restauración
    se detiene. Cada ejecución se registra: en `EjecucionTarea` (tarea `RESTAURAR`) de la base
    resultante, en la salida del comando y en el registro del destino de respaldos, incluido el
    respaldo usado, si fue con sobrescritura confirmada y el resultado de la conciliación de la
    auditoría.
  - **Conservación de la auditoría al restaurar** (decisión del 2026-12-11; Constitución,
    Principio III). Sobrescribir una base no debe eliminar ni modificar ningún registro de
    auditoría. El procedimiento es:
    1. **Condiciones previas**: `restaurar` toma su bloqueo consultivo y se niega si hay otras
       conexiones abiertas a la base de destino (`backend` y `programador` deben estar
       detenidos), para que no se escriba auditoría durante la restauración.
    2. **Conservación**: exporta **todos** los registros de `RegistroAuditoria` de la base actual,
       con sus identificadores, fechas y contenido, a un archivo de auditoría conservada con su
       SHA-256 y el SHA-256 de cada registro. Lo sube al destino de respaldos y lo vuelve a leer
       para comprobar los hashes; además guarda una copia en el volumen de trabajo del
       contenedor. Si no puede escribirlo y comprobarlo, se detiene **antes de tocar la base**.
    3. **Restauración aparte**: restaura el respaldo en una **base nueva de trabajo**, nunca
       sobre la base actual.
    4. **Reincorporación**: en la base de trabajo inserta, con su mismo identificador, fecha y
       contenido, cada registro conservado que no esté en el respaldo. Solo usa inserciones, que
       el trigger de solo inserción admite. Las referencias a usuarios o expedientes que no
       existen en el respaldo se conservan tal cual (R10) y se informan como referencias sin
       entidad.
    5. **Conciliación e integridad**: cada registro conservado debe estar en la base de trabajo
       con el mismo hash; cada registro del respaldo que también estaba en la base actual debe ser
       idéntico (si difiere, se considera alteración del historial y se detiene); el número y el
       resumen de la auditoría del respaldo deben coincidir con los del manifiesto. El resultado
       (registros del respaldo, reincorporados y referencias sin entidad) se registra.
    6. **Cambio de base**: solo si todo lo anterior se cumple, renombra la base actual como base
       previa con la fecha y pone la base de trabajo en su lugar. `restaurar` **no elimina** la
       base previa; queda disponible para el operador. Luego registra `EjecucionTarea` (RESTAURAR)
       y un registro de auditoría de la restauración en la base nueva.
    7. **Fallo seguro**: si falla cualquier paso antes del cambio de base, la base actual queda
       intacta, la base de trabajo se descarta y la ejecución se registra como FALLIDA en la
       salida del comando, en el registro del destino y en la base actual. Los documentos ya
       copiados no se revierten, porque la copia es aditiva y no reemplaza nada.
    El manifiesto de cada respaldo incluye, además de los documentos, el número de registros de
    auditoría, la fecha del último y un hash de sus identificadores, para la comprobación del
    paso 5. Restaurar sobre una base vacía no tiene auditoría que conservar: se omiten los pasos
    2 y 4. Qué se considera "base con datos" sigue sin definir (hallazgo M-c).
  - **Pruebas de los adaptadores S3** (Principio V): los adaptadores S3 de `AlmacenDocumentos`
    y de `DestinoRespaldo` se prueban de forma automatizada, incluidos los errores y el servicio
    no disponible, con el cliente S3 simulado `botocore.stub.Stubber`, que forma parte de
    `botocore` (dependencia de `boto3`). No se incorpora MinIO ni otra herramienta.
  - **Proxy inverso y servidor de la aplicación** (decisión del 2026-12-12, tomada al iniciar la
    fase Setup): el proxy inverso es **Nginx**, que además sirve los archivos estáticos
    compilados del frontend, y Django se ejecuta con **Gunicorn** (servidor WSGI). Son
    herramientas de despliegue dentro de Docker, no tecnologías de aplicación: no sustituyen
    ninguna del Principio II. Se descartó Caddy porque la combinación Nginx + Gunicorn es la más
    documentada con Docker y Django.
  - **Herramientas y justificación** (Principio II): `pg_dump` y `pg_restore` son las
    herramientas cliente oficiales de PostgreSQL, que ya es parte del stack; se instala el
    paquete cliente en la imagen del backend. La subida al bucket usa `boto3`, que ya está en el
    proyecto como dependencia de `django-storages` (R9). No se incorpora ninguna tecnología ni
    servicio nuevo (se descartan `rclone`, la CLI de AWS y servicios de respaldo gestionados,
    porque añadirían una herramienta más sin necesidad).
- **Tareas periódicas**: el servicio `programador` de Compose (R7), sin cambios.
- **Escalamiento horizontal**: el backend puede ejecutarse con varias réplicas en la misma VM
  detrás de Nginx; reglas, verificación y limitaciones en R19.
- **Sesión, cookies y CSRF**: el proxy inverso sirve el frontend en `/` y la API en `/api/` bajo
  **el mismo origen**, así que la cookie de sesión es de primera parte y funciona con
  `SameSite=Lax`. Se requiere HTTPS (certificado gratuito de Let's Encrypt gestionado por el
  proxy) y un nombre de dominio, que puede ser un subdominio gratuito de DNS dinámico.
- **Ventajas**: es idéntico al entorno local (Principio VII); no hay arranques en frío; Redis y
  PostgreSQL no tienen límites de comandos ni caducidad; un solo proveedor que operar.
- **Riesgos** (se mantienen documentados y se aceptan para una demostración):
  1. **Disponibilidad regional**: la capacidad Arm gratuita puede no estar disponible en la
     región elegida, y no hay garantía de conseguirla.
  2. **Tarjeta**: el proveedor puede solicitar una tarjeta de crédito o débito para verificar la
     cuenta, aunque no cobre por los recursos gratuitos.
  3. **Recuperación de instancias**: el proveedor puede recuperar las instancias que considere
     inactivas (uso de CPU, red y, en Arm, memoria por debajo del 20 % durante 7 días), lo que es
     probable en una demo con poco uso. También redujo el tamaño de la VM gratuita en 2026 y
     puede volver a cambiar las condiciones.
  4. **Sin SLA**: no hay acuerdo de nivel de servicio ni disponibilidad garantizada; la
     demostración puede estar caída sin aviso.
  5. **Operación**: el desarrollador asume las actualizaciones de seguridad del sistema
     operativo.
  **Mitigación**: respaldos externos obligatorios (no opcionales) y restauración probada, de modo
  que la demostración pueda reconstruirse en otra VM con el mismo `docker-compose.yml`; si la
  opción A dejara de estar disponible, se recurre a la opción B.

### Opción B (alternativa de contingencia, no principal): servicios gestionados con planes gratuitos

| Componente | Servicio de ejemplo | Límite publicado relevante |
|------------|--------------------|-----------------------------|
| Frontend | Hosting estático (Cloudflare Pages, Vercel o Netlify) con reescritura de `/api/*` hacia el backend | — |
| Backend y `mock-servicios` | Servicio web gratuito de Render (contenedor Docker) | Se suspende tras 15 min sin tráfico; arranque de alrededor de 1 min; 750 h de instancia al mes por espacio de trabajo; sin disco persistente |
| PostgreSQL | Neon, plan gratuito | 1 GB de almacenamiento por proyecto; 100 horas de cómputo al mes; se suspende tras 5 min sin actividad |
| Redis | Upstash, plan gratuito | 256 MB; 500 000 comandos al mes; conexión con TLS |
| Documentos | Cloudflare R2 (`STORAGE_BACKEND=s3`) | 10 GB de almacenamiento al mes; sin costo de salida |

- **No usar** el PostgreSQL gratuito de Render: caduca a los 30 días y luego se elimina con sus
  datos.
- **Tareas periódicas**: Render no ofrece tareas programadas gratuitas. Un flujo programado de
  GitHub Actions llama cada hora a un endpoint interno protegido con un token secreto
  (`POST /api/v1/interno/revisar-plazos`), que ejecuta el mismo caso de uso de R7 con el mismo
  bloqueo y registro. Ese endpoint **no forma parte del contrato actual**
  (contracts/api-sistema.yaml), porque la opción A no lo necesita; se añadiría solo si se activa
  esta alternativa. Los flujos programados de GitHub pueden retrasarse y se desactivan tras 60
  días sin actividad en el repositorio; el registro de última ejecución (R7) lo hace visible.
- **Respaldos**: `pg_dump` desde ese mismo flujo de GitHub Actions hacia un bucket separado; el
  plan gratuito de la base no garantiza respaldos.
- **Sesión, cookies y CSRF**: `vercel.app`, `onrender.com`, `netlify.app` y `pages.dev` están en la
  Public Suffix List, así que el frontend y el backend en sus subdominios por defecto son **sitios
  distintos** y la cookie de sesión sería de terceros (los navegadores pueden bloquearla). Hay dos
  soluciones compatibles con R3, y se debe usar una de ellas:
  1. **Reescritura en el hosting del frontend** (preferida): el navegador solo habla con el
     dominio del frontend, que reenvía `/api/*` al backend. La cookie queda de primera parte con
     `SameSite=Lax`.
  2. **Dominio propio** con subdominios (`app.ejemplo.pe`, `api.ejemplo.pe`): son el mismo sitio y
     también funciona `SameSite=Lax`.
  No se usará `SameSite=None` con dominios distintos.
- **Ventajas**: sin servidores que mantener ni actualizaciones de sistema operativo.
- **Riesgos**: cinco proveedores con límites distintos; arranques en frío de alrededor de un
  minuto en backend y base de datos, que afectan a SC-002 en la demostración; el presupuesto de
  comandos de Redis obliga a usar la caché con moderación (con TTL de 1 h y pocos catálogos, el
  uso estimado es bajo); la configuración local y la de despliegue difieren más.

### Configuración común de Django detrás de un proxy (ambas opciones)

- `SESSION_COOKIE_SECURE = True`, `CSRF_COOKIE_SECURE = True`, `SESSION_COOKIE_HTTPONLY = True`,
  `SESSION_COOKIE_SAMESITE = "Lax"`.
- `SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")`, para que Django reconozca
  HTTPS terminado en el proxy; `USE_X_FORWARDED_HOST = True` solo si el proxy reescribe el host.
- `ALLOWED_HOSTS` y `CSRF_TRUSTED_ORIGINS` con el origen público exacto (esquema + dominio). En la
  opción B, el origen confiable es el dominio del frontend, porque es el que ve el navegador.
- El frontend lee el token CSRF de la cookie `csrftoken` y lo envía en la cabecera `X-CSRFToken`
  en toda solicitud que no sea GET.
- El proxy debe reenviar las cabeceras `Cookie`, `Set-Cookie`, `X-CSRFToken`, `Origin` y
  `Referer` sin modificarlas.
- Una prueba de integración verifica el inicio de sesión y una solicitud POST con CSRF detrás de un
  proxy configurado igual que en el despliegue.

- **Rationale**: se selecciona la opción A porque mantiene un solo `docker-compose.yml` para todos
  los entornos (Principio VII), evita cookies de terceros por diseño, no tiene arranques en frío
  y depende de un solo proveedor, con el costo de operar una VM. La opción B evita operar
  servidores, pero suma cinco proveedores, arranques en frío y límites de uso, por eso queda solo
  como contingencia. En ambas se cumplen la
  persistencia de datos y archivos y los respaldos externos.
- **Alternatives considered**: PaaS sin plan gratuito o con solo crédito de prueba (no cumple el
  requisito); PostgreSQL gratuito de Render (caduca a los 30 días); cookies `SameSite=None` entre
  dominios distintos (frágil frente al bloqueo de cookies de terceros).
- **Pendiente**: el entorno de producción institucional, que depende de la universidad.

## R18. Alcance: procedimientos y subprocesos

- **Decision**: el sistema gestiona **dos procedimientos institucionales**:
  1. **Grado académico de bachiller** (Art. 8–12).
  2. **Título profesional mediante tesis** (Art. 13–48 y 73–75).
  El proyecto de tesis, su revisión, la ejecución, el informe final, la sustentación y el trámite
  final de titulación son **etapas o subprocesos** del procedimiento de título profesional, no
  procedimientos separados. Internamente, cada subproceso puede tener su propia máquina de estados
  (data-model.md §5) para mantener las reglas legibles y probables, pero todos pertenecen al mismo
  procedimiento y el estudiante los ve como un solo trámite de titulación con sus fases.
- **Rationale**: refleja la estructura del reglamento y de la descripción de la funcionalidad; el
  Trabajo de Suficiencia Profesional queda fuera de alcance (FR-001).
- **Alternatives considered**: tratar tesis y título como procedimientos independientes (no
  coincide con el reglamento ni con lo que ve el estudiante).
- **Modelo resultante** (data-model.md §3–§5, contracts/api-sistema.yaml):
  - `procedimiento` tiene solo dos valores: `BACHILLER` y `TITULACION_TESIS`.
  - Un expediente de titulación cubre todo el procedimiento; no se crean expedientes separados
    para la tesis y el título. Su estado general indica la fase (proyecto, ejecución,
    sustentación, trámite de título).
  - La entidad `Subproceso` guarda el estado de cada máquina interna y las etapas pertenecen a
    un subproceso. Es una división administrativa general del expediente y pertenece al núcleo
    `expedientes` (decisión del 2026-12-11, R2). Sus tipos los inscribe cada procedimiento; en
    TITULACION_TESIS son `PROYECTO`, `EJECUCION`, `SUSTENTACION` y `TRAMITE_TITULO`, y el orden
    de apertura es una regla de `titulacion`.
  - En una tesis de dos integrantes, el trámite de título se abre como un subproceso por
    integrante dentro del mismo expediente. Es un **modelo provisional**: coincide con el texto
    del Art. 73 ("el(la) interesado(a)" presenta "un expediente en físico"; requisitos mayormente
    personales) y con el Art. 75 (título y diploma por titular), pero el reglamento no regula la
    presentación conjunta de una tesis grupal y el procedimiento administrativo de la UNSCH no
    está en el repositorio (spec, aspecto 16).
  - Tras un segundo desaprobado (Art. 45) se registra la regla académica (nuevo proyecto y nueva
    tesis), pero el sistema no cierra el expediente ni crea uno nuevo: el tratamiento
    administrativo queda pendiente de validación (spec, aspecto 15).
  - En la API, las rutas propias de la titulación cuelgan de `/titulacion/...` y la bandeja puede
    filtrar por `subproceso`.

## R17. Accesibilidad (incorporada: Constitución 1.1.0, Principio IX)

- **Decision**: como meta verificable se toma WCAG 2.1 nivel AA para las pantallas principales
  (contraste, navegación con teclado, etiquetas de formularios, mensajes de error asociados al
  campo), verificado con la extensión de linter `eslint-plugin-jsx-a11y` y revisión manual.
- **Rationale**: el Principio IX menciona accesibilidad sin un criterio; WCAG 2.1 AA es la
  referencia más usada en el sector público.
- **Alternatives considered**: sin criterio (no es verificable).

## R19. Escalamiento horizontal del monolito modular (decisión del 2026-12-12; spec FR-033, SC-009)

**Contexto.** El docente pidió considerar el escalamiento horizontal. Se conserva el monolito
modular (Principio I): no se divide en microservicios. Escalar horizontalmente significa
ejecutar **varias réplicas idénticas del mismo backend** detrás del proxy, compartiendo
PostgreSQL, Redis y el almacenamiento de documentos.

- **Decision**:
  1. **Alcance**: se demuestra en **un solo servidor** con Docker Compose
     (`docker compose up --scale backend=N`, o `BACKEND_REPLICAS=N`). El paso a varios servidores
     solo se documenta (ver "Evolución"); no se implementa en esta fase.
  2. **Réplicas sin estado propio**: ninguna réplica guarda en su memoria ni en su disco algo que
     otra necesite.
     - Las sesiones y el rol activo se guardan en PostgreSQL (`SESSION_ENGINE` de base de datos,
       declarado explícitamente; R3). Todas las réplicas comparten `SECRET_KEY`.
     - Los documentos se guardan en el almacenamiento compartido (R9): el volumen `documentos`
       en un solo servidor.
     - Redis solo guarda la caché de catálogos (R11).
     - La fecha fijada de desarrollo (`fijar_fecha`) se guarda en la base de datos, no en un
       archivo ni en memoria, para que todas las réplicas y el `programador` usen la misma.
     - No hay caché en memoria de proceso para datos de negocio. El registro de extensiones de
       R2 se construye igual en cada réplica al arrancar, porque es código.
  3. **Reparto de carga en Nginx** (R16):
     - **Lista de réplicas**: un bloque `upstream` con memoria compartida (`zone`),
       `server backend:8000 resolve` y `resolver 127.0.0.11 valid=10s`, el DNS interno de
       Docker. Así Nginx descubre las réplicas que se agregan o se quitan sin reiniciarse.
       Nginx 1.28 lo admite sin módulos adicionales.
     - **Reparto**: rotación (`round-robin`, el valor por defecto). No se fija al usuario en una
       réplica: con sesiones en la base no hace falta.
     - **Réplicas caídas**: se usa detección pasiva (`max_fails` y `fail_timeout`). Una réplica
       que no responde deja de recibir tráfico por un tiempo.
     - **Reintentos conservadores**: `proxy_next_upstream error timeout http_502 http_503` con
       `proxy_next_upstream_tries 2`. Nginx no reintenta un `POST`, `PUT` o `PATCH` que ya llegó
       a una réplica (no se usa `non_idempotent`), para no registrar dos veces una decisión. Solo
       los reintenta si la conexión falló antes de enviarlos.
     - **Registro del proxy**: el formato `sin_ip` (R10) puede incluir la dirección interna de
       la réplica que atendió (`$upstream_addr`), para verificar el reparto. Nunca incluye la IP
       del cliente.
  4. **Concurrencia en transiciones y decisiones**:
     - **Bloqueo de fila**: todo caso de uso que cambie el estado de un expediente o de un
       subproceso se ejecuta en una transacción. Antes de leer el estado bloquea la fila con
       `SELECT … FOR UPDATE`, siempre primero el `Expediente` y después el `Subproceso`. El orden
       fijo evita interbloqueos.
       - **Casos de uso afectados**: transiciones, decisiones, observaciones, envío, recepción
         física, apertura y conclusión de subprocesos, la carga de un requisito (que reemplaza la
         versión anterior) y los casos de uso de cada procedimiento, incluidos los efectos
         posteriores a una transición (R2), que corren en la misma transacción.
       - **Segunda solicitud simultánea**: espera a la primera y vuelve a validar sobre el
         estado ya actualizado. Si la transición ya no está permitida, responde 409
         `TRANSICION_NO_PERMITIDA`.
     - **Límite de espera**: lo fija `DB_LOCK_TIMEOUT` (`lock_timeout` de PostgreSQL, 5 s por
       defecto). Si se supera, la API responde 409 `EXPEDIENTE_OCUPADO`, no guarda nada y el
       usuario puede reintentar.
     - **El dominio no conoce el bloqueo**: el puerto del repositorio ofrece "obtener para
       modificar", y el adaptador del ORM usa `select_for_update()` (R2).
     - **Restricciones de integridad, la última barrera** aunque falle el bloqueo:
       - unicidad de `Expediente.codigo`, de `ContadorExpediente (procedimiento, anio)` y de
         `RecepcionFisica (numero_expediente_oficial, anio)`, con `anio` guardado en la hora
         de Lima;
       - `Decision (etapa, tipo, documento)` único: el doble envío de la misma decisión no se
         registra dos veces; un mismo documento sí puede respaldar decisiones de etapas o
         subprocesos distintos, porque eso depende de aspectos normativos pendientes;
       - `SolicitudCambio.decision` único;
       - las unicidades parciales de `Subproceso` ya definidas;
       - las de `Calificacion`, `AlertaPlazo` y `Notificacion` (data-model §3, §4, §6).
     No se agrega ninguna restricción que dependa de una regla normativa no validada; por
     ejemplo, no se limita cuántos expedientes en curso puede tener un estudiante.
  5. **Numeración de expedientes** (`BAC-AAAA-NNNNNN`, `TIT-AAAA-NNNNNN`):
     - **Tabla contador**: `ContadorExpediente (procedimiento, anio, ultimo)`, con una fila por
       procedimiento y año.
     - **Asignación**: por el puerto `GeneradorCodigoExpediente` de `expedientes`, al crear el
       expediente y en la misma transacción:
       1. inserta la fila del año si no existe (`INSERT … ON CONFLICT DO NOTHING`);
       2. la bloquea con `SELECT … FOR UPDATE`;
       3. incrementa `ultimo` y compone el código.
     - **Garantías**: dos solicitudes simultáneas nunca obtienen el mismo número. Si la
       transacción se deshace, el número no se consume.
     - **Año**: lo da el puerto `Reloj` (America/Lima). La numeración reinicia en `000001` cada
       año y para cada procedimiento.
     - **Respaldo**: la unicidad de `Expediente.codigo` en la base sigue como última barrera.
  6. **Comprobaciones de salud** (`contracts/api-sistema.yaml`):
     - **`GET /api/v1/salud`**: preparación para recibir solicitudes. Comprueba PostgreSQL con
       una consulta mínima y responde 200 `LISTO` o 503 `NO_LISTO`. Redis no se comprueba,
       porque el sistema funciona sin él (R11).
     - **`GET /api/v1/salud/proceso`**: disponibilidad del proceso. Responde 200 si Gunicorn
       atiende, sin consultar dependencias.
     - **Acceso**: ninguna exige sesión ni se audita.
     - **Datos expuestos**: ninguna devuelve versiones, nombres de servidores, réplicas,
       mensajes de error ni datos de la base.
     - **Uso**: el `healthcheck` del servicio `backend` en Compose consulta `/salud` con Python
       (`urllib.request`), porque la imagen no incluye `curl` ni `wget`. En un
       orquestador, `/salud/proceso` sería la sonda de vida y `/salud` la de preparación.
  7. **Conexiones a PostgreSQL**:
     - **Conexiones persistentes**: `CONN_MAX_AGE` (`DB_CONN_MAX_AGE`, 60 s por defecto; 0 en
       pruebas) y `CONN_HEALTH_CHECKS = True`, configurables por variables de entorno. No se
       incorpora PgBouncer.
     - **Gunicorn**: procesos síncronos, cada uno con una conexión. `mock-servicios` usa la misma
       imagen con `MOCK_SERVICIOS_WORKERS` procesos (2 por defecto). `GUNICORN_WORKERS` (3 por
       defecto) y `GUNICORN_TIMEOUT` se leen de variables de entorno en
       `backend/config/gunicorn.conf.py`.
     - **Presupuesto de conexiones** (debe cumplirse):
       `BACKEND_REPLICAS × GUNICORN_WORKERS + MOCK_SERVICIOS_WORKERS + 2 (programador) + 5 (mantenimiento) ≤ POSTGRES_MAX_CONNECTIONS − 3 (reservadas al superusuario)`.
       - **Ejemplo**: 3 × 3 + 2 + 2 + 5 = 18, frente a 97 disponibles con el valor por defecto
         de 100.
       - **Programador**: 2 conexiones como máximo, porque su bucle ejecuta las tareas una tras
         otra (R7) y la que más usa es `respaldar` (Django y `pg_dump`).
       - **Restaurador**: no suma, porque solo se ejecuta con el resto detenido (R16).
     - **Verificación**: un chequeo del sistema de Django (`manage.py check`) advierte si
       `BACKEND_REPLICAS × GUNICORN_WORKERS` y las reservas superan el presupuesto. La prueba de
       escalamiento mide `pg_stat_activity` con carga.
     - **Valor en Compose**: `POSTGRES_MAX_CONNECTIONS` se pasa a PostgreSQL como
       `-c max_connections`.
  8. **Migraciones**: se ejecutan **una sola vez**, como paso independiente y antes de iniciar
     o escalar las réplicas (`docker compose run --rm migrador`, que además aplica los
     privilegios del rol de la aplicación; R10). Una réplica nunca arranca antes de ese paso:
     Gunicorn (`on_starting`) comprueba, sin migrar, que la conexión usa el rol de la aplicación y
     que no hay migraciones pendientes, y si no termina. La integración continua ejecuta la misma
     secuencia sobre una base vacía. Nunca
     se ejecutan al arrancar el contenedor: la imagen solo inicia Gunicorn. Así se evita que
     varias réplicas migren a la vez. Una migración que no sea compatible con la versión
     anterior exige detener las réplicas antes de aplicarla.
  9. **Tareas periódicas**: el `programador` tiene **una sola réplica** y nunca se escala. Las
     réplicas de `backend` no ejecutan tareas. Aun así, el bloqueo consultivo y las unicidades
     de R7 impiden duplicar `revisar_plazos` si se ejecutara desde varias réplicas o desde dos
     `programador`. La limpieza de sesiones caducadas (`clearsessions`, nativo de Django) se
     inscribe en el `programador` una vez al día. Es idempotente y no se registra en
     `EjecucionTarea`.
  10. **Documentos con varios servidores**: en un servidor basta el volumen compartido
      `documentos` (`STORAGE_BACKEND=local`). Si se despliega en **más de un servidor**,
      `STORAGE_BACKEND=s3` es **obligatorio** (R9): un volumen local no se comparte entre
      equipos.
  11. **Apagado ordenado**: al detener una réplica, Gunicorn termina las solicitudes en curso
      (`graceful_timeout`), y Compose espera con `stop_grace_period`. Las demás réplicas siguen
      atendiendo.

- **Verificación** (prueba de escalamiento con Compose y 3 réplicas):
  - una sesión autenticada y su rol activo se mantienen al pasar a réplicas que no atendieron
    el inicio de sesión;
  - un documento cargado a través de una réplica se descarga desde otra con el mismo SHA-256;
  - la caída de una réplica no interrumpe el servicio mientras queden otras;
  - las migraciones se ejecutan una sola vez, aparte del arranque;
  - `revisar_plazos` ejecutado a la vez desde dos réplicas no duplica alertas ni
    notificaciones;
  - las conexiones abiertas a PostgreSQL no superan el presupuesto.

- **Limitaciones de escalar en una sola VM** (opción A de R16: 2 OCPU y 12 GB de memoria
  publicados en 2026):
  - **CPU**: las réplicas comparten los mismos 2 núcleos. Más réplicas que núcleos no aumentan
    el rendimiento; solo reparten el tiempo de CPU. Escalar da sobre todo **tolerancia a la caída
    de un proceso** y demuestra el diseño, no más capacidad que subir `GUNICORN_WORKERS`.
  - **Memoria**: cada proceso de Gunicorn ocupa del orden de 100–150 MB (a medir en la prueba).
    Con PostgreSQL, Redis, Nginx, `mock-servicios` y `programador` en la misma VM, la memoria
    limita el total de procesos.
  - **Conexiones a PostgreSQL**: crecen con réplicas × procesos y comparten el límite
    `max_connections`; superarlo produce errores de conexión, no lentitud.
  - **Puntos únicos de fallo**: la VM, PostgreSQL, Redis (si se cae, el sistema lee de
    PostgreSQL), Nginx y el volumen de documentos. Si cae la VM, cae todo.
  - **Bloqueos consultivos**: son de sesión de PostgreSQL. Con PgBouncer en modo transacción
    habría que revisarlos; por eso no se incorpora.
  - **Meta del plan**: 200 usuarios concurrentes con el 95 % de las consultas por debajo de 1 s.
    Se estima alcanzable con pocas réplicas; se comprueba en la prueba de escalamiento.

- **Evolución hacia varios servidores y la orquestación** (solo documentada, no adoptada):

  | Pieza actual | Kubernetes | Docker Swarm |
  |---|---|---|
  | `backend` con réplicas | Deployment; sondas con `/salud/proceso` y `/salud` | Servicio con `deploy.replicas` |
  | `proxy` Nginx | Ingress (por ejemplo, NGINX Ingress) | Malla de enrutamiento o Nginx como servicio |
  | `programador` | CronJob con `concurrencyPolicy: Forbid`, más el bloqueo de PostgreSQL | Servicio con una réplica |
  | Migraciones | Job previo al despliegue | Tarea de una réplica antes de actualizar |
  | `restaurador` | Job manual | Tarea manual |
  | Volumen `documentos` | `STORAGE_BACKEND=s3` (obligatorio) | `STORAGE_BACKEND=s3` (obligatorio) |
  | PostgreSQL y Redis | Servicio gestionado o StatefulSet | Servicio fijo a un nodo con volumen |
  | `.env` | Secrets y ConfigMaps | Secrets y configs de Swarm |

  Adoptar Kubernetes o Swarm sería incorporar una tecnología fuera del Principio II y cambiar
  el Principio VII ("Docker Compose reproducible"). Requeriría una enmienda de la
  Constitución, que **no se hace en esta fase**. La alta disponibilidad de PostgreSQL y Redis
  (réplicas, conmutación) queda fuera de alcance.

- **Rationale**:
  - El diseño ya guarda el estado compartido en PostgreSQL (sesiones, bloqueos, auditoría) y no
    en las réplicas. Bastan ajustes de configuración y reglas de concurrencia que además
    corrigen problemas que ya existen con varios procesos de Gunicorn en una sola instancia.
  - No suma tecnologías: `upstream`, `resolve`, `select_for_update`, `CONN_MAX_AGE`, los
    chequeos del sistema de Django y `--scale` son funciones de Nginx, Django y Docker Compose.

- **Alternatives considered**:
  - **Microservicios**: contradicen el Principio I y la indicación del docente.
  - **Sesiones fijas en una réplica** (`ip_hash`): ocultan problemas de estado local y usan la
    IP del cliente.
  - **Campo de versión con 409 por conflicto**: obliga al usuario a repetir más acciones. Se
    prefirió el bloqueo de fila, que serializa sin perder trabajo.
  - **Secuencias de PostgreSQL por año**: no se reinician solas, exigen crear una por año y
    consumen números aunque la transacción se deshaga.
  - **"Máximo + 1"** sin bloqueo: genera códigos duplicados.
  - **PgBouncer**: componente adicional, innecesario con el presupuesto calculado, e
    incompatible con los bloqueos consultivos de sesión.
  - **Migrar al arrancar el contenedor**: varias réplicas migrarían a la vez.
  - **Kubernetes o Swarm ahora**: tecnología nueva sin necesidad en una demostración de un
    solo servidor.

## Resumen de incógnitas

Todas las "NEEDS CLARIFICATION" del contexto técnico quedan resueltas. Siguen pendientes, fuera
del alcance de este plan:
- el entorno de producción institucional (R16; Constitución, pendiente 4);
- el despliegue en varios servidores y la adopción de un orquestador (R19, solo documentados);
- la obtención efectiva de la VM gratuita de la opción A (región, verificación de la cuenta) (R16);
- la conservación de la auditoría (R10; Constitución, pendiente 2) y la frecuencia y retención
  de los respaldos (R9, R16; Constitución, pendiente 3);
- los porcentajes de cobertura definitivos y si alguno será bloqueante (R13; no forman parte de
  la Constitución);
- los 19 aspectos de la normativa listados en spec.md (incluidos el tratamiento administrativo
  del segundo desaprobado y el trámite de título en tesis grupales).

## Fuentes consultadas para R16 (diciembre de 2026)

- Render, plan gratuito: [runxbuild.com](https://www.runxbuild.com/blog/render-free/),
  [convika.com](https://convika.com/compare/render-free-tier-production/),
  [codecapsules.io](https://www.codecapsules.io/blog/best-render-alternatives-in-2026-where-to-go-when-render-falls-short/)
- Oracle Cloud Always Free: [leanopstech.com](https://leanopstech.com/blog/oracle-cloud-always-free-limits/),
  [epifive.com](https://www.epifive.com/blog/oracle-cloud-always-free-tier-what-you-get),
  [cloudpicked.com](https://cloudpicked.com/oracle-cloud-free-tier-guide-en.html)
- Neon: [neon.com/docs/introduction/free-plan](https://neon.com/docs/introduction/free-plan),
  [neon.com/faqs/free-plan-limits-and-quotas](https://neon.com/faqs/free-plan-limits-and-quotas)
- Upstash: [upstash.com/pricing/redis](https://upstash.com/pricing/redis)
- Cloudflare R2: [developers.cloudflare.com/r2/pricing](https://developers.cloudflare.com/r2/pricing/)
- Cookies y Public Suffix List: [Vercel](https://vercel.com/kb/guide/can-i-set-a-cookie-from-my-vercel-project-subdomain-to-vercel-app),
  [comunidad de Render](https://community.render.com/t/setting-cookies-onrender-com/7886),
  [Heroku](https://devcenter.heroku.com/articles/cookies-and-herokuapp-com)

Varios datos de Render y Oracle provienen de fuentes secundarias, no de la documentación
oficial; por eso deben comprobarse en las páginas de cada proveedor antes de desplegar.

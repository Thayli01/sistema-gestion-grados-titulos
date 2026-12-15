# Feature Specification: Sistema Web Integrado de Gestión y Seguimiento de Grados Académicos y Títulos Profesionales de la UNSCH

**Feature Branch**: `001-gestion-grados-titulos`

**Created**: 2026-12-10

**Status**: Draft

**Input**: User description: "Sistema Web Integrado de Gestión y Seguimiento de Grados Académicos y
Títulos Profesionales de la UNSCH: centralizar los expedientes, organizar las etapas del
procedimiento, coordinar a los responsables y permitir que los estudiantes consulten el estado de
sus trámites, para el grado académico de bachiller y el título profesional mediante tesis
(individual o de dos integrantes), con base en el reglamento de grados y títulos incorporado al
repositorio."

**Fuente normativa**: Reglamento General de Grados Académicos y Títulos Profesionales de la UNSCH,
aprobado por RCU N° 3403-2024-UNSCH-CU del 20 de agosto de 2024
(`docs/normativa/`). En esta especificación, "Art." remite a los artículos de ese reglamento.

## Clarifications

### Session 2026-12-10

- Q: ¿El sistema sustituye la presentación física del expediente por mesa de partes (Art. 10, 73),
  solo registra su recepción, o combina ambas? → A: Combina ambas. El estudiante registra la
  solicitud y sube copias digitales; también presenta el expediente físico por mesa de partes, que
  registra la recepción con fecha oficial y número de expediente. Los plazos se calculan desde el
  acto de recepción que corresponda según el reglamento. La carga digital no reemplaza la
  presentación física. Sustituirla por una presentación completamente digital queda pendiente de
  autorización institucional.
- Q: ¿Mesa de partes es un rol propio o actúa con el rol de Personal administrativo? → A: Es un rol
  propio. Mesa de partes registra la recepción física del expediente (fecha oficial, número de
  expediente y constancia de recepción). Personal administrativo gestiona la revisión documental y
  las etapas administrativas de su dependencia. Una persona puede tener ambos roles si la
  organización institucional lo establece, pero sus permisos y acciones se mantienen diferenciados
  y la auditoría registra con qué rol realizó cada acción.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Trámite del grado académico de bachiller con seguimiento (Priority: P1)

El egresado registra su solicitud de grado de bachiller y adjunta los requisitos del Art. 10. El
trámite pasa por la Escuela Profesional, la Comisión dictaminadora de Grados y Títulos, el Decanato
y Consejo de Facultad, y la Unidad de Certificación, Grados y Títulos, hasta que se registra la
decisión del Consejo Universitario. En todo momento el egresado ve en qué etapa está su trámite,
qué etapas completó, qué observaciones tiene pendientes y qué debe hacer.

**Why this priority**: Es el procedimiento más corto y frecuente, y es requisito previo del título
profesional (Glosario, "Título Profesional"). Por sí solo demuestra el valor central del sistema:
centralizar el expediente y que el estudiante pueda seguirlo.

**Independent Test**: Con datos ficticios, un egresado registra la solicitud y cada responsable
cumple su etapa hasta registrar la decisión institucional. En cada paso, el egresado ve la etapa
correcta y las acciones que le corresponden.

**Acceptance Scenarios**:

1. **Given** un egresado con estudios aprobados según el registro académico simulado, **When**
   registra su solicitud de bachiller y adjunta copias digitales de los requisitos a)–i) del
   Art. 10, **Then** el sistema crea la solicitud en estado "Pendiente de recepción física" y le
   indica que debe presentar el expediente físico por mesa de partes.
2. **Given** una solicitud pendiente de recepción física, **When** un usuario con rol Mesa de Partes
   registra la recepción con fecha oficial, número de expediente y constancia, **Then** el expediente pasa a "Recepción en
   Escuela Profesional", el estudiante ve el número oficial y los plazos empiezan a contar desde
   esa fecha.
3. **Given** una solicitud a la que le falta un requisito obligatorio, **When** el egresado intenta
   enviarla, **Then** el sistema la rechaza e indica con claridad qué requisito falta.
4. **Given** un expediente recibido en la Escuela Profesional, **When** el Director lo deriva a la
   Comisión dictaminadora, **Then** el expediente cambia de etapa, se registra quién y cuándo lo
   derivó, y se calcula el plazo de 05 días hábiles de la Comisión (Art. 11).
5. **Given** que la Comisión dictaminadora encuentra un requisito incompleto, **When** registra la
   observación, **Then** el egresado la ve como pendiente junto con la acción que debe realizar, y
   puede subsanarla.
6. **Given** un dictamen favorable, **When** el Director lo eleva al Decanato, la Facultad registra
   su acto administrativo (Art. 12) y la Unidad de Certificación, Grados y Títulos registra la
   revisión de requisitos y la decisión del Consejo Universitario, **Then** el expediente queda
   como "Grado conferido" y el egresado lo ve en su historial.

---

### User Story 2 - Administración de usuarios, roles y parámetros normativos (Priority: P2)

El administrador del sistema gestiona usuarios, roles y permisos, y configura las facultades,
escuelas profesionales, requisitos documentarios, plazos y días no laborables que usan los
procedimientos.

**Why this priority**: Todos los procedimientos dependen de que cada responsable tenga solo los
permisos de su rol (Constitución, Principio III). Además, el reglamento permite que cada programa
tenga su propio reglamento (Art. 1), por lo que los requisitos y plazos no deben quedar fijos.

**Independent Test**: El administrador crea usuarios con distintos roles y comprueba que cada uno
ve solo las funciones y expedientes de su ámbito. Luego cambia un plazo y verifica que los
expedientes nuevos usan el valor nuevo.

**Acceptance Scenarios**:

1. **Given** un usuario con rol "Director de Escuela Profesional" de la Escuela A, **When** consulta
   la bandeja de expedientes, **Then** solo ve los expedientes de la Escuela A.
2. **Given** un estudiante autenticado, **When** intenta abrir un expediente ajeno, **Then** el
   sistema deniega el acceso y registra el intento.
3. **Given** el administrador modifica el plazo de una etapa, **When** se crea un expediente nuevo,
   **Then** este usa el plazo nuevo, y los expedientes en curso conservan el plazo con el que se
   iniciaron.
4. **Given** un usuario con solo el rol Personal administrativo, **When** intenta registrar la
   recepción física de un expediente, **Then** el sistema no se lo permite, porque es una acción
   exclusiva de Mesa de Partes.
5. **Given** una persona con los roles Mesa de Partes y Personal administrativo, **When** registra
   una recepción física y luego una revisión documental, **Then** la auditoría muestra cada acción
   con el rol con que se realizó.

---

### User Story 3 - Proyecto de tesis: registro, asesor, jurado revisor y aprobación (Priority: P3)

El bachiller (solo o con un segundo integrante) registra su proyecto de tesis con los requisitos
del Art. 15 y propone un asesor. El Decano y el Director de Escuela nominan el jurado revisor de
03 miembros, que incluye al asesor (Art. 16). El jurado emite observaciones (máximo 02 ocasiones,
Art. 18), el tesista las levanta en 07 días hábiles (Art. 19) y, con dictamen favorable, la
Facultad registra el acto administrativo de aprobación e inscripción del proyecto (Art. 22).

**Why this priority**: Es la puerta de entrada del título por tesis y la etapa con más idas y
vueltas entre tesistas, asesor y jurado.

**Independent Test**: Con datos ficticios, dos tesistas registran un proyecto conjunto, se nomina el
jurado, se registran dos rondas de observaciones con su levantamiento y se aprueba el proyecto. Ambos
tesistas ven el mismo estado.

**Acceptance Scenarios**:

1. **Given** un bachiller, **When** registra un proyecto de tesis con un segundo integrante,
   **Then** ambos quedan vinculados al mismo expediente y los dos pueden consultarlo.
2. **Given** un intento de registrar un proyecto con tres integrantes, **When** se envía, **Then** el
   sistema lo rechaza, porque el máximo es de dos integrantes (Art. 14).
3. **Given** un proyecto recibido, **When** el Decano y el Director nominan el jurado, **Then** el
   sistema exige 03 miembros, uno de ellos el asesor, y propone como presidente al docente de mayor
   categoría y antigüedad (Art. 16), quedando el plazo de 07 días hábiles registrado.
4. **Given** que el jurado ya emitió observaciones en 02 ocasiones, **When** intenta registrar una
   tercera, **Then** el sistema no la admite como nueva ronda y lo informa.
5. **Given** un dictamen favorable del jurado, **When** la Facultad registra el acto administrativo,
   **Then** el proyecto queda "Inscrito" y empieza la etapa de desarrollo según el cronograma del
   proyecto (Art. 23).

---

### User Story 4 - Control de plazos, alertas y notificaciones (Priority: P4)

El sistema calcula en días hábiles los plazos de cada etapa, avisa a los responsables antes de que
venzan y marca los que vencieron, sin tomar decisiones por las autoridades.

**Why this priority**: El reglamento fija plazos a casi todos los responsables (Art. 11, 12, 16, 18,
19, 25, 26, 28, 44, 46). Sin seguimiento de plazos el sistema solo sería un archivo.

**Independent Test**: Se simula el paso del tiempo sobre expedientes ficticios y se comprueba que
las alertas aparecen en las fechas correctas y que los vencidos quedan marcados.

**Acceptance Scenarios**:

1. **Given** una etapa con plazo de 15 días hábiles y un feriado registrado dentro del periodo,
   **When** se calcula el vencimiento, **Then** el feriado no se cuenta.
2. **Given** un plazo que vence en 2 días hábiles, **When** llega esa fecha, **Then** el responsable
   recibe una notificación.
3. **Given** un plazo vencido, **When** el responsable consulta su bandeja, **Then** el expediente
   aparece marcado como vencido, sin que el sistema cambie su estado ni aplique sanciones.

---

### User Story 5 - Informe final de tesis, sustentación y calificación (Priority: P5)

El tesista presenta la tesis concluida (Art. 24). La Facultad la remite al mismo jurado revisor
(Art. 25), que emite su dictamen en 15 días hábiles (Art. 26). Con la aprobación, el Decanato
programa la sustentación dentro de los 30 días hábiles (Art. 28). La sustentación se publica al
menos 48 horas antes (Art. 35), el jurado registra sus calificaciones y el sistema calcula la nota
final y el resultado (Art. 41–43).

**Why this priority**: Cierra el ciclo académico de la tesis y produce el acta que el trámite de
título necesita.

**Independent Test**: Con una tesis ficticia aprobada, se programa la sustentación, cada miembro
registra su nota y el sistema muestra la nota final redondeada y su calificación cualitativa.

**Acceptance Scenarios**:

1. **Given** notas individuales de 15, 16 y 16, **When** el presidente cierra la calificación,
   **Then** la nota final es 16 (15,67 redondeado al entero mayor desde 0,5) y el resultado es
   "Aprobado" (Art. 42–43).
2. **Given** notas individuales de 16, 17 y 17, **When** se cierra la calificación, **Then** la nota
   final es 17 (16,67 redondeado), "Aprobado con mención honrosa".
3. **Given** una sustentación programada con menos de 7 días hábiles para que el jurado reciba los
   ejemplares (Art. 38), **When** el Decanato intenta confirmarla, **Then** el sistema lo advierte.
4. **Given** una tesis aprobada con observaciones, **When** se registra el resultado, **Then** se
   abre un plazo de 15 días hábiles para subsanarlas (Art. 44).
5. **Given** una tesis desaprobada, **When** se registra el resultado, **Then** el sistema permite
   solicitar una nueva fecha dentro de los tres meses siguientes; si resulta desaprobada otra vez,
   el expediente indica que se requiere un nuevo proyecto (Art. 45).

---

### User Story 6 - Trámite del título profesional (Priority: P6)

Tras aprobar la sustentación, el titulando presenta el expediente de título con los requisitos a)–n)
del Art. 73. El Decano lo deriva a la Comisión dictaminadora (05 días hábiles, Art. 74), la Facultad
emite su acto administrativo y lo remite a la Unidad de Certificación, Grados y Títulos, y se
registra la decisión del Consejo Universitario (Art. 75).

**Why this priority**: Es la última etapa. Reutiliza el patrón del trámite de bachiller y necesita
los datos de las etapas anteriores.

**Independent Test**: Con una sustentación aprobada ficticia, el titulando presenta el expediente,
que avanza hasta registrar el título como conferido.

**Acceptance Scenarios**:

1. **Given** una sustentación aprobada, **When** el titulando inicia el trámite, **Then** el sistema
   completa con datos ya registrados los requisitos que conoce (acta de sustentación, resolución de
   aprobación, URL del repositorio) y pide el resto.
2. **Given** que pasaron más de 30 días hábiles desde la sustentación sin iniciar el trámite
   (Art. 46), **When** se consulta el expediente, **Then** aparece marcado como fuera de plazo, y al
   acercarse a los 06 meses se alerta sobre el riesgo de que quede sin efecto lo actuado.
3. **Given** un titulando sin grado de bachiller inscrito en SUNEDU según el servicio simulado,
   **When** envía el expediente, **Then** el sistema señala que falta el requisito g) del Art. 73.

---

### Edge Cases

- **Tesis de dos integrantes**: si un integrante se retira o cambia de situación, el sistema no
  decide la continuidad: el caso queda registrado para resolución de la Facultad (Art. 23), y se
  puede adjuntar el documento de esa resolución sin que el sistema aplique sus consecuencias.
- **Cambio de asesor o de jurado**: el tesista o el asesor lo solicitan con justificación (Art. 18,
  33) y solo se hace efectivo cuando se registra el acto resolutivo correspondiente.
- **Inasistencia a la sustentación**: si falta la mayoría del jurado o el titulando, con
  justificación, la sustentación se suspende y se reprograma en las 48 horas siguientes (Art. 37).
- **Jurado que incumple su plazo**: el sistema lo registra y alerta al Decano, pero no aplica la
  llamada de atención ni la sanción del Art. 27, que corresponden a la autoridad.
- **Asesor que no cumple el perfil**: si no figura como docente nombrado o contratado con dos años o
  más de antigüedad (Art. 15 b, 32), el sistema advierte antes de admitir la propuesta.
- **Requisito de idioma**: puede acreditarse con certificado del INDI o con el acta de evaluación de
  la escuela que dicta el idioma (Art. 9, 10 i).
- **Servicio externo simulado no disponible**: el expediente no se pierde; el sistema indica que la
  verificación está pendiente y permite reintentarla.
- **Documento con formato o tamaño no permitido**: se rechaza con un mensaje que indica el formato
  y el tamaño aceptados.
- **Egresado que se gradúa en menos años de los estipulados** (Disposición Final Cuarta): el sistema
  no bloquea la solicitud por duración de estudios si aprobó todo el plan y los créditos.

## Requirements *(mandatory)*

### Functional Requirements

**Expedientes y seguimiento**

- **FR-001**: El sistema MUST gestionar dos procedimientos: grado académico de bachiller y título
  profesional mediante tesis. El Trabajo de Suficiencia Profesional queda fuera de alcance.
- **FR-002**: El sistema MUST asignar a cada expediente un identificador único y mantener su etapa
  actual, las etapas completadas, el responsable de cada etapa y su plazo.
- **FR-003**: El sistema MUST mostrar al estudiante, para cada trámite, la etapa actual, las etapas
  completadas, las observaciones pendientes y las acciones que debe realizar.
- **FR-004**: El sistema MUST permitir que cada responsable vea y gestione solo los expedientes de
  las etapas y del ámbito (facultad o escuela) que le corresponden.
- **FR-005**: El sistema MUST validar que se adjunten todos los requisitos obligatorios de cada
  etapa antes de admitir su envío, e indicar los faltantes.
- **FR-006**: El sistema MUST aplicar una presentación híbrida del expediente. El estudiante
  registra su solicitud y adjunta copias digitales de los documentos, pero debe presentar además el
  expediente físico por mesa de partes (Art. 10, 73). La carga digital no reemplaza la presentación
  física ni los soportes que exige la normativa vigente.
- **FR-006a**: El sistema MUST permitir que solo el rol Mesa de Partes registre la recepción física
  del expediente, con su fecha oficial, su número de expediente y la constancia de recepción
  correspondiente. Hasta ese registro, la solicitud queda en estado "Pendiente de recepción física"
  y no avanza a la etapa siguiente.
- **FR-006b**: El sistema MUST calcular los plazos a partir de la fecha del acto de recepción que
  corresponda según el reglamento (por ejemplo, la recepción del expediente en la Escuela
  Profesional, Art. 11), y nunca a partir de la fecha de la carga digital.
- **FR-007**: El sistema MUST registrar como documentos del expediente las decisiones de las
  instancias (dictámenes, actos administrativos, resoluciones), con su número y fecha.
- **FR-008**: El sistema MUST NOT tomar decisiones que correspondan a las autoridades: los cambios
  de estado que dependen de un dictamen, acto administrativo o resolución solo ocurren cuando un
  usuario autorizado registra esa decisión.

**Grado de bachiller**

- **FR-009**: El sistema MUST exigir para la solicitud de bachiller los requisitos a)–i) del
  Art. 10, incluida la certificación de idioma del Art. 9.
- **FR-010**: El sistema MUST seguir las etapas de bachiller: recepción en Escuela Profesional →
  dictamen de la Comisión dictaminadora (05 días hábiles) → elevación al Decanato → acto
  administrativo de Facultad (07 días hábiles) → revisión de la Unidad de Certificación, Grados y
  Títulos → decisión del Consejo Universitario (Art. 11–12).

**Título profesional por tesis**

- **FR-011**: El sistema MUST permitir tesis individuales o de dos integrantes, nunca más (Art. 14).
- **FR-012**: El sistema MUST exigir para el proyecto de tesis los requisitos del Art. 15 y registrar
  al asesor propuesto y, de forma opcional, un coasesor (Art. 31).
- **FR-013**: El sistema MUST registrar la nominación del jurado revisor con exactamente 03
  miembros, uno de ellos el asesor, e identificar al presidente (Art. 16).
- **FR-014**: El sistema MUST limitar a 02 las rondas de observaciones del jurado sobre el proyecto
  y sobre la tesis (Art. 18, 26), y registrar el levantamiento de cada una.
- **FR-015**: El sistema MUST registrar la verificación de originalidad del proyecto y de la tesis
  (Art. 21; requisito l del Art. 73).
- **FR-016**: El sistema MUST gestionar la presentación de la tesis concluida y su revisión por el
  mismo jurado revisor del proyecto (Art. 24–26).
- **FR-017**: El sistema MUST permitir programar la sustentación (fecha, hora y lugar), registrar
  su publicación y advertir si no se cumplen la anticipación de 48 horas (Art. 35) o la entrega de
  ejemplares 7 días hábiles antes (Art. 38).
- **FR-018**: El sistema MUST registrar las calificaciones individuales (escala vigesimal), calcular
  la nota final como promedio redondeado al entero (0,5 o más sube) y asignar el resultado según el
  Art. 43: 0–10 Desaprobado; 11–16 Aprobado; 17–19 Aprobado con mención honrosa; 20 Aprobado con
  excelencia.
- **FR-019**: El sistema MUST manejar los resultados "aprobado con observaciones" (15 días hábiles,
  Art. 44) y "desaprobado" (nueva fecha en 3 meses; tras un segundo desaprobado, nuevo proyecto,
  Art. 45).
- **FR-020**: El sistema MUST registrar el enlace de la tesis en el repositorio institucional
  (Disposición Complementaria Novena).
- **FR-021**: El sistema MUST exigir para el trámite de título los requisitos a)–n) del Art. 73 y
  seguir sus etapas: Comisión dictaminadora (05 días hábiles) → acto administrativo de Facultad →
  Unidad de Certificación, Grados y Títulos → decisión del Consejo Universitario (Art. 74–75).
- **FR-022**: El sistema MUST registrar las solicitudes de cambio de asesor o de jurado y su
  resolución (Art. 18, 33).

**Plazos y notificaciones**

- **FR-023**: El sistema MUST calcular los plazos en días hábiles, excluyendo fines de semana y los
  días no laborables registrados por el administrador.
- **FR-024**: El sistema MUST notificar dentro del sistema a los responsables y estudiantes cuando
  un expediente llega a su etapa, cuando se registra una observación y cuando un plazo está por
  vencer o venció.
- **FR-025**: El sistema MUST marcar como vencidas las etapas fuera de plazo sin cambiar el estado
  del expediente ni aplicar consecuencias por su cuenta.

**Seguridad, auditoría y datos**

- **FR-026**: El sistema MUST autenticar a todos los usuarios y autorizar sus acciones según roles y
  permisos: Estudiante, Director de Escuela Profesional, Comisión dictaminadora, Decano, Asesor de
  tesis, Jurado evaluador, Mesa de Partes, Personal administrativo, Unidad de Certificación, Grados
  y Títulos, y Administrador del sistema.
- **FR-026a**: El sistema MUST mantener separados los permisos de Mesa de Partes (registrar la
  recepción física: fecha oficial, número de expediente y constancia) y de Personal administrativo
  (revisión documental y etapas administrativas de su dependencia). Ningún rol MUST poder realizar
  las acciones exclusivas del otro.
- **FR-026b**: El sistema MUST permitir que una misma persona tenga más de un rol, incluidos Mesa de
  Partes y Personal administrativo, y MUST identificar en cada acción con qué rol se realizó.
- **FR-027**: El sistema MUST registrar en una bitácora de auditoría quién realizó cada acción
  relevante sobre un expediente, con qué rol y cuándo.
- **FR-028**: El sistema MUST proteger los documentos y datos personales para que solo los
  consulten los usuarios autorizados.
- **FR-029**: El sistema MUST permitir al administrador configurar facultades, escuelas
  profesionales, requisitos documentarios, plazos y días no laborables.
- **FR-030**: El sistema MUST obtener los datos externos (registro académico, pagos, personal
  docente —para validar la elegibilidad de asesores y jurados—, inscripción en SUNEDU,
  originalidad, repositorio) mediante servicios simulados con datos ficticios, de forma que
  puedan sustituirse por los sistemas institucionales reales cuando haya autorización.
- **FR-031**: El sistema MUST incluir un conjunto de datos de demostración ficticios que cubra ambos
  procedimientos, todos los roles, observaciones, plazos vencidos y servicios simulados.
- **FR-032**: Los formularios MUST validar los datos al ingresarlos y explicar los errores en
  lenguaje claro, y la interfaz MUST adaptarse a pantallas de computadora y de teléfono.
- **FR-033**: El sistema MUST poder ejecutarse con varias instancias idénticas de la aplicación
  atendiendo a la vez, sin dejar de ser una sola aplicación modular. Una sesión iniciada, el rol
  activo y los documentos cargados MUST seguir disponibles aunque cada solicitud la atienda una
  instancia distinta, y la caída de una instancia MUST NOT interrumpir el servicio mientras queden
  otras. Dos acciones simultáneas sobre el mismo expediente MUST NOT producir estados
  inconsistentes, decisiones duplicadas ni códigos de expediente repetidos. Requisito técnico
  indicado por el docente; no deriva del reglamento (plan; research R19).

### Key Entities *(include if feature involves data)*

- **Persona/Usuario**: quien usa el sistema; tiene uno o más roles y un ámbito (facultad o escuela).
- **Estudiante/Egresado/Bachiller**: persona que realiza el trámite, con código de estudiante,
  escuela, año de primera matrícula y año de culminación.
- **Docente**: con condición (nombrado o contratado), categoría y antigüedad; puede ser asesor,
  coasesor o jurado.
- **Facultad y Escuela Profesional**: unidades académicas que delimitan el ámbito de los usuarios y
  expedientes.
- **Expediente**: trámite de bachiller o de título; pertenece a uno o dos estudiantes, tiene etapa
  actual, historial de etapas y documentos.
- **Etapa**: paso del procedimiento, con responsable, plazo en días hábiles y estado (pendiente, en
  curso, observada, completada). Que esté vencida se indica aparte y no cambia su estado (FR-025).
- **Requisito documentario**: documento exigido en una etapa, configurable y con su artículo de
  origen.
- **Recepción física**: registro de Mesa de Partes de que recibió el expediente físico, con fecha
  oficial, número de expediente, constancia de recepción y quién la registró.
- **Documento**: copia digital o dato presentado que cumple un requisito, o decisión emitida (dictamen,
  acto administrativo, resolución).
- **Observación**: comentario de un revisor sobre una etapa, con ronda (1 o 2), estado y fecha de
  levantamiento.
- **Proyecto de tesis / Tesis**: título, integrantes (1 o 2), asesor, coasesor, línea de
  investigación, cronograma, resultado de originalidad y enlace al repositorio.
- **Jurado**: tres docentes con un presidente; revisa el proyecto, la tesis y la sustentación.
- **Sustentación**: fecha, hora, lugar, publicación, calificaciones individuales, nota final y
  resultado.
- **Notificación**: aviso a un usuario sobre un expediente.
- **Registro de auditoría**: quién, qué acción, sobre qué expediente y cuándo.
- **Día no laborable**: fecha que no se cuenta en los plazos.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Con datos de demostración, el 100 % de las etapas de los Art. 10–12 (bachiller) y
  14–46 y 73–75 (título por tesis) se pueden recorrer de principio a fin en el sistema.
- **SC-002**: Un estudiante encuentra la etapa actual y la siguiente acción de su trámite en menos de
  1 minuto desde que inicia sesión.
- **SC-003**: Un egresado completa el registro de su solicitud de bachiller, con documentos
  listos, en menos de 15 minutos.
- **SC-004**: El 100 % de las fechas de vencimiento calculadas coinciden con un cálculo manual en
  días hábiles en los casos de prueba, incluidos feriados.
- **SC-005**: El 100 % de los cálculos de nota final y resultado coinciden con los Art. 42–43 en los
  casos de prueba, incluidos los límites (10/11, 16/17, 19/20) y promedios con fracción.
- **SC-006**: En las pruebas de acceso, ningún usuario puede ver o modificar expedientes fuera de su
  rol y ámbito.
- **SC-007**: El 100 % de los cambios de etapa y de las decisiones registradas aparecen en la
  bitácora con usuario y fecha.
- **SC-008**: Al menos 8 de cada 10 participantes de una prueba de usabilidad (estudiantes y
  personal administrativo) completan su tarea principal sin ayuda en el primer intento.
- **SC-009**: Con 3 instancias de la aplicación en un solo servidor, una sesión iniciada en una
  instancia sigue válida con su rol activo en las otras; un documento cargado en una se descarga
  desde otra sin cambios; al detener una instancia, el 100 % de las consultas siguientes se
  atienden mientras quede otra; y 2 acciones simultáneas sobre el mismo expediente nunca
  producen dos transiciones ni dos códigos iguales (FR-033).

## Assumptions

- La comisión que el usuario llama "Comisión evaluadora" es la "Comisión dictaminadora de Grados y
  Títulos" de los Art. 11 y 74.
- Las decisiones de órganos colegiados que no figuran como usuarios (Consejo de Facultad, Consejo
  Universitario) las registra el Personal administrativo de la Facultad o la Unidad de
  Certificación, Grados y Títulos, según corresponda.
- El jurado revisor del proyecto, el de la tesis y el de sustentación son las mismas personas
  (Art. 25, 36). El acto de sustentación lo preside el Decano o el docente en quien delegue.
- Los pagos se acreditan con el número y la fecha del recibo y se verifican con un servicio de pagos
  simulado. El sistema no procesa pagos.
- Las notificaciones se muestran dentro del sistema. Otros canales (correo) se decidirán en la
  planificación.
- Los requisitos de formato de los anexos del reglamento (estructura de la tesis, márgenes, tipos
  de letra) no los verifica el sistema; los revisan el asesor y el jurado.
- Los requisitos y plazos se configuran por procedimiento y pueden ajustarse por escuela, porque
  cada programa puede tener su propio reglamento (Art. 1).
- El registro de los grados y títulos en SUNEDU queda fuera del alcance de esta versión. Solo se
  consulta, de forma simulada, la inscripción del bachiller como requisito del título.
- Los usuarios tienen acceso a internet desde una computadora o un teléfono.
- El escalamiento horizontal (FR-033) se demuestra en un solo servidor. El despliegue en varios
  servidores y el uso de un orquestador solo se documentan como evolución posible (research
  R19).

## Aspectos de la normativa pendientes de validación

De acuerdo con el Principio VIII de la Constitución, estos puntos del reglamento son ambiguos o
contradictorios. No se resuelven aquí: el sistema solo los registra o alerta hasta que la
universidad los aclare.

1. **Nombre de la unidad**: el Art. 12 dice "Unidad de Certificación, Grados y Títulos" y el
   Art. 75, "Oficina de Certificación, Grados y Títulos".
2. **Destinatario del proyecto de tesis**: el Art. 15 dirige la solicitud "a la facultad" sin
   precisar quién la recibe; el Art. 16 asigna la nominación del jurado al Decano y al Director.
3. **Plazo del jurado revisor del proyecto**: el Art. 18 fija 15 días hábiles para el dictamen sin
   decir desde cuándo se cuentan. Mientras no se valide, el sistema no calcula ese vencimiento ni
   genera alertas para él; solo muestra el aviso.
4. **Después de la segunda ronda de observaciones**: los Art. 18 y 26 limitan las observaciones a
   02 ocasiones, pero no dicen qué pasa si después de la segunda subsisten.
5. **Incumplimiento de plazos de los tesistas**: los Art. 19 (07 días hábiles) y 44 (15 días
   hábiles) no fijan consecuencias si no se cumplen.
6. **Sustentación fuera de plazo**: el Art. 28 exige sustentar en 30 días hábiles desde la
   aprobación, sin consecuencia definida.
7. **Inicio del trámite de título**: el Art. 46 da 30 días hábiles para continuar el trámite y anula
   lo actuado a los 06 meses; no está claro qué ocurre entre ambos plazos. Para el TSP, el Art. 71
   dice "30 días" sin "hábiles".
8. **Unidad de las 48 horas**: los Art. 35 y 37 hablan de 48 horas, sin indicar si son horas
   corridas o hábiles.
9. **Plazo de la Unidad de Certificación, Grados y Títulos**: el Art. 75 remite a "su propio
   reglamento", que no está en el repositorio.
10. **Modalidad virtual**: el Art. 1 se adapta a la modalidad presencial; la Disposición Octava y la
    Final Tercera extienden el reglamento a la modalidad virtual. El Art. 40 habla de público "de
    forma física", mientras que el Art. 65 (TSP) admite "física o virtual".
11. **Medio de entrega**: el Art. 73 e) exige la tesis en "PDF editable en CD". Con la modalidad
    híbrida, el CD sigue formando parte del expediente físico; el sistema solo guarda la copia
    digital.
12. **Tesis grupal**: el Art. 14 permite hasta dos integrantes "según la determinación de cada
    facultad"; no se sabe qué facultades lo admiten.
13. **Numeración**: el reglamento tiene dos "Título III" (Del Título Profesional y Disposiciones
    Complementarias).
14. **Presentación completamente digital**: reemplazar la entrega física por una presentación solo
    digital requiere autorización institucional. Mientras no exista, rige la modalidad híbrida
    (FR-006).
15. **Segundo desaprobado en la sustentación**: el Art. 45 establece la regla académica (tras un
    segundo desaprobado se debe elaborar un nuevo proyecto de tesis y una nueva tesis), pero no
    define el tratamiento administrativo: si el expediente se cierra o archiva, si el nuevo
    proyecto continúa en el mismo expediente o inicia uno nuevo, ni qué ocurre con el asesor, el
    jurado y los documentos presentados. Mientras no se valide, el sistema registra el resultado
    académico y no cierra ni crea expedientes por sí mismo.
16. **Trámite de título en tesis grupales**: el Art. 73 se redacta para "el(la) interesado(a)",
    que presenta "un expediente en físico", y la mayoría de sus requisitos son personales; el
    reglamento no indica si dos tesistas de una misma tesis presentan un expediente físico
    conjunto o uno cada uno. El sistema modela provisionalmente un trámite de título por
    integrante dentro del expediente de titulación compartido, pendiente de confirmar con el
    procedimiento administrativo de la UNSCH.
17. **Evento de inicio del plazo de la Escuela Profesional (Art. 11)**: el Art. 11 fija 05 días
   hábiles para que la Escuela tramite el expediente a la Comisión dictaminadora, sin precisar desde
   qué evento se cuentan; no se calcula ese vencimiento. Los 05 días de la Comisión se cuentan desde
   que recibe el expediente (resuelto el 2026-12-13).
18. **Resolución del Art. 73 f)**: el Art. 73 f) pide "el número y fecha de Resolución de Consejo
    de Facultad que apruebe la tesis"; el Art. 28 exige que la aprobación de la tesis se avale con
    un acto administrativo y el Art. 48 habla del acto resolutivo de la facultad que aprueba la
    sustentación. No consta que sean la misma resolución. Mientras no se valide, el sistema no
    precarga el requisito f): lo consigna el titulando y queda marcado como pendiente de
    validación.
19. **Reglamento de originalidad**: el Art. 21 y la definición de "Valoración de las tesis"
    remiten al Reglamento de originalidad (RCU N.° 039-2021-UNSCH-CU), que no está en el
    repositorio. El sistema registra el porcentaje de similitud y la constancia del servicio
    simulado sin calificarlos; la copia de la constancia del Art. 73 l) se acepta como documento
    adjunto pendiente de validación de originalidad.
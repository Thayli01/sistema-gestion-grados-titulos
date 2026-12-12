# Propuesta de enmienda a la Constitución: versión 1.0.0 → 1.1.0

**Estado**: APROBADA CON AJUSTES el 2026-12-11 e incorporada en
`.specify/memory/constitution.md` v1.1.0. **Este documento es solo un antecedente**: el texto
vigente es el de la Constitución. Ajustes respecto de esta propuesta: (1) los porcentajes de
cobertura no figuran en la Constitución, que solo exige medirla e informarla; (2) el Principio IV
no enumera los seis servicios simulados, que siguen en research.md R12; (3) se cerró el pendiente 4
(el reglamento ya está en `docs/normativa/`); (4) el Principio VII exige respaldos externos y
restauración probada, y deja pendientes su frecuencia y retención; (5) la exigencia de respaldos
se acotó a la demostración pública y a los entornos posteriores cuyos datos deban conservarse; (6)
el pendiente 6 (umbrales de calidad) se eliminó, porque los porcentajes quedan fuera de la
Constitución. La lista de pendientes se renumeró del 1 al 6.
**Fecha de la propuesta**: 2026-12-11
**Origen**: decisiones R2, R3, R10, R12, R13, R16 y R17 de
`specs/001-gestion-grados-titulos/research.md`, marcadas como "propuesta: requiere enmienda".

## 1. Por qué se necesita una enmienda

La Gobernanza de la Constitución dice: "cuando se resuelva un punto de 'Aspectos pendientes de
validación', la decisión DEBE incorporarse mediante una enmienda". Las siete decisiones resuelven,
total o parcialmente, los pendientes 1, 2, 3, 5, 6, 7 y 9.

**Tipo de cambio: MINOR (1.1.0).** Se amplían principios existentes con reglas verificables. No se
elimina ni se redefine ningún principio, y el stack tecnológico del Principio II no cambia.

## 2. Criterio: qué pasa a ser principio y qué no

Solo se elevan a la Constitución las **reglas duraderas**, que deben cumplirse aunque cambien las
herramientas o el proveedor. Los detalles de implementación (nombres de carpetas, librerías,
proveedores de nube, porcentajes concretos) **se quedan en research.md y plan.md**, para que
cambiarlos no exija otra enmienda.

En el texto propuesto, **DEBE** y **NO DEBE** marcan obligaciones nuevas. **PUEDE** marca una
excepción permitida.

## 3. Resumen

| Decisión | Principio que amplía | Pendiente que resuelve | Se convierte en obligatorio | Se queda en research.md | Sigue pendiente |
|----------|----------------------|------------------------|------------------------------|--------------------------|-----------------|
| R2 | I | 1 (completo) | Dominio sin Django ni DRF; acceso a infraestructura solo por puertos; prueba automática del límite | Nombres de capas y carpetas, `typing.Protocol`, versión ligera de `catalogos` | — |
| R3 | III | 2 (parcial) | Sesión en servidor con cookie de primera parte y HttpOnly; HTTPS y cookie Secure fuera del desarrollo local; CSRF; prohibido `SameSite=None` entre dominios; un rol activo validado y auditado | Configuración concreta de Django, rechazo de JWT | Integración con un sistema de identidad institucional |
| R10 | III | 3 (parcial) | Auditoría de solo inserción garantizada por la base de datos; lista mínima de operaciones auditadas; datos prohibidos en la auditoría | Trigger de PostgreSQL, partición por año | Plazo de conservación de la auditoría |
| R12 | IV | 9 (parcial) | Un adaptador propio por integración real, con mapeo, autenticación, errores y pruebas de contrato; dominio desacoplado de los detalles técnicos externos; lista de los seis servicios simulados | Contenedor `mock-servicios`, rutas y datos de ejemplo | Contratos de los sistemas reales de la UNSCH y nacionales |
| R13 | V | 6 (parcial) | Pruebas obligatorias de reglas, casos de uso e integraciones; verificaciones mínimas antes de integrar; cobertura medida e informada | Herramientas (pytest, ruff, mypy, Vitest, ESLint, tsc) y porcentajes objetivo | Umbral de cobertura bloqueante |
| R16 | VII | 7 (parcial) | Entornos definidos; demostración pública con datos ficticios, persistencia y respaldos probados, sin presentarse como producción | Opción A (VM gratuita), proveedor concreto y opción B de contingencia | Entorno de producción institucional; retención de respaldos |
| R17 | IX | 5 (completo) | Meta verificable WCAG 2.1 AA en las pantallas principales, con verificación automatizada y manual | `eslint-plugin-jsx-a11y` | — |

## 4. Texto exacto que se incorporaría

Cada bloque se **añade al final** del principio indicado. El texto actual de los principios no se
modifica.

### Principio I. Arquitectura modular y separación de responsabilidades (R2)

> La lógica del negocio de cada módulo (entidades, reglas y máquinas de estado del procedimiento)
> DEBE residir en una capa de dominio que no dependa de Django ni de Django REST Framework.
>
> Los casos de uso DEBEN acceder a la persistencia, a los servicios externos, al reloj y a las
> notificaciones únicamente a través de puertos (interfaces internas) implementados por
> adaptadores. El ORM, los serializadores y las vistas pertenecen a las capas de infraestructura y
> de API.
>
> Una prueba automatizada DEBE verificar que las capas de dominio y de aplicación no importan
> Django ni Django REST Framework.
>
> Los módulos de mantenimiento simple, como los catálogos, PUEDEN usar una versión simplificada sin
> capa de dominio propia, siempre que el plan lo justifique.

### Principio III. Seguridad y protección de la información (R3 y R10)

> **Autenticación y rol activo.** La autenticación DEBE basarse en sesiones gestionadas por el
> servidor, con una cookie HttpOnly, de primera parte respecto del frontend (mismo origen o mismo
> sitio), y con protección CSRF en toda solicitud que modifique datos. Fuera del desarrollo local,
> el sistema DEBE servirse por HTTPS y la cookie DEBE marcarse como Secure. NO DEBEN usarse
> cookies con `SameSite=None` entre dominios distintos.
>
> Un usuario con varios roles DEBE actuar con un único rol activo a la vez. El rol activo DEBE
> validarse en cada solicitud y registrarse en la auditoría de cada acción.
>
> **Auditoría.** El registro de auditoría DEBE ser de solo inserción, y la base de datos DEBE
> impedir su modificación y su eliminación.
>
> DEBEN auditarse al menos: el inicio y el cierre de sesión, los accesos denegados, los cambios de
> rol activo, las transiciones de etapa, el registro de recepciones físicas, la carga y la
> descarga de documentos, las observaciones, los dictámenes, las calificaciones, las decisiones y
> los cambios en catálogos, usuarios y roles. Cada registro DEBE identificar al usuario, su rol
> activo, la acción, la entidad afectada y la fecha y hora.
>
> La auditoría NO DEBE almacenar contraseñas (ni en texto ni cifradas), tokens, identificadores de
> sesión, claves CSRF, el contenido de los documentos ni datos personales que no sean necesarios
> para identificar la acción.
>
> El plazo de conservación de la auditoría está pendiente de validación institucional. Mientras no
> se defina, los registros no se eliminan. Esta conservación es provisional y no constituye una
> política de conservación indefinida.

### Principio IV. Integraciones mediante adaptadores (R12)

> Durante el desarrollo se simulan seis servicios externos: registro académico, pagos, personal
> docente, registro nacional de grados, verificación de originalidad y repositorio institucional.
>
> Cada integración con un sistema real DEBE implementarse con su propio adaptador, que resuelva la
> correspondencia de datos, la autenticación y el manejo de errores según el contrato de
> integración que defina la institución, y DEBE contar con pruebas de contrato. Sustituir un
> servicio simulado por uno real NO DEBE tratarse como un simple cambio de configuración.
>
> El dominio de negocio DEBE mantenerse desacoplado de los detalles técnicos de cada sistema
> externo (dirección, puerto de red, protocolo y formato de datos): depende solo de los puertos
> internos que implementan los adaptadores.

### Principio V. Calidad y pruebas del software (R13)

> DEBEN existir pruebas automatizadas para cada regla de negocio derivada de la normativa, para
> cada caso de uso y para cada adaptador de integración, incluidos sus casos de error y de servicio
> no disponible. Estas pruebas son condición para integrar cambios a la rama principal.
>
> Antes de integrar a la rama principal DEBEN ejecutarse, como mínimo: el análisis estático del
> código, la verificación de tipos, las pruebas automatizadas, la detección de migraciones de base
> de datos pendientes y la construcción de las imágenes de contenedor.
>
> La cobertura de pruebas DEBE medirse e informarse en cada integración. Los porcentajes objetivo
> se fijan en el plan y se revisan según su viabilidad. Un umbral de cobertura solo se vuelve
> bloqueante mediante una decisión documentada. Ajustar un porcentaje no exime de las pruebas
> obligatorias.

### Principio VII. Despliegue y automatización (R16)

> Los entornos del proyecto son: desarrollo local, integración continua y demostración pública. El
> entorno de producción institucional queda pendiente de definición por la universidad.
>
> La demostración pública DEBE usar la misma definición de contenedores que el desarrollo local,
> salvo una justificación documentada en el plan. DEBE usar solo datos ficticios, DEBE conservar
> la base de datos y los documentos entre reinicios y despliegues, y DEBE contar con respaldos
> fuera de su servidor y con una restauración probada.
>
> La demostración pública puede alojarse en servicios con planes gratuitos, que no garantizan
> permanencia ni disponibilidad. NO DEBE presentarse como entorno de producción ni usarse con
> datos reales.

### Principio IX. Usabilidad y accesibilidad (R17)

> Las pantallas principales DEBEN cumplir, como meta verificable, el nivel AA de las Pautas de
> Accesibilidad para el Contenido Web (WCAG) 2.1, en particular: contraste suficiente, navegación
> completa con teclado, etiquetas en los campos de formulario y mensajes de error asociados a su
> campo. El cumplimiento DEBE verificarse con análisis automatizado y con revisión manual.

## 5. Cambios en "Aspectos pendientes de validación"

| N.º | Texto actual (resumen) | Después de la enmienda |
|-----|------------------------|------------------------|
| 1 | Hexagonal sobre DRF | **Se elimina**: resuelto en el Principio I |
| 2 | Mecanismo de autenticación | **Se reduce a**: "Integración con un sistema de identidad institucional (III): requiere autorización y documentación de la universidad." |
| 3 | Alcance y conservación de la auditoría | **Se reduce a**: "Plazo de conservación de la auditoría y de los respaldos (III, VII): pendiente de validación institucional." |
| 4 | Normativa no incorporada al repositorio | **Sin cambios en esta enmienda.** El reglamento ya está en `docs/normativa/`, así que podría cerrarse en una enmienda PATCH aparte si lo apruebas |
| 5 | Criterio de accesibilidad | **Se elimina**: resuelto en el Principio IX |
| 6 | Umbrales de calidad | **Se reduce a**: "Umbral de cobertura bloqueante (V): se activa solo con una decisión documentada sobre su viabilidad." |
| 7 | Destino de despliegue | **Se reduce a**: "Entorno de producción institucional (VII): lo define la universidad." |
| 8 | Aprobación de excepciones | **Sin cambios** |
| 9 | Sistemas externos | **Se reduce a**: "Contratos de integración de los sistemas reales (IV): dependen de la autorización, la documentación técnica y las credenciales de cada institución." |

Los aspectos normativos del reglamento (los 16 listados en spec.md, incluidos el 15, tratamiento
administrativo del segundo desaprobado, y el 16, trámite de título en tesis grupales) **no forman
parte de esta enmienda**: siguen pendientes según el Principio VIII.

## 6. Otros cambios que acompañarían la enmienda

- **Pie de versión**: `**Versión**: 1.1.0 | **Ratificada**: 2026-12-10 | **Última enmienda**:
  <fecha de aprobación>`.
- **Informe de impacto** (comentario al inicio del archivo): versión 1.0.0 → 1.1.0; principios
  ampliados I, III, IV, V, VII y IX; pendientes 1 y 5 eliminados; pendientes 2, 3, 6, 7 y 9
  reducidos.
- **Plantillas**: no requieren cambios. `tasks-template.md` ya declara las pruebas obligatorias, y
  la verificación "Constitution Check" del plan se genera desde la Constitución.
- **research.md y plan.md**: las siete decisiones dejarían de estar marcadas como "propuesta:
  requiere enmienda" y pasarían a citar el principio correspondiente.

## 7. Puntos que conviene decidir al revisar

1. **Porcentajes de cobertura**: esta propuesta los deja fuera de la Constitución (en el plan) para
   no exigir otra enmienda cada vez que se ajusten. La alternativa es fijarlos en el Principio V
   como objetivos no bloqueantes.
2. **Lista de los seis servicios simulados** en el Principio IV: se incluye porque el pendiente 9
   pide identificarlos. Si prefieres que la Constitución no enumere servicios concretos, se puede
   dejar solo la regla del adaptador y mantener la lista en research.md R12.
3. **Pendiente 4** (normativa en el repositorio): se puede cerrar en esta misma enmienda o en otra
   aparte.

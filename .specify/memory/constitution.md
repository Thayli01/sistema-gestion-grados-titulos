<!--
Informe de impacto de sincronización (Sync Impact Report)
- Cambio de versión: 1.0.0 → 1.1.0 (MINOR: se amplían principios existentes con reglas
  verificables; no se elimina ni se redefine ningún principio; el stack del Principio II no cambia)
- Fecha de la enmienda: 2026-12-11 (aprobada por el equipo a partir de la propuesta
  .specify/memory/propuesta-enmienda-1.1.0.md, con ajustes)
- Principios ampliados:
  I. Arquitectura modular: dominio sin Django ni DRF, acceso por puertos, prueba del límite (R2)
  III. Seguridad: sesión con cookie de primera parte, CSRF, rol activo (R3); auditoría de solo
       inserción, operaciones mínimas auditadas y datos prohibidos (R10)
  IV. Integraciones: adaptador propio por integración real; dominio desacoplado (R12)
  V. Calidad: pruebas obligatorias; verificaciones mínimas antes de integrar; cobertura medida e
     informada, sin porcentajes en esta constitución (R13)
  VII. Despliegue: entornos; demostración pública con datos ficticios, persistencia, respaldos
       externos y restauración probada (R16)
  IX. Accesibilidad: meta WCAG 2.1 AA (R17)
- Aspectos pendientes de validación:
  eliminados: 1 (hexagonal sobre DRF), 4 (normativa en el repositorio: ya está en
  docs/normativa/), 5 (accesibilidad), 6 (umbrales de calidad: los porcentajes quedan en
  research.md R13 y plan.md)
  reducidos: 2 (identidad institucional), 3 (conservación de la auditoría), 7 (producción
  institucional; frecuencia y retención de respaldos), 9 (contratos de sistemas reales)
  sin cambios: 8 (aprobación de excepciones)
  La lista se renumera (1–6).
- Detalles que se mantienen fuera de la constitución (research.md y plan.md): nombres de capas y
  carpetas, librerías y herramientas, porcentajes de cobertura, proveedor y opción de despliegue,
  lista de los seis servicios simulados (R12).
- Plantillas:
  ✅ .specify/templates/tasks-template.md: ya declara las pruebas obligatorias (Principio V)
  ✅ .specify/templates/plan-template.md: sin cambios; "Constitution Check" se genera desde este
     archivo
  ✅ .specify/templates/spec-template.md: sin cambios
  ⚠ .specify/templates/commands/: no existe en este proyecto
- Documentos de la funcionalidad 001 actualizados: research.md (R2, R3, R10, R12, R13, R16 y R17
  dejan de ser propuestas) y plan.md (Constitution Check)
- Decisiones posteriores aprobadas el 2026-12-11, coherentes con esta versión y sin cambiar su
  texto:
  · Auditoría sin direcciones IP (research R10, data-model RegistroAuditoria): aplica el Principio
    III, que limita los datos personales a los necesarios para identificar la acción. Solo se
    incorporarían ante una justificación institucional o normativa, mediante nueva decisión.
  · spec.md FR-030 incluye el servicio de personal docente, alineado con research R12.
- Fechas: ratificación original de la versión 1.0.0 el 2026-12-10; enmienda 1.1.0 el 2026-12-11.
- Se mantienen pendientes, sin resolver aquí: los 16 aspectos normativos de spec.md (incluidos el
  tratamiento administrativo del segundo desaprobado, Art. 45, y el trámite del título en tesis
  grupal) y los 6 aspectos pendientes de esta constitución.
- TODOs diferidos: ver "Aspectos pendientes de validación"
-->

# Constitución del Sistema de Grados y Títulos (UNSCH)

## Principios fundamentales

### I. Arquitectura modular y separación de responsabilidades

El sistema deberá desarrollarse mediante una arquitectura de monolito modular. Cada módulo tendrá
responsabilidades claramente delimitadas y deberá evitar dependencias innecesarias con otros
módulos.

Se utilizará una organización basada en principios de arquitectura hexagonal, separando la lógica
del negocio de los mecanismos de infraestructura y comunicación externa.

La solución estará dividida en frontend y backend, comunicados mediante una API REST.

La lógica del negocio de cada módulo (entidades, reglas y máquinas de estado del procedimiento)
DEBE residir en una capa de dominio que no dependa de Django ni de Django REST Framework.

Los casos de uso DEBEN acceder a la persistencia, a los servicios externos, al reloj y a las
notificaciones únicamente a través de puertos (interfaces internas) implementados por adaptadores.
El ORM, los serializadores y las vistas pertenecen a las capas de infraestructura y de API.

Una prueba automatizada DEBE verificar que las capas de dominio y de aplicación no importan Django
ni Django REST Framework.

Los módulos de mantenimiento simple, como los catálogos, PUEDEN usar una versión simplificada sin
capa de dominio propia, siempre que el plan lo justifique.

### II. Tecnologías establecidas

Las tecnologías principales del proyecto serán:

- Frontend: React, Vite y TypeScript.
- Backend: Python y Django REST Framework.
- Base de datos: PostgreSQL.
- Caché: Redis.
- Contenedores: Docker.
- Integración y despliegue continuo: GitHub Actions.

La incorporación de nuevas tecnologías deberá justificarse por una necesidad concreta del sistema
y no deberá generar complejidad innecesaria.

### III. Seguridad y protección de la información

El sistema deberá aplicar autenticación y autorización basadas en roles y permisos.

Cada usuario tendrá acceso únicamente a las funcionalidades y datos necesarios para cumplir sus
responsabilidades.

Las operaciones relevantes deberán mantener registros de auditoría que permitan identificar quién
realizó una acción y cuándo la realizó.

Los documentos y datos personales deberán protegerse frente a accesos no autorizados.

Las credenciales, claves y configuraciones sensibles deberán gestionarse mediante variables de
entorno y mecanismos seguros de almacenamiento.

**Autenticación y rol activo.** La autenticación DEBE basarse en sesiones gestionadas por el
servidor, con una cookie HttpOnly, de primera parte respecto del frontend (mismo origen o mismo
sitio), y con protección CSRF en toda solicitud que modifique datos. Fuera del desarrollo local, el
sistema DEBE servirse por HTTPS y la cookie DEBE marcarse como Secure. NO DEBEN usarse cookies con
`SameSite=None` entre dominios distintos.

Un usuario con varios roles DEBE actuar con un único rol activo a la vez. El rol activo DEBE
validarse en cada solicitud y registrarse en la auditoría de cada acción.

**Auditoría.** El registro de auditoría DEBE ser de solo inserción, y la base de datos DEBE impedir
su modificación y su eliminación.

DEBEN auditarse al menos: el inicio y el cierre de sesión, los accesos denegados, los cambios de rol
activo, las transiciones de etapa, el registro de recepciones físicas, la carga y la descarga de
documentos, las observaciones, los dictámenes, las calificaciones, las decisiones y los cambios en
catálogos, usuarios y roles. Cada registro DEBE identificar al usuario, su rol activo, la acción,
la entidad afectada y la fecha y hora.

La auditoría NO DEBE almacenar contraseñas (ni en texto ni cifradas), tokens, identificadores de
sesión, claves CSRF, el contenido de los documentos ni datos personales que no sean necesarios para
identificar la acción.

El plazo de conservación de la auditoría está pendiente de validación institucional. Mientras no se
defina, los registros no se eliminan. Esta conservación es provisional y no constituye una política
de conservación indefinida.

### IV. Integraciones mediante adaptadores

Las conexiones con sistemas externos deberán implementarse mediante interfaces y adaptadores
independientes.

Durante el desarrollo se utilizarán servicios simulados (Mock APIs) con datos ficticios para
demostrar la interoperabilidad.

La arquitectura deberá permitir incorporar posteriormente conexiones reales con los sistemas
institucionales de la UNSCH, siempre que se disponga de autorización, documentación técnica y
credenciales correspondientes.

El sistema no deberá depender directamente de las bases de datos internas de otras instituciones
o sistemas.

Cada integración con un sistema real DEBE implementarse con su propio adaptador, que resuelva la
correspondencia de datos, la autenticación y el manejo de errores según el contrato de integración
que defina la institución, y DEBE contar con pruebas de contrato. Sustituir un servicio simulado por
uno real NO DEBE tratarse como un simple cambio de configuración.

El dominio de negocio DEBE mantenerse desacoplado de los detalles técnicos de cada sistema externo
(dirección, puerto de red, protocolo y formato de datos): depende solo de los puertos internos que
implementan los adaptadores.

### V. Calidad y pruebas del software

Cada funcionalidad deberá contar con criterios de aceptación verificables.

Se deberán implementar pruebas unitarias para la lógica del negocio y pruebas de integración para
los componentes que interactúan entre sí.

Los cambios deberán someterse a verificaciones automatizadas antes de integrarse a la rama
principal.

El código deberá mantener una estructura comprensible, nombres descriptivos y documentación cuando
sea necesaria.

DEBEN existir pruebas automatizadas para cada regla de negocio derivada de la normativa, para cada
caso de uso y para cada adaptador de integración, incluidos sus casos de error y de servicio no
disponible. Estas pruebas son condición para integrar cambios a la rama principal.

Antes de integrar a la rama principal DEBEN ejecutarse, como mínimo: el análisis estático del
código, la verificación de tipos, las pruebas automatizadas, la detección de migraciones de base de
datos pendientes y la construcción de las imágenes de contenedor.

La cobertura de pruebas DEBE medirse e informarse en cada integración. Ningún objetivo de cobertura
exime de las pruebas obligatorias.

### VI. Gestión de caché

Redis se utilizará para almacenar temporalmente información de consulta frecuente que no cambie
constantemente.

Cada elemento almacenado deberá contar con un tiempo de expiración (TTL) y una estrategia de
invalidación cuando corresponda.

La caché no deberá considerarse la fuente principal de información ni utilizarse para sustituir la
persistencia en PostgreSQL.

No se almacenará información sensible en caché sin una justificación y medidas de protección
adecuadas.

### VII. Despliegue y automatización

El sistema deberá poder ejecutarse mediante Docker para mantener entornos reproducibles.

Se utilizará GitHub Actions para automatizar las pruebas, verificaciones y procesos de construcción
y despliegue.

Las configuraciones específicas de cada entorno deberán mantenerse separadas del código fuente.

Las migraciones de base de datos deberán gestionarse de forma controlada.

Los entornos del proyecto son: desarrollo local, integración continua y demostración pública. El
entorno de producción institucional queda pendiente de definición por la universidad.

La demostración pública DEBE usar la misma definición de contenedores que el desarrollo local,
salvo una justificación documentada en el plan. DEBE usar solo datos ficticios y DEBE conservar la
base de datos y los documentos entre reinicios y despliegues.

La demostración pública, y todo entorno posterior cuyos datos deban conservarse, DEBE contar con
respaldos externos a su servidor y con una restauración probada. La frecuencia y la retención de
los respaldos quedan pendientes de validación.

La demostración pública puede alojarse en servicios con planes gratuitos, que no garantizan
permanencia ni disponibilidad. NO DEBE presentarse como entorno de producción ni usarse con datos
reales.

### VIII. Trazabilidad del procedimiento institucional

Los procesos de obtención del grado académico de bachiller y del título profesional mediante tesis
deberán implementarse tomando como referencia la normativa institucional proporcionada.

Las etapas, responsables, requisitos y plazos deberán poder identificarse y seguirse dentro del
sistema.

Las disposiciones normativas ambiguas o contradictorias deberán documentarse como aspectos
pendientes de validación, sin asumir interpretaciones definitivas.

### IX. Usabilidad y accesibilidad

La interfaz deberá ser comprensible para estudiantes y personal administrativo.

Se deberá implementar un diseño adaptable a diferentes tamaños de pantalla.

Los formularios deberán proporcionar validaciones y mensajes claros para orientar al usuario
durante el registro y seguimiento de sus trámites.

Las pantallas principales DEBEN cumplir, como meta verificable, el nivel AA de las Pautas de
Accesibilidad para el Contenido Web (WCAG) 2.1, en particular: contraste suficiente, navegación
completa con teclado, etiquetas en los campos de formulario y mensajes de error asociados a su
campo. El cumplimiento DEBE verificarse con análisis automatizado y con revisión manual.

### X. Datos de demostración

Durante las pruebas y demostraciones se utilizarán datos ficticios o anonimizados.

No se incorporarán expedientes personales reales ni información institucional restringida sin
autorización expresa.

Los datos de demostración deberán permitir comprobar el funcionamiento de los procesos, las
notificaciones, los permisos y las integraciones simuladas.

## Aspectos pendientes de validación

Estos puntos no se resuelven en esta constitución. Se registran para aclararlos con el equipo antes
de las especificaciones y planes que dependan de ellos (Principio VIII):

1. **Identidad institucional (III):** la integración con un sistema de identidad de la universidad
   requiere autorización y documentación institucional.
2. **Conservación de la auditoría (III):** el plazo de conservación de los registros de auditoría
   debe validarlo la universidad.
3. **Respaldos (VII):** la frecuencia y la retención de los respaldos están pendientes de
   validación.
4. **Entorno de producción (VII):** el entorno de producción institucional lo define la
   universidad.
5. **Aprobación de excepciones (VI, X):** no se define quién aprueba guardar información sensible en
   caché ni quién otorga la "autorización expresa" para usar datos reales.
6. **Contratos de integración reales (IV):** dependen de la autorización, la documentación técnica
   y las credenciales de cada institución.

Las ambigüedades del reglamento de grados y títulos (`docs/normativa/`) se registran en la
especificación de cada funcionalidad, según el Principio VIII.

## Gobernanza

Esta constitución es la referencia principal para todas las etapas de Spec-Driven Development
(especificación, plan, tareas e implementación). Ante un conflicto con otra práctica o documento,
prevalece esta constitución.

- **Cumplimiento:** todo plan DEBE pasar la verificación "Constitution Check" contra los principios
  I–X. Las desviaciones DEBEN justificarse en la sección "Complexity Tracking" del plan.
- **Enmiendas:** las modificaciones DEBEN documentarse en este archivo con su justificación,
  actualizar el informe de impacto y propagarse a las plantillas de `.specify/templates/`.
- **Versionado:** se usa versionado semántico. MAJOR cuando se elimina o redefine un principio o se
  cambia el stack tecnológico; MINOR cuando se añade un principio o una sección; PATCH para
  aclaraciones y correcciones de redacción.
- **Aspectos pendientes:** cuando se resuelva un punto de "Aspectos pendientes de validación", la
  decisión DEBE incorporarse mediante una enmienda.

**Versión**: 1.1.0 | **Ratificada**: 2026-12-10 | **Última enmienda**: 2026-12-11

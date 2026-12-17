# Flujos de los procedimientos

Los estados y transiciones salen de las máquinas de estados del backend; el diseño completo está
en [data-model.md §5](../specs/001-gestion-grados-titulos/data-model.md). Convenciones:

- 🔒 = decisión de una autoridad: solo ocurre al **registrar** la decisión con su documento. El
  sistema nunca decide por la autoridad.
- «d.h.» = días hábiles, calculados con el catálogo de días no laborables.
- Todo expediente enviado queda en `PENDIENTE_RECEPCION_FISICA` hasta que Mesa de Partes registra
  la recepción del expediente físico (modalidad híbrida). Los plazos se cuentan desde esa
  recepción o desde el evento que fija el reglamento.

## 1. Grado académico de bachiller (Art. 10–12)

Fuente: `backend/modulos/bachiller/dominio/procedimiento.py`.

```text
BORRADOR ─(el estudiante envía con los requisitos completos)─▶ PENDIENTE_RECEPCION_FISICA
PENDIENTE_RECEPCION_FISICA ─(Mesa de Partes registra la recepción)─▶ EN_ESCUELA
EN_ESCUELA ─(el Director deriva)─▶ EN_COMISION
EN_COMISION ─(observa)─▶ OBSERVADO ─(el estudiante subsana)─▶ EN_COMISION
EN_COMISION ─🔒 dictamen─▶ DICTAMINADO
DICTAMINADO ─(el Director eleva)─▶ EN_FACULTAD
EN_FACULTAD ─🔒 acto administrativo de la Facultad─▶ EN_UNIDAD_CGT
EN_UNIDAD_CGT ─(observa)─▶ OBSERVADO_UNIDAD ─(subsana)─▶ EN_UNIDAD_CGT
EN_UNIDAD_CGT ─🔒 conformidad─▶ EN_CONSEJO_UNIVERSITARIO
EN_CONSEJO_UNIVERSITARIO ─🔒 acuerdo─▶ GRADO_CONFERIDO | DENEGADO
```

| Etapa | Responsable | Plazo |
|---|---|---|
| Recepción física | Mesa de Partes | — |
| Escuela | Director de Escuela | 5 d.h. (Art. 11), sin vencimiento calculado: el reglamento no fija desde qué evento (aspecto 17) |
| Comisión dictaminadora | Comisión | 5 d.h. desde la derivación (`BAC_COMISION`) |
| Facultad | Decano / Personal administrativo | 7 d.h. desde la elevación (`BAC_FACULTAD`, Art. 12) |
| Unidad de Certificación, Grados y Títulos | Unidad CGT | Remite a su propio reglamento (aspecto 9) |
| Consejo Universitario | Registro por la Unidad CGT | — |

Con un resultado desfavorable del dictamen, del acto de Facultad o de la revisión de la Unidad,
la decisión queda registrada y el estado no cambia: el reglamento no dice qué sigue.

## 2. Título profesional mediante tesis (Art. 13–48 y 73–75)

Un solo expediente de titulación con cuatro subprocesos que se abren en orden. El estado general
cambia solo como efecto de una transición de subproceso.

```text
PROYECTO ──▶ EJECUCION ──▶ SUSTENTACION ──▶ TRAMITE_TITULO (uno por integrante) ──▶ CONCLUIDO
```

### 2.1 Proyecto de tesis (Art. 14–22)

Fuente: `backend/modulos/titulacion/proyecto/dominio/maquina.py`.

```text
BORRADOR ─(envía)─▶ PENDIENTE_RECEPCION_FISICA ─(Mesa de Partes)─▶ PROYECTO_RECIBIDO
PROYECTO_RECIBIDO ─🔒 nominación del jurado (Decano o Director)─▶ PROYECTO_EN_REVISION
PROYECTO_EN_REVISION ─(el jurado observa, ronda ≤ 2)─▶ PROYECTO_OBSERVADO
PROYECTO_OBSERVADO ─(el tesista levanta, 7 d.h.)─▶ PROYECTO_EN_REVISION
PROYECTO_EN_REVISION ─🔒 dictamen favorable─▶ PROYECTO_APROBADO
PROYECTO_APROBADO ─🔒 acto de inscripción─▶ INSCRITO   (abre EJECUCION)
```

Reglas: hasta dos integrantes si la escuela admite tesis grupal; grado de bachiller verificado en
el registro académico simulado; elegibilidad del asesor y del jurado según el servicio de
personal docente simulado; jurado de tres miembros; no se admite una tercera ronda de
observaciones (aspecto 4). El dictamen del jurado no calcula vencimiento (aspecto 3).

### 2.2 Ejecución e informe final (Art. 24–26)

Fuente: `backend/modulos/titulacion/ejecucion/dominio/maquina.py`.

```text
EN_EJECUCION ─(presenta la tesis concluida)─▶ PENDIENTE_RECEPCION_FISICA
PENDIENTE_RECEPCION_FISICA ─(Mesa de Partes)─▶ TESIS_RECIBIDA
TESIS_RECIBIDA ─(la Facultad remite al jurado, 5 d.h.)─▶ TESIS_EN_REVISION
TESIS_EN_REVISION ─(observa, ronda ≤ 2)⇄ TESIS_OBSERVADA          [dictamen 15 d.h.]
TESIS_EN_REVISION ─🔒 aprobación─▶ TESIS_APROBADA   (abre SUSTENTACION)
```

La verificación de originalidad se registra con el servicio simulado, sin calificar el porcentaje
(aspecto 19).

### 2.3 Sustentación (Art. 28–45)

Fuente: `backend/modulos/titulacion/sustentacion/dominio/maquina.py` y `calificacion.py`.

```text
EXPEDITO_SUSTENTACION ─(solicita)─▶ PENDIENTE_RECEPCION_FISICA ─(Mesa)─▶ POR_PROGRAMAR
POR_PROGRAMAR ─(el Decano programa)─▶ SUSTENTACION_PROGRAMADA
SUSTENTACION_PROGRAMADA ─(cierre de la calificación)─▶ APROBADO | APROBADO_CON_OBSERVACIONES
                                                       | DESAPROBADO | REQUIERE_NUEVO_PROYECTO
APROBADO_CON_OBSERVACIONES ─(conformidad del jurado a la subsanación, 15 d.h.)─▶ APROBADO
DESAPROBADO (1.er intento) ─(el Decano programa nueva fecha)─▶ SUSTENTACION_PROGRAMADA
APROBADO ─🔒 acto resolutivo + URL del repositorio─▶ SUSTENTACION_CONCLUIDA
          (abre un TRAMITE_TITULO por integrante)
```

Reglas de la calificación:

- Programación con menos de 7 d.h. de anticipación: se permite con la advertencia del Art. 38.
- Cada miembro del jurado registra su nota vigesimal (Art. 41); el presidente cierra la
  calificación. Nota final = promedio con redondeo de la mitad hacia arriba (Art. 42); el
  resultado sigue los rangos del Art. 43.
- **Oportunidad**: registrar y cerrar las calificaciones solo es posible desde la fecha y hora
  programadas, comparadas en hora de Lima. Antes, la API responde `409 SUSTENTACION_NO_REALIZADA`
  y el formulario aparece deshabilitado. El sistema no registra el fin del acto público (Art.
  39–40); es una limitación conocida.
- Segundo desaprobado (Art. 45): se registra `REQUIERE_NUEVO_PROYECTO` como resultado académico;
  el sistema no cierra ni crea expedientes (aspecto 15).

### 2.4 Trámite del título (Art. 73–75), uno por integrante

Fuente: `backend/modulos/titulacion/tramite_titulo/dominio/maquina.py`.

```text
BORRADOR ─(envía con requisitos)─▶ PENDIENTE_RECEPCION_FISICA ─(Mesa)─▶ EN_DECANATO
EN_DECANATO ─(el Decano deriva, 5 d.h., Art. 74)─▶ EN_COMISION
EN_COMISION ⇄ OBSERVADO;  EN_COMISION ─🔒 dictamen─▶ EN_FACULTAD
EN_FACULTAD ─🔒 acto administrativo─▶ EN_UNIDAD_CGT ⇄ OBSERVADO_UNIDAD
EN_UNIDAD_CGT ─🔒 conformidad─▶ EN_CONSEJO_UNIVERSITARIO
EN_CONSEJO_UNIVERSITARIO ─🔒 acuerdo─▶ TITULO_CONFERIDO | DENEGADO
```

Se precargan el acta de sustentación, la URL del repositorio y el grado de bachiller. El requisito
f) del Art. 73 no se precarga (aspecto 18). Cuando concluyen los trámites de todos los
integrantes, el expediente pasa a `CONCLUIDO`.

## 3. Plazos y alertas

La tarea `revisar_plazos` (cada hora, servicio `programador`) calcula los vencimientos en días
hábiles, registra alertas «por vencer» y «vencido» y notifica al responsable **una sola vez por
alerta**. Nunca cambia el estado de un expediente. Los parámetros de plazo se congelan al crear
cada expediente: cambiarlos solo afecta a los expedientes nuevos.

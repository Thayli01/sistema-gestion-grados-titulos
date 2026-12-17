# Actores y permisos

Fuente: `backend/modulos/identidad/dominio/permisos.py`. Diseño: research R3 (rol activo) y R4
(modelo de permisos).

## Cómo se decide un permiso

Una acción se permite solo si se cumplen **las tres** condiciones:

1. La asignación de rol del usuario está **vigente** y es su **rol activo**.
2. El rol tiene la **acción general** (matriz de abajo).
3. Si la acción es sobre un expediente, este está dentro del **ámbito** de la asignación.

Además, en cada etapa la **máquina de estados** del procedimiento decide qué rol concreto puede
ejecutar cada transición ([flujos.md](flujos.md)). La máquina se evalúa además de la matriz, nunca
en su lugar. Un acceso denegado responde `403` y queda en la auditoría.

## Matriz de acciones por rol

| Acción | Estudiante | Mesa de Partes | Personal adm. | Director | Comisión | Decano | Asesor | Jurado | Unidad CGT | Administrador |
|---|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|
| Consultar expediente | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ (solo lectura) |
| Crear expediente | ✔ | | | | | | | | | |
| Adjuntar documento | ✔ | | | | | | | | | |
| Enviar expediente | ✔ | | | | | | | | | |
| Subsanar observación | ✔ | | | | | | | | | |
| Registrar recepción física | | ✔ (exclusiva) | | | | | | | | |
| Revisar documentación | | | ✔ (exclusiva) | | | | | | | |
| Registrar observación | | | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | |
| Registrar decisión | | | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | |
| Transitar etapa | | | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | |
| Administrar catálogos | | | | | | | | | | ✔ |
| Administrar usuarios | | | | | | | | | | ✔ |
| Consultar auditoría | | | | | | | | | | ✔ |

El Personal administrativo registra las decisiones de la autoridad competente con su documento
emitido; **nunca las emite**. Qué tipos de decisión registra y en qué estados lo indica cada
procedimiento.

## Ámbito de cada rol

| Rol | Ámbito |
|---|---|
| Administrador, Unidad CGT | Institucional (todos los expedientes) |
| Decano, Mesa de Partes, Personal administrativo, Comisión dictaminadora | Su facultad |
| Director de Escuela | Su escuela |
| Estudiante | Expedientes de los que es integrante |
| Asesor, Jurado | Solo los expedientes en los que está designado |

## Varios roles por persona

Una persona puede tener varios roles; por ejemplo, Mesa de Partes y Personal administrativo
(cuenta de demostración 90000008). Después de iniciar sesión elige el rol activo y puede
cambiarlo desde la cabecera. Los permisos de cada rol se mantienen separados y la auditoría
registra con qué rol se hizo cada acción. Si un administrador revoca el rol activo de un usuario,
su siguiente acción le pide elegir otro rol. El sistema no permite revocar el único rol de
administrador activo.

## Presentación en el frontend

`frontend/src/app/perfiles.ts` define, solo para la presentación, el título del panel, el nombre
de la bandeja y los «pendientes de su etapa» de cada rol. `frontend/src/app/menu.ts` muestra cada
opción según las `acciones` de la sesión. Ninguno de los dos agrega permisos: la API vuelve a
comprobarlos en cada solicitud.

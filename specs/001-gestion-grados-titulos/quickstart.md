# Quickstart: validación de extremo a extremo

**Fase**: 1 | **Fecha**: 2026-12-10 | **Plan**: [plan.md](plan.md)

Guía para comprobar que la funcionalidad cumple la especificación. No contiene código de
implementación: los comandos indicados existirán cuando se ejecuten las tareas de
`/speckit-tasks` y `/speckit-implement`. Los endpoints están en
[contracts/api-sistema.yaml](contracts/api-sistema.yaml); las entidades y estados, en
[data-model.md](data-model.md).

## Requisitos previos

- Docker Engine con Docker Compose v2.
- Git.
- Puertos libres: 8080 (aplicación), 5432 (PostgreSQL, solo desarrollo).
- Opcional, para trabajar fuera de contenedores: Python 3.12 y Node.js 24 LTS.

## Puesta en marcha

```bash
cp .env.example .env                 # completar las claves; .env no se versiona
docker compose up -d --build         # proxy, frontend, backend, programador, mock-servicios, postgres, redis
docker compose exec backend python manage.py migrate
docker compose exec backend python manage.py cargar_demo   # datos ficticios (Principio X)
```

Resultado esperado: `http://localhost:8080` muestra el inicio de sesión. `docker compose ps`
muestra los siete servicios en estado `running`/`healthy`.

## Usuarios de demostración

`cargar_demo` crea una cuenta por rol, todas con datos ficticios y la clave indicada en
`.env.example`. Incluye una persona con los roles Mesa de Partes y Personal administrativo, para
validar FR-026b. También crea una facultad con dos escuelas (una admite tesis grupal y otra no),
feriados de ejemplo y expedientes en distintas etapas, incluidos vencidos.

## Pruebas automatizadas

```bash
docker compose exec backend pytest                     # unitarias, integración y contrato
docker compose exec backend pytest tests/unit          # reglas de dominio, sin base de datos
docker compose exec frontend npm test                  # componentes y formularios
docker compose exec backend ruff check . && docker compose exec backend mypy
docker compose exec frontend npm run lint && docker compose exec frontend npm run typecheck
```

Resultado esperado: todas las pruebas obligatorias de research R13 pasan (reglas de negocio, casos
de uso e integraciones, incluidos sus errores). La cobertura se informa como referencia frente a
los objetivos de R13, que no bloquean mientras no se confirme su viabilidad. Las mismas
verificaciones corren en GitHub Actions en cada pull request.

## Escenarios de validación manual

Para simular el paso del tiempo, el entorno de desarrollo permite fijar la fecha del sistema:
`docker compose exec backend python manage.py fijar_fecha 2027-03-15` (solo con
`ENTORNO=desarrollo`), seguido de `python manage.py revisar_plazos`.

| # | Historia | Pasos | Resultado esperado |
|---|----------|-------|--------------------|
| V1 | US1 | Como estudiante, crear solicitud de bachiller, adjuntar requisitos y enviar sin el recibo de pago | Se rechaza y se indica el requisito faltante (Art. 10 b) |
| V2 | US1 | Completar y enviar | Estado "Pendiente de recepción física"; el estudiante ve la instrucción de acudir a mesa de partes |
| V3 | US1, FR-006a | Como Mesa de Partes, registrar recepción con número oficial, fecha y constancia | Pasa a "En Escuela"; el estudiante ve el número oficial; la etapa tiene fecha de inicio igual a la fecha oficial |
| V4 | US1 | Director deriva; Comisión observa; estudiante subsana; Comisión emite dictamen; Director eleva; Personal administrativo registra el acto de Facultad; Unidad CGT registra conformidad y acuerdo de CU | Estado final "Grado conferido"; el historial muestra cada etapa con responsable y fecha |
| V5 | US2 | Como Director de la Escuela A, abrir un expediente de la Escuela B | 403 y registro de acceso denegado en la auditoría |
| V6 | US2, FR-026a | Como usuario con solo Personal administrativo, intentar registrar una recepción física | La opción no aparece y la API responde 403 |
| V7 | US2, FR-026b | Con la persona de doble rol, registrar una recepción (rol Mesa de Partes), cambiar de rol y registrar una revisión | La auditoría muestra ambas acciones con su rol |
| V8 | US2 | Cambiar el plazo `BAC_COMISION` de 5 a 6 días y crear un expediente nuevo | El nuevo usa 6; los expedientes en curso conservan 5 |
| V9 | US3 | Registrar proyecto con segundo integrante en la escuela que admite tesis grupal; intentar en la otra | Se acepta en la primera; en la segunda se rechaza con un mensaje claro |
| V10 | US3 | Nominar jurado con 2 miembros, o sin el asesor | Se rechaza (Art. 16) |
| V11 | US3 | Jurado registra 2 rondas de observaciones e intenta una tercera | La tercera se rechaza con `MAXIMO_RONDAS_OBSERVACION` |
| V12 | US4 | Fijar la fecha 2 días hábiles antes de un vencimiento y ejecutar `revisar_plazos` dos veces | El responsable recibe una sola notificación "por vencer" |
| V13 | US4 | Fijar la fecha después del vencimiento | La etapa aparece "vencida"; el estado del expediente no cambia |
| V14 | US4, SC-004 | Calcular un plazo de 15 días hábiles que cruza un feriado de la demo | El vencimiento coincide con el cálculo manual |
| V15 | US5 | Programar sustentación con menos de 7 días hábiles de anticipación | Se programa con la advertencia del Art. 38 |
| V16 | US5, SC-005 | Registrar notas 15, 16, 16 y cerrar; repetir con 16, 17, 17 | 16 "Aprobado"; 17 "Aprobado con mención honrosa" |
| V17 | US5 | Registrar resultado desaprobado dos veces | Tras el segundo, el expediente indica "Requiere nuevo proyecto" |
| V18 | US6 | Crear solicitud de título desde una tesis aprobada | Acta, resolución y URL del repositorio aparecen precargadas |
| V19 | US6 | Usar un egresado sin inscripción en el registro nacional simulado | Se marca el requisito g) del Art. 73 como no cumplido |
| V20 | Edge case | Detener `mock-servicios` y verificar un recibo | El documento queda "verificación pendiente" y se puede reintentar; no se pierde el expediente |
| V21 | FR-032 | Repetir V1–V3 en un teléfono o con el navegador a 375 px de ancho | Todas las pantallas son usables sin desplazamiento horizontal |

## Verificación de la Constitución

- **Principio I**: `pytest tests/arquitectura` falla si `dominio/` o `aplicacion/` importan
  Django o DRF.
- **Principio VI**: `docker compose exec redis redis-cli --scan` solo muestra claves de
  catálogos, y todas tienen TTL (`redis-cli ttl <clave>` > 0).
- **Principio III**: un `UPDATE` o `DELETE` manual sobre la tabla de auditoría en PostgreSQL falla.
- **Principio X**: `cargar_demo` no lee ningún archivo externo; todos sus datos son generados.

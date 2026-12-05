# Plan: Spec 010 — Varias cuentas del titular

## Arquitectura

- FastAPI añade `POST /api/cuentas` y `GET /api/cuentas`, ambos bajo la sesión actual.
- `ClientePey` registra cuentas y consulta su estado; al crear QR recibe opcionalmente `bankAccountId`.
- El almacén persiste `id` de pey, negocio propietario, alias, banco, últimos cuatro dígitos y estado. Nunca persiste la CLABE.
- La web añade alta/listado real de cuentas y un selector en el teclado de cobro. La selección viaja solo al servidor.
- La migración 0007 añade la tabla privada con RLS y sin privilegios para roles públicos.

## Decisiones

- pey no expone un endpoint de listado; se guarda cada ID recibido al registrar la cuenta y se consulta por ID para refrescar el estado.
- Las cuentas se registran bajo el titular de la llave API de pey; soporte para CLABEs independientes por negocio requiere una capacidad del proveedor aún no disponible.
- La cuenta activa se verifica otra vez antes de crear el QR para no dirigir un pago a un destino pendiente o fallido.
- Se conserva la compatibilidad con clientes anteriores que no envían cuenta mientras el negocio todavía no tenga registros.
- La CLABE se valida (18 dígitos y dígito verificador) antes de enviarla, y los errores externos se normalizan para no filtrar datos.
- No se añade selector de banco externo ni dependencia nueva: el dueño escribe el nombre del banco para mostrarlo.

## Validación

- Pruebas API para sesión, validación, privacidad, aislamiento por negocio, estados y propagación de `bankAccountId`.
- Pruebas web Chromium/WebKit para alta, listado, selector y payload de cobro.
- Suite backend y pruebas de la web; `ruff check` y `ruff format --check`.
- Guía manual en `docs/qa/` con alta, selector, cobro de $0.01, Android e iPhone. El pago real requiere ejecución humana desde una app bancaria.
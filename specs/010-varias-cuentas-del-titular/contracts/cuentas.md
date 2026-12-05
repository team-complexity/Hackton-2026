# Contrato web–backend: cuentas de recepción

Todas las rutas requieren la cookie de sesión existente, responden `Cache-Control: no-store` y pasan la protección de origen aplicable. La web nunca llama a pey.

## `POST /api/cuentas`

Registra una CLABE bajo la llave del servidor. Cuerpo estricto:

```json
{
  "alias": "Sucursal Centro",
  "banco": "Banco de prueba",
  "nombre_titular": "Titular de prueba",
  "clabe": "CLABE_DE_PRUEBA_DE_18_DIGITOS",
  "tipo_titular": "BUSINESS"
}
```

`tipo_titular` es `BUSINESS` o `PERSON`. El servidor valida 18 dígitos y dígito verificador; envía a pey `alias`, `name`, `clabe` y `entity`. Responde `201` con `{ "id", "alias", "banco", "ultimos4", "estado" }`. La CLABE y el nombre legal no aparecen en la respuesta ni se guardan.

Errores: `401` sin sesión, `403` origen inválido, `422` datos inválidos, `429` demasiados intentos, `502` rechazo/error del proveedor y `503` fallo de almacenamiento. Los mensajes nunca repiten la CLABE ni el cuerpo de pey.

## `GET /api/cuentas`

Refresca cada estado consultando `GET /bank-account/{id}` y devuelve `{ "cuentas": [...] }`, con objetos que contienen exclusivamente `id`, `alias`, `banco`, `ultimos4` y `estado`. `SIN_VERIFICAR` significa que pey no pudo confirmar el estado. Errores de proveedor no convierten una cuenta en activa.

## `POST /api/cobros`

Se agrega `cuenta_bancaria_id` opcional al cuerpo existente. Si el negocio tiene cuentas registradas, el ID es obligatorio y debe identificar una de sus cuentas en estado activo. pey recibe su ID como `bankAccountId`. Si no hay cuentas registradas, se conserva la solicitud sin ese campo para compatibilidad.
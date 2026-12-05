# Spec 010: Varias cuentas del titular

**Función:** F-11 · **Épica:** #1 · **Dependencia:** N-11 · **Área:** frontend y backend

## Objetivo

El dueño puede registrar sus cuentas bancarias, ver su estado y elegir cuál recibirá cada cobro CoDi.

## Historias

### H1: Registrar y consultar mis cuentas

Como dueño del negocio, quiero registrar una cuenta propia y ver las cuentas que ya registré para saber dónde recibiré los pagos.

**Criterios de aceptación**

1. La sesión debe ser válida para registrar o consultar cuentas; cada registro queda asociado al negocio autenticado.
2. El alta solicita alias, banco, nombre del titular, tipo de titular y CLABE. La CLABE se valida antes de llamar a pey.
3. La CLABE se envía únicamente desde el backend a pey. No se guarda, devuelve, registra, ni persiste en el navegador; se conserva solo el ID de pey y metadatos no sensibles (alias, banco, últimos cuatro dígitos y estado).
4. El listado devuelve solo cuentas del negocio autenticado. Su estado se refresca con `GET /bank-account/{id}`; la respuesta pública nunca contiene CLABE ni nombre legal.
5. Se muestran los estados de pey `PENDING`, `PROCESSING`, `ACTIVE` y `ERROR`; si no se puede verificar el proveedor, se muestra `SIN_VERIFICAR`. Solo `ACTIVE` se puede seleccionar para cobrar.
6. La llave actual de pey está vinculada al titular que esta función puede registrar; registrar CLABEs de otros titulares queda fuera de alcance hasta que pey habilite cuentas por negocio.

### H2: Elegir cuenta para el cobro

Como dueño, quiero seleccionar la cuenta destino en la pantalla de cobro para que ese QR de CoDi deposite en ella.

**Criterios de aceptación**

1. El teclado muestra las cuentas registradas y un selector accesible para elegir una activa.
2. La web envía el ID elegido al backend en el mismo `POST /api/cobros`; nunca habla directamente con pey.
3. El backend comprueba que la cuenta pertenece al negocio y sigue `ACTIVE` antes de crear el QR; pey recibe ese ID como `bankAccountId`.
4. Un ID ajeno, inexistente o no activo no crea un cobro.
5. Si el negocio no ha registrado cuentas, se mantiene el flujo previo de pey sin `bankAccountId` para compatibilidad. Si ya hay registros, cada cobro debe elegir una cuenta activa.

## Alcance y privacidad

- El backend es el único componente que conoce la llave de pey y la CLABE durante el alta.
- pey recibe `alias`, `name`, `clabe` y `entity`; `taxId` es opcional y no se solicita en este flujo.
- La pantalla muestra alias, banco, últimos cuatro dígitos y estado. No se ofrece edición ni eliminación en esta entrega.
- Los estados se actualizan consultando el endpoint oficial de pey por ID, ya que el proveedor no ofrece un endpoint de listado.
- Las pruebas automáticas usan pey simulado; la prueba con dinero real es manual, por $0.01 MXN, con cuenta propia y autorización de Hugo.

## Resultado medible

- Un negocio puede registrar una CLABE válida y verla enmascarada; una CLABE inválida no produce llamadas a pey.
- Una cuenta activa seleccionada llega como `bankAccountId` al QR; las cuentas de otro negocio y las no activas no generan QR.
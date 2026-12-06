# Contrato: páginas de regreso del enlace de pago

## 1. Propósito

pey manda al cliente a `successUrl` cuando paga el enlace y a `backUrl` cuando lo deja sin pagar. Las dos son páginas de PAGO FÁCIL que **no cambian ningún cobro** (principio I).

## 2. Requisitos

RF-077, RF-084.

## 3. Archivos

Servidos por el mismo backend desde `web/` (DP-10), sin JavaScript y sin datos del cobro:

| Ruta | Título | Texto |
|---|---|---|
| `GET /pago-listo.html` | Listo | "Listo. El negocio recibirá la confirmación." |
| `GET /pago-sin-completar.html` | Pago sin completar | "El pago no se completó. Puedes volver a abrir el enlace que te mandaron." |

- Se ignoran los parámetros que pey agregue a la dirección.
- Se ven bien a 320 px y con zoom al 200 %; usan los estilos de la web.
- Responden 200 aunque el servidor no tenga llave de pey.
- La política de contenido (CSP) no cambia.

## 4. Lo que no hacen

- No consultan pey ni el almacén.
- No dicen el monto, el negocio ni el estado del cobro.
- No marcan nada como pagado: eso solo lo hacen el aviso firmado y la consulta del servidor ([webhook-pey-007.md](webhook-pey-007.md)).

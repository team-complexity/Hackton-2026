Closes: F-11 · Spec 010 (número de GitHub no proporcionado)

## Qué pedía el issue

Que el dueño vea sus cuentas bancarias y elija cuál recibirá cada cobro CoDi.

## Qué se hizo

Se añadió el alta y listado real de cuentas, estados, selector en el teclado de cobro y propagación del ID al backend/pey. Se agregó almacenamiento privado y migración 0007; la CLABE solo se transmite a pey y nunca se persiste ni se devuelve. La guía está en [docs/qa/guia-cuentas.md](../qa/guia-cuentas.md).

## Decisiones y por qué

pey no ofrece un endpoint de listado, por lo que se guardan los IDs devueltos al registrar y se refresca cada estado por ID. Solo se pueden elegir cuentas `ACTIVE` y pertenecientes al negocio autenticado. La API actual de pey asocia las cuentas al titular de su llave; soportar CLABEs independientes por negocio requiere una capacidad del proveedor que aún no está disponible. Se mantuvo la CSP estricta usando una plantilla HTML para el selector.

## Cómo probarlo

```text
uv run --directory backend pytest tests/test_almacen.py tests/test_cuentas_bancarias.py -q
uv run --directory backend pytest ..\web\tests\test_cuentas_web.py -q
uv run --directory backend pytest ..\web\tests\test_animacion.py -k archivo -q
uv run --directory backend pytest ..\web\tests\test_demos_web.py ..\web\tests\test_panel_navegacion.py -q
```

La QA automatizada usa pey simulado; backend: 338 pasaron y 51 se saltaron, web dirigida: 87 pasaron y 16 se saltaron. La suite web completa excedió el límite de ejecución y PostgreSQL no se probó por falta de `PRUEBAS_DATABASE_URL`. Revisar la guía para el cobro real de $0.01 y las comprobaciones en móvil.

## Qué quedó pendiente

No se ejecutó un pago real de $0.01 ni la comprobación en teléfonos: aunque Hugo autorizó la prueba, la sesión no tiene acceso verificado a una llave/cuenta pey real ni a una app bancaria. La PR requiere el número de GitHub del issue F-11; la compatibilidad con CLABEs de negocios distintos a los del titular de la llave también depende de pey.

## Antes de unir

- [ ] El CI está en verde.
- [ ] Revisé el diff: no hay llaves, `.env`, secretos ni datos bancarios reales.
- [x] Ninguna pantalla habla con pey directamente.
- [x] La guía QA está en `docs/qa/guia-cuentas.md`; la parte automatizada está ejecutada.
- [ ] Se demostró el cobro real de $0.01; queda pendiente la sesión con el titular en el entorno pey real.
# Tareas: Spec 010 — Varias cuentas del titular

- **Issue:** F-11 · Parte visual y de integración de N-11
- **Plan:** [plan.md](plan.md)
- **Contrato:** [contracts/cuentas.md](contracts/cuentas.md)

## Ejecución

1. Escribir primero pruebas API/web y observarlas fallar.
2. Implementar almacén, cliente pey y endpoints; ejecutar pruebas backend.
3. Implementar la pantalla y selector conectados; ejecutar pruebas web.
4. Completar guía QA y descripción de PR siguiendo `.github/pull_request_template.md`.

## Tareas

- [X] T001 [P] Añadir pruebas API de alta, privacidad, validación, estado y propiedad en `backend/tests/test_cuentas_bancarias.py`.
- [X] T002 [P] Añadir pruebas web de alta, listado y selección para cobro en `web/tests/test_cuentas_web.py` y retirar las aserciones demo de cuentas.
- [X] T003 Añadir modelo, operaciones de almacén y migración 0007 para cuentas bancarias sin CLABE.
- [X] T004 Implementar validación, alta/consulta segura en pey y rutas autenticadas de cuentas.
- [X] T005 Integrar la cuenta propietaria activa en la creación de QR y propagar `bankAccountId`.
- [X] T006 Implementar en la web el listado, formulario de alta y selector de cuenta de cobro.
- [X] T007 Actualizar simuladores y pruebas backend/web, READMEs y contrato de la API.
- [X] T008 Crear y ejecutar la QA automatizada; documentar el borrador de PR con la plantilla e indicar el estado del cobro real.
- [ ] T009 Ejecutar manualmente QA-010-08: cobrar $0.01 real desde CoDi y verificar el abono, con el titular de la llave pey.
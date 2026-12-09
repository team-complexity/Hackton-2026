---
tipo: guia
estado: aprobado
actualizado: 2026-12-09
etiquetas: [frontend, idiomas, textos]
---

# IDIOMAS: español e inglés

La web de cobro se ve en **español** o en **inglés**. Las reglas son [FE-31 a FE-34](REGLAS.md#idiomas); aquí está cómo funciona y cómo se agrega un texto.

## Qué idioma se muestra

1. Si la persona ya eligió uno con el selector, se usa ese. Se guarda en este dispositivo (`localStorage`, clave `pago_facil_idioma`).
2. Si no, se mira el idioma del dispositivo (`navigator.languages`): si el primero es español (`es`, `es-MX`, `es-ES`…) se muestra español; **cualquier otro idioma muestra inglés**.

El selector son dos botones, **ES** y **EN**, en la barra superior y en `sin_conexion.html`. El activo va en blanco ([COMPONENTES](COMPONENTES.md#selector-de-idioma)). Cambiar de idioma **no recarga la página**: no se pierde el monto escrito, el QR en pantalla ni la escucha del pago.

## Qué se traduce

| Qué | Cómo |
|---|---|
| Textos de la interfaz y atributos (`aria-label`, `placeholder`, `alt`) | Se escriben en español; `js/textos_en.js` tiene su inglés |
| Mensajes del servidor (`detail`) | Llegan en español y se traducen al mostrarlos con la misma tabla. La prueba `test_todo_mensaje_del_servidor_tiene_ingles` lee `backend/app/` y falla si falta alguno |
| Etiqueta del documento (`<html lang>`) | Cambia con el idioma |
| Voz de «Recibiste…» | Se dice en el idioma de la pantalla, con una voz de ese idioma. Si el dispositivo no tiene voz de ese idioma, solo suena el sonido |
| Notificaciones del sistema | El trabajador traduce el cuerpo (`cuerpo_en_ingles` en `js/sw_logica.js`) con la elección guardada o, si no hay, con el idioma del dispositivo |
| `sin_conexion.html` | Mismo mecanismo y selector; la ve el cliente, así que sigue su dispositivo |
| Páginas a las que regresa pey (`pago-listo`, `pago-sin-completar`) | La spec 007 no admite scripts en ellas: no hay selector ni detección. El mensaje va en español (`<h1 lang="es">`) y debajo en inglés (`<p class="traduccion" lang="en">`), con el inglés de `textos_en.js`. `test_textos_traducidos.py` comprueba que cada español lleve su inglés al lado (DF-28) |
| `privacidad.html` | Tampoco lleva scripts: la política va completa en español (`<article lang="es">`) y debajo en inglés (`<article class="traduccion" lang="en">`), con el mismo par en `textos_en.js` y la misma prueba. El correo de contacto es un dato y no se traduce (DF-29) |
| Avisos de validación del formulario («Rellena este campo») | `validar_en_idioma` los cambia por los de la web; el navegador los daría en su propio idioma |

**No se traduce** lo que escribe el negocio (concepto, nombre) ni los datos (montos, horas), ni el nombre «PAGO FÁCIL» ni «CoDi».

## Al abrir la página

`js/idioma_inicial.js` es un script clásico en `<head>` de cada página: fija `lang` antes de pintar y, si el idioma es inglés, oculta la página (`.traduciendo`) hasta que `traducir_pagina` la traduce. Si el módulo no llega, la muestra a los 3 s: la página nunca se queda en blanco. Con español no oculta nada.

## Cómo se agrega o se cambia un texto

El **texto en español es la clave**. Cambiar el español sin cambiar su clave en `textos_en.js` deja ese texto sin traducir; `test_textos_traducidos.py` lo detecta antes de abrir la página.

| Dónde | Qué se hace |
|---|---|
| HTML escrito a mano | Se añade `data-i18n` al elemento (o `data-i18n-atributos="aria-label placeholder"`). Si el elemento tiene otros hijos, el texto va en su propio `<span data-i18n>` |
| Formulario nuevo con `required`, `type="email"` o `minlength` | `validar_en_idioma(formulario)` |
| JavaScript | `poner(nodo, "Texto")` en lugar de `nodo.textContent = …`; `atributo(nodo, "aria-label", "Texto")` para atributos; `t("Texto {dato}", { dato })` cuando solo se necesita la cadena |
| Texto con partes que cambian | `{nombre}` dentro de la clave y los valores como segundo argumento. Las partes que ya son otro texto se traducen con `t` y se arma con `enlazar(nodo, () => …)` |
| Mensaje nuevo del servidor | Se agrega su inglés a `textos_en.js`. Si lleva un dato, va en `PATRONES` |

Todo nodo que se escribió con `poner` o `enlazar` **siempre se actualiza con ellos**: si se vuelve a escribir con `textContent`, el cambio de idioma lo pisa.

## Control: ningún texto sin traducción (NN-02)

`web/tests/test_textos_traducidos.py` revisa el código sin abrir el navegador y falla si:

| Revisión | Qué atrapa |
|---|---|
| `test_el_html_no_tiene_texto_sin_traduccion` | Texto visible sin `data-i18n` o atributo (`aria-label`, `placeholder`, `alt`, `title`) fuera de `data-i18n-atributos`, en las páginas y en las plantillas de HTML del código. También un dato metido dentro de un texto traducido |
| `test_el_codigo_no_escribe_textos_a_mano` | Una frase, una palabra con acento o una palabra con mayúscula en JavaScript que no es clave de la tabla |
| `test_ningun_texto_se_escribe_sin_pasar_por_i18n` | `textContent =`, `innerText =`, `title =`, `placeholder =`, `setAttribute("aria-label", "…")`, `alert`, `confirm` y `prompt` con texto fijo |
| `test_toda_clave_que_usa_el_codigo_esta_en_la_tabla` | `t`, `poner` o `atributo` con una clave que no tiene inglés |
| `test_cada_ingles_esta_completo` | Inglés vacío, con `{datos}` distintos a los del español o con español adentro |
| `test_no_hay_traducciones_sin_uso` | Claves de la tabla que ya nadie usa |
| `test_la_tabla_leida_coincide_con_la_del_navegador` | Que la prueba lea la tabla igual que el navegador |

Lo que puede quedar escrito a mano es la lista cerrada `_PERMITIDOS`, cada caso con su razón: los nombres de los idiomas («Español», «English»), los números que dice la voz en español, la familia de cada icono (no se muestra) y la tabla propia del trabajador de notificaciones, que no importa módulos. Agregar un caso pide una decisión en [DECISIONES](DECISIONES.md).

## Archivos

| Archivo | Para qué |
|---|---|
| `web/js/i18n.js` | Idioma, `t`, `poner`, `atributo`, `enlazar`, `fijar_idioma` y el selector |
| `web/js/textos_en.js` | El inglés de cada texto y los patrones |
| `web/js/pagina_aparte.js` | Activa idioma y selector en `sin_conexion.html` |
| `web/js/idioma_inicial.js` | Fija el idioma antes de pintar |
| `web/tests/test_textos_traducidos.py` | Control estático de NN-02 |
| `web/tests/test_idiomas.py` | Detección, selector, que en inglés no quede español, bocina, notificación, mensajes del servidor, avisos del formulario y carga sin destello |

## Qué falta decidir

- Otros idiomas: el sistema usa un diccionario por idioma; agregar uno requiere ampliar la regla de detección (hoy todo lo que no es español es inglés).
- La constitución dice que los mensajes para el usuario van en español. El inglés es una excepción que decide quien lleva la web de cobro ([DF-22](DECISIONES.md)).

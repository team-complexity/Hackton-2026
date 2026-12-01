# Guía de Juan para las pruebas de F6

Spec 005, F6 (T050). Juan prueba la web de PAGO FÁCIL en su iPhone y en su computadora, y Hugo prueba en Android. Los resultados van a la [guía de verificación](verification-guide.md#f6-cierre-del-corte-1-con-pagos-reales). Los pasos son los de [quickstart.md §3](quickstart.md#3-comprobación-manual-del-corte-1).

No tienes que instalar ni correr nada del proyecto. La demo corre en la Mac de Hugo y se abre con este enlace, desde cualquier red:

`https://pago-facil.tail8d44cb.ts.net`

---

## 1. Antes de empezar

**Lo que necesitas:**

- **iPhone** con iOS 16.4 o posterior. Lo ves en Ajustes → General → Información.
- **Computadora** con Chrome o Edge.
- **Un segundo celular** con la app de tu banco y CoDi activo, para escanear los QR que muestra el iPhone. Con él pagas tú, desde tu cuenta.
- **Un cronómetro** a la mano, por ejemplo el de la computadora.

**En el iPhone:**

- Quita el modo silencio (el interruptor de un lado) y sube el volumen.
- Apaga «No molestar» y cualquier modo de concentración.

**Reglas:**

- **Solo cobros de $0.01.** Serán unos 14 en total, $0.14.
- **No pagues nada hasta que Hugo te dé el visto bueno** de ese bloque de pagos. Cada bloque se autoriza en el momento.
- En el concepto escribe solo `prueba 1`, `prueba 2`, etc. Ningún nombre ni dato personal.
- Haz un cobro a la vez: no crees el siguiente hasta que el anterior esté pagado.
- No mandes capturas de la app del banco donde se vean números de cuenta o CLABE.
- La demo solo está encendida cuando Hugo la enciende. Avísale cuando vayas a empezar.

**Mándale a Hugo estos datos de tus equipos:**

| Equipo | Dónde se ve |
|---|---|
| iPhone: modelo y versión de iOS | Ajustes → General → Información |
| Computadora: sistema y versión | En Mac, menú  → Acerca de esta Mac. En Windows, Configuración → Sistema → Información |
| Chrome: versión | ⋮ → Ayuda → Información de Google Chrome |
| Edge: versión | ··· → Ayuda y comentarios → Acerca de Microsoft Edge |

---

## 2. iPhone: instalar y activar avisos

**Paso 3. Safari sin instalar.** Abre el enlace en Safari, sin instalar nada todavía. En el apartado «Avisos», debajo del teclado, debe aparecer: «Para recibir avisos, toca Compartir y luego "Agregar a pantalla de inicio"». Anota si aparece.

**Paso 2. Instalar.** En Safari, toca Compartir → «Agregar a pantalla de inicio» → Agregar. Cierra Safari y abre PAGO FÁCIL **desde el ícono**. Debe abrir a pantalla completa, sin la barra de Safari. Anota si fue así.

> **Importante:** desde aquí todo se hace en la web instalada, la que abres desde el ícono, nunca en Safari. Safari y la web instalada guardan sus datos aparte: un cobro creado en Safari no avisa a la web instalada.

**Paso 4. Activar avisos.** En la web instalada, abre el apartado «Avisos», toca «Activar avisos de pago» y luego «Permitir». Debe decir «Avisos de pago activados».

**Paso 5. Aviso de prueba.** Toca «Probar aviso».

- Debe llegar «PAGO FÁCIL · Aviso de prueba: así te avisaremos cuando te paguen», sin monto ni «Recibiste».
- Llega **sin sonido**: es lo esperado, porque con la web a la vista toda notificación llega en silencio y suena la página. Si sonara, avísale a Hugo.

Después toca «Probar aviso» 4 veces seguidas, en menos de un minuto. Los tres primeros mandan aviso. El cuarto debe decir «Espera un minuto para volver a probar».

---

## 3. Computadora: instalar y activar avisos

**Paso 2. Instalar.** Abre el enlace en Chrome o Edge.

- **Chrome:** toca el ícono de instalar al final de la barra de direcciones. Si no lo ves, busca «Instalar» en el menú ⋮.
- **Edge:** ··· → Aplicaciones → Instalar este sitio como aplicación.

Abre PAGO FÁCIL desde el ícono que quedó en la computadora. Debe abrir en su propia ventana, sin la barra del navegador.

**Paso 4. Activar avisos.** En esa ventana, abre el apartado «Avisos», toca «Activar avisos de pago» y acepta el permiso. Debe decir «Avisos de pago activados».

---

## 4. iPhone: pagos de $0.01 (con el visto bueno de Hugo)

En la web instalada del iPhone, crea cada cobro de **0.01** y págalo escaneando el QR con la app del banco en tu segundo celular. El QR tiene que estar a la vista para escanearlo, así que en los pasos 6 y 7 primero escaneas y después bloqueas o cierras el iPhone.

**Paso 6. Diez pagos con la pantalla bloqueada.** Para cada uno de los 10 intentos:

1. Crea el cobro y escanea el QR con el segundo celular. **Todavía no confirmes el pago.**
2. Bloquea el iPhone.
3. Confirma el pago en la app del banco.
4. **Arranca el cronómetro cuando la app del banco confirme el pago.**
5. **Detenlo cuando aparezca la notificación** en la pantalla bloqueada.
6. Anota los segundos y si el texto es «PAGO FÁCIL · Recibiste $0.01 · prueba N · día · hora».

La meta es menos de 5 s en al menos 9 de los 10 intentos. Si uno tarda más de 5 s, dile a Hugo cuál fue: él busca el detalle en el registro del servidor.

**Paso 7. Tocar el aviso con la web cerrada.**

1. Crea un cobro y escanea el QR con el segundo celular. **Todavía no confirmes el pago.**
2. Cierra la web: desliza hacia arriba desde abajo y quítala de las apps abiertas.
3. Confirma el pago en la app del banco.
4. Cuando llegue la notificación, tócala y arranca el cronómetro.
5. Detenlo cuando la web muestre el aviso de **ese** pago.

Debe abrir en menos de 3 s y **sin volver a sonar**.

**Paso 8. Pagar con la web a la vista.** Crea un cobro, deja la web abierta en pantalla y paga. Debe sonar la página. La notificación debe llegar en silencio, aunque en iPhone puede sonar también. Anota lo que oigas.

---

## 5. iPhone y computadora: sin conexión, reducir movimiento y versión nueva

**Paso 9. Sin conexión.**

- **iPhone:** activa el modo avión y apaga también el wifi.
- **Computadora:** apaga el wifi.

Abre la web instalada. Debe decir «Sin conexión: no se puede cobrar. Revisa tu internet.» Vuelve a conectarte.

**Paso 12. Reducir movimiento** (un pago de $0.01 por equipo, con el visto bueno de Hugo).

1. Actívalo en el equipo:
   - **iPhone:** Ajustes → Accesibilidad → Movimiento → Reducir movimiento.
   - **Mac:** Ajustes del Sistema → Accesibilidad → Pantalla → Reducir movimiento.
   - **Windows:** Configuración → Accesibilidad → Efectos visuales → apaga «Efectos de animación».
2. En la web instalada, crea un cobro de 0.01 y págalo con el segundo celular, con la web a la vista.
3. «Pago recibido» debe aparecer con el fondo verde y la palomita completa, **sin movimiento**: no crece ni se dibuja.
4. Desactiva «Reducir movimiento».

**Paso 10. Versión nueva.** Hugo te avisa cuando publique una versión nueva y qué cambió. Abre la web instalada, ciérrala y ábrela otra vez, en el iPhone y en la computadora. A más tardar en la segunda apertura debe verse el cambio.

---

## 6. Qué le mandas a Hugo

Ve mandándolo paso por paso, sin esperar al final:

- los datos de tus equipos (sección 1);
- en cada paso, si salió como dice la guía o qué pasó en vez de eso, con el texto exacto que viste;
- los 10 tiempos del paso 6, cada uno con «texto correcto: sí» o «no»;
- el tiempo del paso 7.

Si algo falla, no lo repitas varias veces: avísale a Hugo antes de seguir.

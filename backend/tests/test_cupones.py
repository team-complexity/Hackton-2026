"""Pruebas de cupones por pagar con QR: promoción, emisión única y página pública (#128 / N-13)."""

from __future__ import annotations

import base64
import json
from datetime import UTC, datetime
from decimal import Decimal

import httpx
import pytest
from standardwebhooks.webhooks import Webhook

from app.config import Configuracion
from app.main import crear_app
from app.pey import ClientePey
from app.reloj import RelojFalso

SECRETO_PRUEBA = "whsec_" + base64.b64encode(b"secreto-cupones-prueba-32-bytes!").decode()


def _config_prueba() -> Configuracion:
    return Configuracion(
        _env_file=None,
        pey_api_key="llave-de-prueba",
        pey_webhook_secret=SECRETO_PRUEBA,
        web_origin="http://localhost:5173",
        carpeta_web="",
    )


def _cliente_pey_simulado() -> ClientePey:
    contador = {"n": 0}

    def responder(request: httpx.Request) -> httpx.Response:
        if request.method == "POST" and request.url.path == "/codi/qr":
            contador["n"] += 1
            return httpx.Response(
                200,
                json={
                    "id": f"qr-cupon-{contador['n']}",
                    "qrString": '{"v":1}',
                    "qrImage": "data:image/png;base64,AAAA",
                },
                headers={"x-request-id": f"req-{contador['n']}"},
            )
        return httpx.Response(200, json={"data": []})

    transporte = httpx.MockTransport(responder)
    cliente = ClientePey("https://api.pey.test", "llave-de-prueba")
    cliente._http = httpx.AsyncClient(base_url="https://api.pey.test", transport=transporte)
    return cliente


def _firmar_webhook(webhook_id: str, cuerpo: dict) -> tuple[bytes, dict[str, str]]:
    ahora = datetime.now(UTC)
    crudo = json.dumps(cuerpo).encode("utf-8")
    firma = Webhook(SECRETO_PRUEBA).sign(webhook_id, ahora, crudo.decode("utf-8"))
    cabeceras = {
        "webhook-id": webhook_id,
        "webhook-timestamp": str(int(ahora.timestamp())),
        "webhook-signature": firma,
        "content-type": "application/json",
    }
    return crudo, cabeceras


async def _registrar_negocio(
    cliente: httpx.AsyncClient,
    *,
    nombre: str = "Tacos El Sol",
    correo: str = "tacos@example.com",
    contrasena: str = "contrasena-segura-123",
) -> None:
    respuesta = await cliente.post(
        "/api/auth/registro",
        json={"nombre": nombre, "correo": correo, "contrasena": contrasena},
    )
    assert respuesta.status_code == 201


@pytest.mark.asyncio
async def test_configurar_y_consultar_promocion_del_negocio():
    reloj = RelojFalso(1_700_000_000.0)
    app = crear_app(
        config=_config_prueba(),
        cliente_pey=_cliente_pey_simulado(),
        reloj=reloj,
        tareas_en_segundo_plano=False,
    )
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as cliente,
    ):
        await _registrar_negocio(cliente)

        inicial = await cliente.get("/api/cupones/promocion")
        assert inicial.status_code == 200
        assert inicial.json()["activa"] is False

        guardada = await cliente.put(
            "/api/cupones/promocion",
            json={
                "activa": True,
                "tipo": "porcentaje",
                "valor": 10,
                "vigencia_dias": 15,
                "monto_minimo": 50,
                "mensaje": "10% en tu siguiente visita",
            },
        )
        assert guardada.status_code == 200
        datos = guardada.json()
        assert datos["activa"] is True
        assert datos["tipo"] == "porcentaje"
        assert Decimal(datos["valor"]) == Decimal("10.00")
        assert datos["vigencia_dias"] == 15
        assert Decimal(datos["monto_minimo"]) == Decimal("50.00")
        assert datos["mensaje"] == "10% en tu siguiente visita"

        invalida = await cliente.put(
            "/api/cupones/promocion",
            json={"activa": True, "tipo": "porcentaje", "valor": 150, "vigencia_dias": 7},
        )
        assert invalida.status_code == 422


@pytest.mark.asyncio
async def test_emitir_cupon_una_sola_vez_al_pagar_qr_y_mostrar_pagina_publica():
    reloj = RelojFalso(1_700_000_000.0)
    app = crear_app(
        config=_config_prueba(),
        cliente_pey=_cliente_pey_simulado(),
        reloj=reloj,
        tareas_en_segundo_plano=False,
    )
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as cliente,
    ):
        await _registrar_negocio(cliente, nombre="Cafetería <Luna>")

        await cliente.put(
            "/api/cupones/promocion",
            json={
                "activa": True,
                "tipo": "porcentaje",
                "valor": 15,
                "vigencia_dias": 7,
                "monto_minimo": 0,
                "mensaje": "Gracias por pagar con CoDi",
            },
        )

        cobro_resp = await cliente.post("/api/cobros", json={"monto": "80.00", "concepto": "Café"})
        assert cobro_resp.status_code == 201
        cobro_id = cobro_resp.json()["id"]

        # Antes de pagar no existe cupón emitido.
        antes = await cliente.get(f"/api/cobros/{cobro_id}/cupon")
        assert antes.status_code == 404

        # Webhook firmado confirma el primer pago.
        payload = {
            "type": "codi.qr.payment_received",
            "codiQrId": "qr-cupon-1",
            "transactionId": "tx-1",
            "amount": "80.00",
            "datePaid": int(reloj.ahora()),
        }
        crudo, cabeceras = _firmar_webhook("msg-1", payload)
        wh1 = await cliente.post("/webhooks/pey", content=crudo, headers=cabeceras)
        assert wh1.status_code == 200

        cupon_resp = await cliente.get(f"/api/cobros/{cobro_id}/cupon")
        assert cupon_resp.status_code == 200
        cupon = cupon_resp.json()
        assert cupon["codigo"].startswith("PF-")
        assert cupon["usos_maximos"] == 1
        assert cupon["usos"] == 0
        assert cupon["estado"] == "vigente"
        assert cupon["url_publica"].startswith("/cupon/")
        token = cupon["url_publica"].removeprefix("/cupon/")

        # Principio II: un segundo pago o reenvío NO emite un segundo cupón para el mismo cobro.
        payload2 = {
            "type": "codi.qr.payment_received",
            "codiQrId": "qr-cupon-1",
            "transactionId": "tx-2",
            "amount": "80.00",
            "datePaid": int(reloj.ahora()) + 5,
        }
        crudo2, cabeceras2 = _firmar_webhook("msg-2", payload2)
        wh2 = await cliente.post("/webhooks/pey", content=crudo2, headers=cabeceras2)
        assert wh2.status_code == 200

        listado = await cliente.get("/api/cupones")
        assert listado.status_code == 200
        assert len(listado.json()["cupones"]) == 1

        # Página pública JSON y HTML (sin sesión, anónima y escapada contra XSS).
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as publico:
            api_pub = await publico.get(f"/api/cupones/publico/{token}")
            assert api_pub.status_code == 200
            datos_pub = api_pub.json()
            assert datos_pub["codigo"] == cupon["codigo"]
            assert datos_pub["negocio_nombre"] == "Cafetería <Luna>"
            assert datos_pub["estado"] == "vigente"
            assert "negocio_id" not in datos_pub
            assert "cobro_origen_id" not in datos_pub

            html_resp = await publico.get(f"/cupon/{token}")
            assert html_resp.status_code == 200
            assert "text/html" in html_resp.headers["content-type"]
            assert cupon["codigo"] in html_resp.text
            assert "Cafetería &lt;Luna&gt;" in html_resp.text
            assert "<Luna>" not in html_resp.text

            # Al vencer la vigencia según el reloj, cambia a vencido.
            reloj.avanzar(8 * 86400)
            vencido = await publico.get(f"/api/cupones/publico/{token}")
            assert vencido.status_code == 200
            assert vencido.json()["estado"] == "vencido"

            inexistente = await publico.get("/cupon/token-que-no-existe")
            assert inexistente.status_code == 404


@pytest.mark.asyncio
async def test_no_emite_cupon_si_promocion_inactiva_o_monto_menor_al_minimo():
    reloj = RelojFalso(1_700_000_000.0)
    app = crear_app(
        config=_config_prueba(),
        cliente_pey=_cliente_pey_simulado(),
        reloj=reloj,
        tareas_en_segundo_plano=False,
    )
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as cliente,
    ):
        await _registrar_negocio(cliente)
        await cliente.put(
            "/api/cupones/promocion",
            json={
                "activa": True,
                "tipo": "monto",
                "valor": 20,
                "vigencia_dias": 10,
                "monto_minimo": 100,
            },
        )
        cobro_resp = await cliente.post("/api/cobros", json={"monto": "50.00", "concepto": "Pan"})
        cobro_id = cobro_resp.json()["id"]

        payload = {
            "type": "codi.qr.payment_received",
            "codiQrId": "qr-cupon-1",
            "transactionId": "tx-menor",
            "amount": "50.00",
            "datePaid": int(reloj.ahora()),
        }
        crudo, cabeceras = _firmar_webhook("msg-menor", payload)
        await cliente.post("/webhooks/pey", content=crudo, headers=cabeceras)

        assert (await cliente.get(f"/api/cobros/{cobro_id}/cupon")).status_code == 404


@pytest.mark.asyncio
async def test_aislamiento_entre_negocios_en_cupones():
    reloj = RelojFalso(1_700_000_000.0)
    app = crear_app(
        config=_config_prueba(),
        cliente_pey=_cliente_pey_simulado(),
        reloj=reloj,
        tareas_en_segundo_plano=False,
    )
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c1,
        httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c2,
    ):
        await _registrar_negocio(c1, nombre="Negocio 1", correo="uno@example.com")
        await _registrar_negocio(c2, nombre="Negocio 2", correo="dos@example.com")

        await c1.put(
            "/api/cupones/promocion",
            json={"activa": True, "tipo": "porcentaje", "valor": 10, "vigencia_dias": 5},
        )
        cobro_id = (await c1.post("/api/cobros", json={"monto": "40.00"})).json()["id"]
        payload = {
            "type": "codi.qr.payment_received",
            "codiQrId": "qr-cupon-1",
            "transactionId": "tx-aisla",
            "amount": "40.00",
            "datePaid": int(reloj.ahora()),
        }
        crudo, cabeceras = _firmar_webhook("msg-aisla", payload)
        await c1.post("/webhooks/pey", content=crudo, headers=cabeceras)

        assert (await c1.get(f"/api/cobros/{cobro_id}/cupon")).status_code == 200
        assert (await c2.get(f"/api/cobros/{cobro_id}/cupon")).status_code == 404
        assert (await c2.get("/api/cupones")).json()["cupones"] == []

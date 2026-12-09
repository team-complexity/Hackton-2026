"""Pruebas de entregas a domicilio: pedido, enlace del repartidor, pago y entrega (#130 / N-15)."""

from __future__ import annotations

import base64
import json
from datetime import UTC, datetime

import httpx
import pytest
from standardwebhooks.webhooks import Webhook

from app.config import Configuracion
from app.main import crear_app
from app.pey import ClientePey
from app.reloj import RelojFalso

SECRETO_PRUEBA = "whsec_" + base64.b64encode(b"secreto-entregas-prueba-32bytes!").decode()


def _config_prueba() -> Configuracion:
    return Configuracion(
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
                    "id": f"qr-entrega-{contador['n']}",
                    "qrString": '{"v":1}',
                    "qrImage": "data:image/png;base64,BBBB",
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
    nombre: str = "Pizzería El Horno",
    correo: str = "pizza@example.com",
    contrasena: str = "contrasena-segura-123",
) -> None:
    resp = await cliente.post(
        "/api/auth/registro",
        json={"nombre": nombre, "correo": correo, "contrasena": contrasena},
    )
    assert resp.status_code == 201


@pytest.mark.asyncio
async def test_crear_y_listar_pedidos_con_enlace_repartidor_y_aislamiento():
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
        await _registrar_negocio(c1, nombre="Pizzería 1", correo="p1@example.com")
        await _registrar_negocio(c2, nombre="Pizzería 2", correo="p2@example.com")

        creado = await c1.post(
            "/api/entregas",
            json={
                "monto": "85.00",
                "concepto": "Pizza mediana",
                "cliente_nombre": "Ana López",
                "direccion_entrega": "Av. Juárez 45, Centro",
                "referencia": "Portón negro",
                "cliente_telefono": "5512345678",
            },
        )
        assert creado.status_code == 201
        pedido = creado.json()
        assert pedido["monto"] == "85.00"
        assert pedido["estado_pago"] == "pendiente"
        assert pedido["estado_entrega"] == "pendiente_entrega"
        assert pedido["enlace_repartidor"].startswith("/repartidor.html?t=")
        assert pedido["entregado_en"] is None

        lista1 = await c1.get("/api/entregas")
        assert lista1.status_code == 200
        assert len(lista1.json()["pedidos"]) == 1

        # Aislamiento anti-IDOR entre negocios.
        lista2 = await c2.get("/api/entregas")
        assert lista2.status_code == 200
        assert lista2.json()["pedidos"] == []
        cancelar_ajeno = await c2.post(f"/api/entregas/{pedido['id']}/cancelar")
        assert cancelar_ajeno.status_code == 404


@pytest.mark.asyncio
async def test_rechaza_pedido_con_campos_vacios_o_fuera_de_limite():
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
    ):
        await _registrar_negocio(c1)

        telefono_malo = await c1.post(
            "/api/entregas",
            json={
                "monto": "50.00",
                "concepto": "Tacos",
                "cliente_nombre": "Luis",
                "direccion_entrega": "Calle 1",
                "cliente_telefono": "12345",
            },
        )
        assert telefono_malo.status_code == 422

        direccion_vacia = await c1.post(
            "/api/entregas",
            json={
                "monto": "50.00",
                "concepto": "Tacos",
                "cliente_nombre": "Luis",
                "direccion_entrega": "   ",
            },
        )
        assert direccion_vacia.status_code == 422


@pytest.mark.asyncio
async def test_repartidor_consulta_recibe_pago_y_marca_entregado_ocultando_pii():
    reloj = RelojFalso(1_700_000_000.0)
    app = crear_app(
        config=_config_prueba(),
        cliente_pey=_cliente_pey_simulado(),
        reloj=reloj,
        tareas_en_segundo_plano=False,
    )
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as dueno,
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as repartidor,
    ):
        await _registrar_negocio(dueno)
        pedido = (
            await dueno.post(
                "/api/entregas",
                json={
                    "monto": "60.00",
                    "concepto": "2 hamburguesas",
                    "cliente_nombre": "Carlos Ruiz",
                    "direccion_entrega": "Reforma 100",
                    "cliente_telefono": "5587654321",
                },
            )
        ).json()
        token = pedido["enlace_repartidor"].split("?t=")[1]

        # Sin sesión, el repartidor ve QR y datos de entrega mientras está pendiente.
        vista1 = await repartidor.get(f"/api/entregas/repartidor/{token}")
        assert vista1.status_code == 200
        d1 = vista1.json()
        assert d1["estado_pago"] == "pendiente"
        assert d1["estado_entrega"] == "pendiente_entrega"
        assert d1["qr_imagen"] == "data:image/png;base64,BBBB"
        assert d1["cliente_nombre"] == "Carlos Ruiz"
        assert "negocio_id" not in d1
        assert "cobro_id" not in d1

        # E-1 / RF-022: no se puede marcar Entregado antes del pago.
        antes_pago = await repartidor.post(f"/api/entregas/repartidor/{token}/entregar")
        assert antes_pago.status_code == 409

        # Webhook firmado confirma pago real.
        payload = {
            "type": "codi.qr.payment_received",
            "codiQrId": "qr-entrega-1",
            "transactionId": "tx-entrega-1",
            "amount": "60.00",
            "datePaid": int(reloj.ahora()),
        }
        crudo, cabeceras = _firmar_webhook("msg-ent-1", payload)
        assert (
            await dueno.post("/webhooks/pey", content=crudo, headers=cabeceras)
        ).status_code == 200

        # Tras pagarse, el QR se oculta y los datos siguen visibles para entregar.
        vista2 = await repartidor.get(f"/api/entregas/repartidor/{token}")
        assert vista2.status_code == 200
        assert vista2.json()["estado_pago"] == "pagado"
        assert vista2.json()["qr_imagen"] is None

        # Ahora el repartidor marca Entregado (RF-021, RF-027).
        reloj.avanzar(120)
        entregado = await repartidor.post(f"/api/entregas/repartidor/{token}/entregar")
        assert entregado.status_code == 200
        de = entregado.json()
        assert de["estado_entrega"] == "entregado"
        assert de["entregado_en"] is not None
        assert de["cliente_nombre"] is None
        assert de["direccion_entrega"] is None
        assert de["cliente_telefono"] is None
        assert de["qr_imagen"] is None

        # Idempotente al repetir (RF-023).
        repetido = await repartidor.post(f"/api/entregas/repartidor/{token}/entregar")
        assert repetido.status_code == 200
        assert repetido.json()["entregado_en"] == de["entregado_en"]

        # El dueño ve el estado actualizado en su lista.
        lista = (await dueno.get("/api/entregas")).json()["pedidos"]
        assert lista[0]["estado_pago"] == "pagado"
        assert lista[0]["estado_entrega"] == "entregado"
        assert lista[0]["entregado_en"] == de["entregado_en"]

        # Token inexistente → 404.
        assert (await repartidor.get("/api/entregas/repartidor/token-no-existe")).status_code == 404


@pytest.mark.asyncio
async def test_cancelar_pedido_y_qr_vencido():
    reloj = RelojFalso(1_700_000_000.0)
    app = crear_app(
        config=_config_prueba(),
        cliente_pey=_cliente_pey_simulado(),
        reloj=reloj,
        tareas_en_segundo_plano=False,
    )
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as dueno,
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as repartidor,
    ):
        await _registrar_negocio(dueno)
        p1 = (
            await dueno.post(
                "/api/entregas",
                json={
                    "monto": "45.00",
                    "concepto": "Agua y tortas",
                    "cliente_nombre": "Sofía",
                    "direccion_entrega": "Insurgentes 20",
                },
            )
        ).json()
        t1 = p1["enlace_repartidor"].split("?t=")[1]

        canc = await dueno.post(f"/api/entregas/{p1['id']}/cancelar")
        assert canc.status_code == 200
        assert canc.json()["estado_entrega"] == "cancelado"
        assert canc.json()["estado_pago"] == "cancelado"

        vista_canc = (await repartidor.get(f"/api/entregas/repartidor/{t1}")).json()
        assert vista_canc["estado_entrega"] == "cancelado"
        assert vista_canc["cliente_nombre"] is None
        assert vista_canc["direccion_entrega"] is None
        assert vista_canc["qr_imagen"] is None
        assert (await repartidor.post(f"/api/entregas/repartidor/{t1}/entregar")).status_code == 409

        # Segundo pedido cuyo QR vence antes del pago (RF-025).
        p2 = (
            await dueno.post(
                "/api/entregas",
                json={
                    "monto": "30.00",
                    "concepto": "Refrescos",
                    "cliente_nombre": "Mario",
                    "direccion_entrega": "Roma 10",
                },
            )
        ).json()
        t2 = p2["enlace_repartidor"].split("?t=")[1]
        reloj.avanzar(601)
        vista_venc = (await repartidor.get(f"/api/entregas/repartidor/{t2}")).json()
        assert vista_venc["estado_pago"] == "vencido"
        assert vista_venc["qr_imagen"] is None

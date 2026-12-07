"""Cliente del API de pey (https://docs.pey.mx). Es el único módulo que usa la API key."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import TYPE_CHECKING
from urllib.parse import quote, urlsplit

import httpx

if TYPE_CHECKING:
    from app.cobros import Cobro

ESPERA_CREAR_SEGUNDOS = 10.0
ESPERA_CONSULTA_SEGUNDOS = 4.0


class ErrorPey(Exception):
    """pey rechazó la solicitud o no respondió (spec 001, RF-010, RF-027)."""

    def __init__(self, estado: int, tipo: str, mensaje: str, request_id: str | None = None):
        super().__init__(f"pey {estado} {tipo}: {mensaje}")
        self.estado = estado
        self.tipo = tipo
        self.mensaje = mensaje
        self.request_id = request_id


@dataclass(frozen=True)
class QrPey:
    """QR creado por pey, con el requestId si la respuesta lo trae (spec 001, RF-001, RF-039)."""

    id: str  # IDC de Banxico; el webhook lo manda como codiQrId
    qr_string: str  # texto que se codifica en el QR
    qr_image: str | None  # PNG en base64, si se pidió
    request_id: str | None = None


@dataclass(frozen=True)
class PushPey:
    """CoDi enviado al celular con su identificador de pey (spec 007, RF-001, RF-006)."""

    transaccion_id: str
    request_id: str | None


@dataclass(frozen=True)
class EnlacePey:
    """Enlace de respaldo y su dirección pública (spec 007, RF-002)."""

    id: str
    url: str
    request_id: str | None


@dataclass(frozen=True)
class PagoPey:
    """Pago confirmado por pey (spec 001, RF-015, RF-018; spec 007, RF-060, RF-076)."""

    id: str
    monto: Decimal
    monto_base: Decimal | None
    pagado_en: int | None
    metodo: str | None = None


@dataclass(frozen=True)
class ResultadoConsulta:
    """Pagos nuevos, páginas pedidas y el requestId de la última (spec 001, RF-025, RF-039)."""

    pagos: list[PagoPey]
    paginas: int
    request_id: str | None


class ClientePey:
    """Habla con pey. La consulta espera 4 s y crear el QR espera 10 s (spec 001, QP-1)."""

    def __init__(self, base_url: str, api_key: str, http: httpx.AsyncClient | None = None):
        self._base_url = base_url.rstrip("/")
        self._api_key = api_key
        self._http = http or httpx.AsyncClient(timeout=ESPERA_CREAR_SEGUNDOS)

    async def cerrar(self) -> None:
        await self._http.aclose()

    async def _pedir(self, metodo: str, ruta: str, espera: float, **kwargs) -> dict:
        if not self._api_key:
            raise ErrorPey(0, "sin llave", "Falta PEY_API_KEY en backend/.env")
        try:
            respuesta = await self._http.request(
                metodo,
                f"{self._base_url}{ruta}",
                headers={
                    "Authorization": f"Bearer {self._api_key}",
                    "Accept": "application/json",
                },
                timeout=espera,
                **kwargs,
            )
        except httpx.HTTPError as error:
            raise ErrorPey(0, "sin conexión", f"No se pudo contactar a pey: {error!r}") from error

        try:
            cuerpo = respuesta.json()
        except ValueError:
            cuerpo = {}
        if respuesta.is_success:
            return cuerpo if isinstance(cuerpo, dict) else {}

        error = cuerpo.get("error") if isinstance(cuerpo, dict) else None
        if not isinstance(error, dict):
            # El autorizador (401/403) responde {"message": "..."} sin el sobre "error".
            mensaje = cuerpo.get("message") if isinstance(cuerpo, dict) else None
            error = {"message": mensaje or respuesta.text[:200]}
        raise ErrorPey(
            respuesta.status_code,
            _tipo_de_estado(respuesta.status_code),
            error.get("message") or "Error sin detalle",
            error.get("requestId"),
        )

    async def crear_qr(
        self,
        monto: Decimal,
        concepto: str,
        expiracion: int,
        num_ref: str,
        metadata: dict[str, str] | None = None,
        generar_imagen: bool = True,
    ) -> QrPey:
        """POST /codi/qr: crea un cobro CoDi y devuelve el contenido del QR (spec 001, RF-001)."""
        cuerpo = await self._pedir(
            "POST",
            "/codi/qr",
            ESPERA_CREAR_SEGUNDOS,
            json={
                "amount": float(monto),
                "concept": concepto,
                "expiration": expiracion,
                "numRef": num_ref,
                "generateImage": generar_imagen,
                "metadata": metadata or {},
            },
        )
        if not cuerpo.get("id") or not cuerpo.get("qrString"):
            raise ErrorPey(502, "error general", "pey no devolvió id ni qrString")
        return QrPey(
            cuerpo["id"],
            cuerpo["qrString"],
            cuerpo.get("qrImage"),
            cuerpo.get("requestId"),
        )

    async def crear_push(self, cobro: Cobro) -> PushPey:
        """Envía el push con la referencia del cobro (spec 007, RF-001, RF-008, RF-058)."""
        cuerpo = await self._pedir(
            "POST",
            "/codi/pn",
            ESPERA_CREAR_SEGUNDOS,
            json={
                "amount": float(cobro.monto),
                "phoneNumber": cobro.celular,
                "concept": cobro.concepto,
                "expiration": cobro.duracion_segundos,
                "numRef": cobro.num_ref,
                "metadata": {"cobro_id": cobro.id},
            },
        )
        transaccion_id = cuerpo.get("transactionId")
        if not isinstance(transaccion_id, str) or not transaccion_id:
            raise ErrorPey(
                502, "error general", "pey no devolvió transactionId", cuerpo.get("requestId")
            )
        return PushPey(transaccion_id, cuerpo.get("requestId"))

    async def crear_enlace(self, cobro: Cobro, origenes_web: Sequence[str]) -> EnlacePey:
        """Crea un enlace de un solo pago, sin propina y con regreso por HTTPS.

        (spec 007, RF-002, RF-059, RF-077, RF-084).
        """
        origen = origenes_web[0].rstrip("/") if origenes_web else ""
        partes = urlsplit(origen)
        if partes.scheme != "https" or not partes.hostname:
            raise ErrorPey(
                503,
                "sin origen HTTPS",
                "El enlace necesita la dirección pública con HTTPS del servidor",
            )
        cuerpo = await self._pedir(
            "POST",
            "/payment-link/create",
            ESPERA_CREAR_SEGUNDOS,
            json={
                "amount": float(cobro.monto),
                "hasTip": False,
                "isMultiplePayments": False,
                "clientReferenceId": cobro.id,
                "metadata": {"cobro_id": cobro.id, "concepto": cobro.concepto},
                "successUrl": f"{origen}/pago-listo.html",
                "backUrl": f"{origen}/pago-sin-completar.html",
            },
        )
        enlace_id, url = cuerpo.get("id"), cuerpo.get("url")
        if not isinstance(enlace_id, str) or not enlace_id or not isinstance(url, str) or not url:
            raise ErrorPey(
                502, "error general", "pey no devolvió id ni url", cuerpo.get("requestId")
            )
        return EnlacePey(enlace_id, url, cuerpo.get("requestId"))

    async def consultar_transaccion(self, transaccion_id: str) -> dict:
        """Lee el estado de la transacción del push (spec 007, RF-007)."""
        return await self._pedir(
            "GET", f"/transaction/{quote(transaccion_id, safe='')}", ESPERA_CONSULTA_SEGUNDOS
        )

    async def consultar_enlace(self, enlace_id: str) -> dict:
        """Lee el estado del enlace y sus transacciones (spec 007, RF-007, RF-075)."""
        return await self._pedir(
            "GET", f"/payment-link/{quote(enlace_id, safe='')}", ESPERA_CONSULTA_SEGUNDOS
        )

    async def pagos_del_cobro(self, cobro: Cobro, vistas: set[str]) -> ResultadoConsulta:
        """Consulta los pagos nuevos por canal (spec 007, RF-007, RF-060, RF-075, RF-076)."""
        if cobro.canal == "qr":
            return await self.pagos_del_qr(cobro.codi_qr_id, vistas)

        pagos: list[PagoPey] = []
        paginas = 0
        request_id = None
        if cobro.pn_transaccion_id:
            push = await self.consultar_transaccion(cobro.pn_transaccion_id)
            paginas += 1
            request_id = push.get("requestId")
            if push.get("status") == "PAID" and cobro.pn_transaccion_id not in vistas:
                pagos.append(_pago_de(push, cobro.pn_transaccion_id))

        if cobro.enlace_id:
            enlace = await self.consultar_enlace(cobro.enlace_id)
            paginas += 1
            request_id = enlace.get("requestId") or request_id
            if enlace.get("status") == "PAID":
                conocidas = vistas | {pago.id for pago in pagos}
                for transaccion in enlace.get("transactions") or []:
                    identificador = transaccion.get("transactionId")
                    if identificador and identificador not in conocidas:
                        pagos.append(_pago_de(transaccion, identificador))
                        conocidas.add(identificador)
        return ResultadoConsulta(pagos, paginas, request_id)

    async def transacciones_qr(self, codi_qr_id: str) -> list[dict]:
        """GET de una página, para el script de prueba con pey real (spec 001, RF-025)."""
        cuerpo = await self._pedir(
            "GET",
            f"/transaction/codi/qr/{codi_qr_id}",
            ESPERA_CONSULTA_SEGUNDOS,
        )
        return cuerpo.get("items") or []

    async def pagos_del_qr(self, codi_qr_id: str, vistas: set[str]) -> ResultadoConsulta:
        """Sigue las páginas solo mientras traigan transacciones nuevas y devuelve las PAID.

        Cubre spec 001, RF-015, RF-025 y QP-2. `vistas` no se modifica.
        """
        pagos: list[PagoPey] = []
        paginas = 0
        token: str | None = None
        request_id: str | None = None
        while True:
            cuerpo = await self._pedir(
                "GET",
                f"/transaction/codi/qr/{codi_qr_id}",
                ESPERA_CONSULTA_SEGUNDOS,
                params={"nextToken": token} if token else None,
            )
            paginas += 1
            if cuerpo.get("requestId"):
                request_id = str(cuerpo["requestId"])
            hay_nueva = False
            for item in cuerpo.get("items") or []:
                identificador = item.get("id")
                if not identificador or identificador in vistas:
                    continue
                hay_nueva = True
                if item.get("status") != "PAID":
                    continue
                pagos.append(_pago_de(item, str(identificador)))
            siguiente = cuerpo.get("nextToken")
            if not hay_nueva or not siguiente:
                break
            token = str(siguiente)
        return ResultadoConsulta(pagos, paginas, request_id)


def _tipo_de_estado(estado: int) -> str:
    if estado in (401, 403):
        return "llave rechazada"
    if estado == 503:
        return "mantenimiento"
    return "error general"


def _pago_de(item: dict, identificador: str) -> PagoPey:
    desglose = item.get("amountBreakdown")
    monto_base = None
    if isinstance(desglose, dict) and desglose.get("base") is not None:
        monto_base = Decimal(str(desglose["base"]))
    pagado_en = item.get("datePaid")
    return PagoPey(
        id=identificador,
        monto=Decimal(str(item.get("amount", "0"))),
        monto_base=monto_base,
        pagado_en=None if pagado_en is None else int(pagado_en),
        metodo=item.get("paymentMethod"),
    )

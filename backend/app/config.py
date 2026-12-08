"""Configuración leída de variables de entorno o de backend/.env."""

from decimal import Decimal
from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

RAIZ_BACKEND = Path(__file__).resolve().parent.parent


class Configuracion(BaseSettings):
    """Variables de entorno del servidor (spec 001, RF-022, RF-034, RF-041; spec 003, RF-020).

    Las llaves VAPID vacías dejan los avisos apagados (spec 005, RF-047).
    """

    model_config = SettingsConfigDict(
        env_file=RAIZ_BACKEND / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    pey_api_base_url: str = "https://api.pey.mx"
    pey_api_key: SecretStr = SecretStr("")
    pey_webhook_secret: SecretStr = SecretStr("")

    # URL del pooler de Supabase en modo sesión (R-9).
    # Solo en backend/.env o backend/.env.demo (spec 003, RF-020).
    database_url: SecretStr = SecretStr("")

    # Origen de la web permitido por CORS. Varios orígenes separados por coma.
    web_origin: str = "http://localhost:5173"

    # Carpeta de la web que el servidor entrega en `/`. Vacía en las pruebas:
    # no entrega la web. En la demo, ../web (spec 003, DP-21, R-12).
    carpeta_web: str = ""

    # Límites de la demo pública.
    monto_maximo: Decimal = Decimal("100")
    expiracion_segundos: int = 600  # pey exige 0 o al menos 360
    limite_cobros_por_minuto: int = 10

    # IPs de las que se acepta X-Forwarded-For. El valor por defecto no confía en la red.
    proxies_confiables: str = "127.0.0.1"
    # Segundos de escucha después del vencimiento (spec 001, RF-022).
    gracia_segundos: int = 600
    canales_por_ip: int = 10

    # Avisos de pago. Vacías hasta que el script escriba las llaves y Hugo el contacto.
    vapid_llave_privada: SecretStr = SecretStr("")
    vapid_llave_publica: str = ""
    vapid_contacto: str = ""

    whatsapp_token: SecretStr = SecretStr("")
    whatsapp_phone_number_id: str = ""
    whatsapp_verify_token: SecretStr = SecretStr("")
    whatsapp_app_secret: SecretStr = SecretStr("")
    whatsapp_api_base_url: str = "https://graph.facebook.com/v23.0"
    whatsapp_plantilla_aviso: str = "aviso_de_cobro"
    whatsapp_plantilla_enlace: str = "enlace_de_pago"
    whatsapp_plantilla_confirmacion: str = "pago_confirmado"
    whatsapp_idioma: str = "es_MX"

    @property
    def whatsapp_configurado(self) -> bool:
        """Indica si están los cuatro valores obligatorios (spec 007, RF-053, RF-055)."""
        return all(
            (
                self.whatsapp_token.get_secret_value(),
                self.whatsapp_phone_number_id,
                self.whatsapp_verify_token.get_secret_value(),
                self.whatsapp_app_secret.get_secret_value(),
            )
        )

    @property
    def avisos_activos(self) -> bool:
        """Verdadero solo con las tres variables y un contacto mailto: o https:.

        (spec 005, RF-047, QP-8).
        """
        privada = self.vapid_llave_privada.get_secret_value()
        if not privada or not self.vapid_llave_publica or not self.vapid_contacto:
            return False
        return self.vapid_contacto.startswith(("mailto:", "https:"))

    @property
    def origenes_web(self) -> list[str]:
        return [o.strip() for o in self.web_origin.split(",") if o.strip()]


@lru_cache
def obtener_configuracion() -> Configuracion:
    return Configuracion()

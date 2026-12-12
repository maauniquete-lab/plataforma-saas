"""Dominio checador: datos especializados del producto Checador (§123, §125)."""
from django.db import models
from django.db.models import Q

from plataforma.tenancy.modelos import ModeloDeEmpresa


class Trabajador(ModeloDeEmpresa):
    """Datos mínimos (§9). Nada de salarios, cuentas, prestaciones ni nómina."""

    class Estado(models.TextChoices):
        ACTIVO = "ACTIVO", "Activo"
        SUSPENDIDO = "SUSPENDIDO", "Suspendido"
        BAJA = "BAJA", "Baja"

    identificador_interno = models.CharField(max_length=40)
    nombre = models.CharField(max_length=160)
    estado = models.CharField(max_length=12, choices=Estado.choices, default=Estado.ACTIVO)
    centro = models.ForeignKey("organizacion.Centro", null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    correo = models.EmailField(blank=True)
    telefono = models.CharField(max_length=20, blank=True)
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["empresa", "identificador_interno"], name="trabajador_identificador_unico")
        ]

    def __str__(self):
        return self.nombre

    @property
    def puede_recuperar_pin_solo(self) -> bool:
        """Sin correo ni teléfono, la recuperación es asistida por un administrador (§8)."""
        return bool(self.correo or self.telefono)


class PinTrabajador(ModeloDeEmpresa):
    """PIN de 4 dígitos (§7): nunca legible, nunca recuperable, único por empresa.

    - `hash`: Argon2id del PIN.
    - `huella`: HMAC-SHA256 con una llave derivada por empresa; permite encontrar al trabajador y garantizar
      unicidad sin guardar el PIN. Sin la llave del servidor no sirve para un ataque de diccionario.
    """

    trabajador = models.OneToOneField(Trabajador, on_delete=models.CASCADE, related_name="pin")
    hash = models.CharField(max_length=200)
    huella = models.CharField(max_length=64)
    asignado = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["empresa", "huella"], name="pin_unico_por_empresa")]


class Instalacion(ModeloDeEmpresa):
    """Terminal autorizada o dispositivo personal (§47–51). Sin IMEI: cambiar de teléfono es una instalación nueva."""

    class Tipo(models.TextChoices):
        KIOSCO = "KIOSCO", "Kiosco"
        PERSONAL = "PERSONAL", "Dispositivo personal"

    tipo = models.CharField(max_length=10, choices=Tipo.choices)
    nombre = models.CharField(max_length=120)
    centro = models.ForeignKey("organizacion.Centro", null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    trabajador = models.ForeignKey(Trabajador, null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    llave_publica = models.TextField(blank=True, help_text="Llave pública Web Crypto (JWK) de la instalación")
    creada = models.DateTimeField(auto_now_add=True)
    revocada = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(tipo="KIOSCO", trabajador__isnull=True) | Q(tipo="PERSONAL", trabajador__isnull=False),
                name="instalacion_personal_tiene_trabajador",
            )
        ]

    @property
    def activa(self) -> bool:
        return self.revocada is None


class IntentoPin(ModeloDeEmpresa):
    """Bitácora de intentos de PIN. Solo inserción; nunca guarda el PIN (§7)."""

    instalacion = models.ForeignKey(Instalacion, null=True, on_delete=models.PROTECT, related_name="+")
    trabajador = models.ForeignKey(Trabajador, null=True, on_delete=models.PROTECT, related_name="+")
    ip = models.GenericIPAddressField(null=True)
    exito = models.BooleanField()
    momento = models.DateTimeField(auto_now_add=True, db_index=True)

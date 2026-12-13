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
    horario = models.ForeignKey("checador.Horario", null=True, blank=True, on_delete=models.PROTECT, related_name="+")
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


class TipoEvento(models.TextChoices):
    ENTRADA = "ENTRADA", "Entrada"
    SALIDA_COMIDA = "SALIDA_COMIDA", "Salida a comer"
    REGRESO_COMIDA = "REGRESO_COMIDA", "Regreso de comer"
    SALIDA = "SALIDA", "Salida"
    ESPECIAL = "ESPECIAL", "Evento especial"


class Checada(ModeloDeEmpresa):
    """Hecho original de solo inserción (§27). Nunca se edita ni se borra: la base lo impide por trigger.

    El `id` lo genera el cliente (UUIDv7) y sirve como llave de idempotencia (§28, §53).
    """

    class Origen(models.TextChoices):
        EN_LINEA = "EN_LINEA", "En línea"
        SIN_CONEXION = "SIN_CONEXION", "Sin conexión"

    class Validacion(models.TextChoices):
        VALIDA = "VALIDA", "Válida"
        PIN_NO_VALIDO = "PIN_NO_VALIDO", "PIN no válido al sincronizar"

    trabajador = models.ForeignKey(Trabajador, null=True, on_delete=models.PROTECT, related_name="checadas")
    tipo = models.CharField(max_length=16, choices=TipoEvento.choices)
    hora = models.DateTimeField(help_text="Hora oficial: del servidor en línea; del dispositivo sin conexión si es plausible (§55)")
    hora_dispositivo = models.DateTimeField(null=True)
    hora_recepcion = models.DateTimeField()
    origen = models.CharField(max_length=14, choices=Origen.choices)
    validacion = models.CharField(max_length=14, choices=Validacion.choices, default=Validacion.VALIDA)
    instalacion = models.ForeignKey(Instalacion, null=True, on_delete=models.PROTECT, related_name="+")
    centro_esperado = models.ForeignKey("organizacion.Centro", null=True, on_delete=models.PROTECT, related_name="+")
    centro_real = models.ForeignKey("organizacion.Centro", null=True, on_delete=models.PROTECT, related_name="+")
    latitud = models.DecimalField(max_digits=9, decimal_places=6, null=True)
    longitud = models.DecimalField(max_digits=9, decimal_places=6, null=True)
    precision_m = models.PositiveIntegerField(null=True)
    contador_local = models.PositiveBigIntegerField(null=True, help_text="Contador monotónico de la instalación")
    folio_provisional = models.CharField(max_length=40, blank=True)
    folio = models.CharField(max_length=20)
    marcas = models.JSONField(default=list, help_text="Señales para revisión, p. ej. DESFASE_RELOJ")
    secuencia = models.PositiveBigIntegerField()
    hash_anterior = models.CharField(max_length=64)
    hash = models.CharField(max_length=64)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["empresa", "folio"], name="checada_folio_unico"),
            models.UniqueConstraint(fields=["empresa", "secuencia"], name="checada_secuencia_unica"),
            models.CheckConstraint(
                condition=Q(validacion="PIN_NO_VALIDO") | Q(trabajador__isnull=False),
                name="checada_valida_tiene_trabajador",
            ),
        ]
        indexes = [models.Index(fields=["empresa", "trabajador", "hora"], name="checada_trabajador_hora")]


class CadenaIntegridad(ModeloDeEmpresa):
    """Último eslabón de la cadena de hashes de cada empresa (§79). Se bloquea al insertar una checada."""

    secuencia = models.PositiveBigIntegerField(default=0)
    ultimo_hash = models.CharField(max_length=64, default="0" * 64)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["empresa"], name="una_cadena_por_empresa")]


class Horario(ModeloDeEmpresa):
    """Horario en el formato del contrato del núcleo (`definicion`), p. ej. FIJO, FLEXIBLE (§14–17)."""

    nombre = models.CharField(max_length=120)
    definicion = models.JSONField()
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["empresa", "nombre"], name="horario_nombre_unico")]

    def __str__(self):
        d = self.definicion or {}
        if d.get("tipo") == "FIJO":
            return f"{self.nombre} ({d.get('inicio')}–{d.get('fin')})"
        if d.get("tipo") == "FLEXIBLE":
            return f"{self.nombre} (flexible, {d.get('duracion_esperada_min', 0) // 60} h)"
        return self.nombre


class CredencialInstalacion(ModeloDeEmpresa):
    """Secreto de una instalación. Solo se guarda su SHA-256; el valor se entrega una vez al dispositivo."""

    class Uso(models.TextChoices):
        ACTIVACION = "ACTIVACION", "Activación (un solo uso)"
        SESION = "SESION", "Sesión del dispositivo"

    instalacion = models.ForeignKey(Instalacion, on_delete=models.CASCADE, related_name="credenciales")
    uso = models.CharField(max_length=12, choices=Uso.choices)
    huella = models.CharField(max_length=64)
    creada = models.DateTimeField(auto_now_add=True)
    expira = models.DateTimeField(null=True)
    usada = models.DateTimeField(null=True)

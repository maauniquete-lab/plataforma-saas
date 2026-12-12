from zoneinfo import available_timezones

from django import forms

from checador.models import Horario, Instalacion, Trabajador
from plataforma.organizacion.models import Centro


class Entrar(forms.Form):
    correo = forms.EmailField()
    contrasena = forms.CharField(widget=forms.PasswordInput)


def _opcional(modelo):
    """El queryset real se fija en __init__, dentro de la empresa activa; al importar no hay empresa."""
    return forms.ModelChoiceField(queryset=modelo.sin_filtro.none(), required=False)


class TrabajadorForm(forms.ModelForm):
    centro = _opcional(Centro)
    horario = _opcional(Horario)

    class Meta:
        model = Trabajador
        fields = ["identificador_interno", "nombre", "estado", "centro", "horario", "correo", "telefono"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["centro"].queryset = Centro.objects.filter(activo=True).order_by("nombre")
        self.fields["horario"].queryset = Horario.objects.order_by("nombre")

    def validate_unique(self):
        # La unicidad por empresa la garantiza la base; aquí se revisa dentro de la empresa activa.
        ident = self.cleaned_data.get("identificador_interno")
        otros = Trabajador.objects.filter(identificador_interno=ident)
        if self.instance.pk:
            otros = otros.exclude(pk=self.instance.pk)
        if ident and otros.exists():
            self.add_error("identificador_interno", "Ya existe un trabajador con ese identificador.")


class CentroForm(forms.ModelForm):
    zona_horaria = forms.ChoiceField(
        choices=[(z, z) for z in sorted(available_timezones()) if z.startswith("America/")], initial="America/Mexico_City"
    )

    class Meta:
        model = Centro
        fields = ["nombre", "zona_horaria"]

    def validate_unique(self):
        nombre = self.cleaned_data.get("nombre")
        if nombre and Centro.objects.filter(nombre=nombre).exists():
            self.add_error("nombre", "Ya existe un centro con ese nombre.")


ZONAS_MX = [
    "America/Mexico_City", "America/Monterrey", "America/Merida", "America/Cancun", "America/Chihuahua",
    "America/Ciudad_Juarez", "America/Hermosillo", "America/Mazatlan", "America/Tijuana", "America/Matamoros",
    "America/Ojinaga", "America/Bahia_Banderas",
]


class HorarioForm(forms.Form):
    """Arma la `definicion` del contrato del núcleo (FIJO o FLEXIBLE)."""

    nombre = forms.CharField(max_length=120)
    tipo = forms.ChoiceField(choices=[("FIJO", "Fijo"), ("FLEXIBLE", "Flexible")])
    zona_horaria = forms.ChoiceField(choices=[(z, z) for z in ZONAS_MX])
    inicio = forms.TimeField(required=False, widget=forms.TimeInput(attrs={"type": "time"}))
    fin = forms.TimeField(required=False, widget=forms.TimeInput(attrs={"type": "time"}))
    comida_inicio = forms.TimeField(required=False, widget=forms.TimeInput(attrs={"type": "time"}))
    comida_fin = forms.TimeField(required=False, widget=forms.TimeInput(attrs={"type": "time"}))
    tolerancia_entrada_min = forms.IntegerField(required=False, min_value=0, max_value=120)
    duracion_esperada_min = forms.IntegerField(required=False, min_value=30, max_value=24 * 60)
    comida_min = forms.IntegerField(required=False, min_value=0, max_value=240)

    def clean_nombre(self):
        nombre = self.cleaned_data["nombre"]
        if Horario.objects.filter(nombre=nombre).exists():
            raise forms.ValidationError("Ya existe un horario con ese nombre.")
        return nombre

    def clean(self):
        d = super().clean()
        hhmm = lambda t: t.strftime("%H:%M")  # noqa: E731
        if d.get("tipo") == "FIJO":
            if not (d.get("inicio") and d.get("fin")):
                raise forms.ValidationError("Un horario fijo necesita hora de entrada y de salida.")
            if bool(d.get("comida_inicio")) != bool(d.get("comida_fin")):
                raise forms.ValidationError("La comida necesita inicio y fin, o ninguno.")
            definicion = {"tipo": "FIJO", "zona_horaria": d["zona_horaria"], "inicio": hhmm(d["inicio"]), "fin": hhmm(d["fin"])}
            if d.get("comida_inicio"):
                definicion["comida"] = {"inicio": hhmm(d["comida_inicio"]), "fin": hhmm(d["comida_fin"])}
            definicion["tolerancia_entrada_min"] = d.get("tolerancia_entrada_min") or 0
        elif d.get("tipo") == "FLEXIBLE":
            if not d.get("duracion_esperada_min"):
                raise forms.ValidationError("Un horario flexible necesita la duración esperada.")
            definicion = {
                "tipo": "FLEXIBLE", "zona_horaria": d["zona_horaria"],
                "duracion_esperada_min": d["duracion_esperada_min"], "comida_min": d.get("comida_min") or 0,
            }
        else:
            return d
        d["definicion"] = definicion
        return d


class InstalacionForm(forms.ModelForm):
    centro = _opcional(Centro)
    trabajador = _opcional(Trabajador)

    class Meta:
        model = Instalacion
        fields = ["tipo", "nombre", "centro", "trabajador"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["centro"].queryset = Centro.objects.filter(activo=True).order_by("nombre")
        self.fields["trabajador"].queryset = Trabajador.objects.filter(estado=Trabajador.Estado.ACTIVO).order_by("nombre")

    def clean(self):
        datos = super().clean()
        if datos.get("tipo") == Instalacion.Tipo.PERSONAL and not datos.get("trabajador"):
            self.add_error("trabajador", "Un dispositivo personal debe pertenecer a un trabajador.")
        if datos.get("tipo") == Instalacion.Tipo.KIOSCO:
            datos["trabajador"] = None
        return datos


class Motivo(forms.Form):
    motivo = forms.CharField(max_length=300, widget=forms.TextInput, required=True)


class Rango(forms.Form):
    desde = forms.DateField(widget=forms.DateInput(attrs={"type": "date"}))
    hasta = forms.DateField(widget=forms.DateInput(attrs={"type": "date"}))

    def clean(self):
        datos = super().clean()
        d, h = datos.get("desde"), datos.get("hasta")
        if d and h:
            if h < d:
                raise forms.ValidationError("La fecha final es anterior a la inicial.")
            if (h - d).days > 92:
                raise forms.ValidationError("El rango máximo es de 93 días.")
        return datos

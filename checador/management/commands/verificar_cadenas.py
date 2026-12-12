"""Recalcula la cadena de hashes de cada empresa (§79). Lo usan la restauración semanal y los simulacros."""
import json

from django.core.management.base import BaseCommand, CommandError

from checador.checadas import verificar_cadena
from checador.models import Checada
from plataforma.identidad.models import Empresa
from plataforma.tenancy.contexto import en_empresa


class Command(BaseCommand):
    help = "Verifica la cadena de integridad de las checadas de todas las empresas."

    def handle(self, *args, **opciones):
        resultados, rotas = [], 0
        for empresa in Empresa.objects.order_by("creada"):
            with en_empresa(empresa.id):
                v = verificar_cadena()
                total = Checada.objects.count()
            rotas += not v.integra
            resultados.append(
                {"empresa": str(empresa.id), "integra": v.integra, "revisadas": v.revisadas, "total": total,
                 "primer_error": v.primer_error}
            )
        self.stdout.write(json.dumps({"empresas": len(resultados), "rotas": rotas, "detalle": resultados}, indent=2))
        if rotas:
            raise CommandError(f"{rotas} empresa(s) con la cadena rota")

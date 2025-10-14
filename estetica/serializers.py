from rest_framework import serializers
from decimal import Decimal
from datetime import datetime
from django.utils.dateparse import parse_datetime

# Serializer para validar los datos de entrada al registrar un usuario
class UsuarioSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=100)
    password = serializers.CharField(max_length=100)
    telefono = serializers.CharField(max_length=15, required=False, allow_blank=True)
    genero = serializers.ChoiceField(choices=['M', 'F', 'O'])
    nombre = serializers.CharField(max_length=100)
    id_rol = serializers.IntegerField()


    def validate_id_rol(self, value):
        if value not in [1, 2, 3, 4]:  # admin, cliente, empleado, dueno
            raise serializers.ValidationError("ID de rol no válido")
        return value

    def validate_genero(self, value):
        if value not in ['M', 'F', 'O']:
            raise serializers.ValidationError("Género debe ser M, F u O")
        return value

# Serializer para el login 
class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField()

# Serializer para registrar un dueño   
class RegistrarDuenoSerializer(serializers.Serializer):
    id_usuario = serializers.IntegerField(min_value=1)
    
# Serializer para crear una estética
class CrearEsteticaSerializer(serializers.Serializer):
    nombre = serializers.CharField(
        max_length=100, 
        help_text="Nombre de la estética"
    )
    descripcion = serializers.CharField(
        required=False, 
        allow_blank=True, 
        help_text="Descripción de la estética"
    )
    id_dueno = serializers.IntegerField(
        min_value=1,
        help_text="ID del dueño de la estética"
    )
    direccion = serializers.CharField(
        help_text="Dirección completa de la estética"
    )
    latitud = serializers.DecimalField(
        max_digits=10, 
        decimal_places=8,
        help_text="Latitud geográfica"
    )
    longitud = serializers.DecimalField(
        max_digits=11, 
        decimal_places=8,
        help_text="Longitud geográfica"
    )
    ciudad = serializers.CharField(
        max_length=100,
        help_text="Ciudad donde se encuentra la estética"
    )
    municipio = serializers.CharField(
        max_length=100,
        help_text="Municipio donde se encuentra la estética"
    )
    departamento = serializers.CharField(
        max_length=100,
        help_text="Departamento donde se encuentra la estética"
    )
    barrio = serializers.CharField(
        max_length=100, 
        required=False, 
        allow_blank=True,
        help_text="Barrio donde se encuentra la estética"
    )
    telefono = serializers.CharField(
        max_length=15, 
        required=False, 
        allow_blank=True,
        help_text="Teléfono de contacto"
    )
    email = serializers.EmailField(
        required=False, 
        allow_blank=True,
        help_text="Email de contacto"
    )
    horario_atencion = serializers.CharField(
        required=False, 
        allow_blank=True,
        help_text="Horario de atención"
    )

    def validate_latitud(self, value):
        """Validar que la latitud esté en rango válido"""
        if not (-90 <= value <= 90):
            raise serializers.ValidationError("La latitud debe estar entre -90 y 90")
        return float(value)

    def validate_longitud(self, value):
        """Validar que la longitud esté en rango válido"""
        if not (-180 <= value <= 180):
            raise serializers.ValidationError("La longitud debe estar entre -180 y 180")
        return float(value)

    def validate_id_dueno(self, value):
        """Validar que el dueño exista"""
        from django.db import connection
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1 FROM duenos WHERE id_dueno = %s", [value])
            if not cursor.fetchone():
                raise serializers.ValidationError("El dueño especificado no existe")
        return value

    def validate_email(self, value):
        """Validar que el email no esté en uso si se proporciona"""
        if value:
            from django.db import connection
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT 1 FROM esteticas WHERE email = %s AND activa = TRUE", 
                    [value]
                )
                if cursor.fetchone():
                    raise serializers.ValidationError("El email ya está registrado para otra estética")
        return value
    nombre = serializers.CharField(max_length=100)
    descripcion = serializers.CharField(required=False, allow_blank=True)
    id_dueno = serializers.IntegerField()
    direccion = serializers.CharField()
    latitud = serializers.DecimalField(max_digits=10, decimal_places=8)
    longitud = serializers.DecimalField(max_digits=11, decimal_places=8)
    ciudad = serializers.CharField(max_length=100)
    municipio = serializers.CharField(max_length=100)
    departamento = serializers.CharField(max_length=100)
    barrio = serializers.CharField(max_length=100, required=False, allow_blank=True)
    telefono = serializers.CharField(max_length=15, required=False, allow_blank=True)
    email = serializers.EmailField(required=False, allow_blank=True)
    horario_atencion = serializers.CharField(required=False, allow_blank=True)

    def validate_latitud(self, value):
        """Validar que la latitud esté en rango válido"""
        if not (-90 <= value <= 90):
            raise serializers.ValidationError("La latitud debe estar entre -90 y 90")
        return value

    def validate_longitud(self, value):
        """Validar que la longitud esté en rango válido"""
        if not (-180 <= value <= 180):
            raise serializers.ValidationError("La longitud debe estar entre -180 y 180")
        return value
    
class CrearCitaSerializer(serializers.Serializer):
    id_estetica = serializers.IntegerField()
    id_servicio = serializers.IntegerField()
    inicio_cita = serializers.DateTimeField()
    fin_cita = serializers.DateTimeField()
    estado_cita = serializers.CharField(max_length=30, required=False, default='PENDIENTE')
    foto_referencia_url = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    notas = serializers.CharField(required=False, allow_null=True, allow_blank=True)

    def validate(self, data):
        inicio = data['inicio_cita']
        fin = data['fin_cita']
        if fin <= inicio:
            raise serializers.ValidationError("fin_cita debe ser mayor que inicio_cita")
        return data

class CancelarCitaSerializer(serializers.Serializer):
    id_cita = serializers.IntegerField()
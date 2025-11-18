from rest_framework import serializers
from rest_framework import serializers
from decimal import Decimal, InvalidOperation
from datetime import time

class UsuarioSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=100)
    password = serializers.CharField(max_length=100, write_only=True)
    telefono = serializers.CharField(max_length=15, required=False, allow_blank=True, default='')
    genero = serializers.ChoiceField(choices=['M', 'F', 'O'])
    nombre = serializers.CharField(max_length=100)
    id_rol = serializers.IntegerField()

    def validate_id_rol(self, value):
        if value not in [1, 2, 3, 4]:  # admin, cliente, empleado, dueno
            raise serializers.ValidationError("ID de rol no válido. Debe ser 1, 2, 3 o 4")
        return value

    def validate_telefono(self, value):
        if value and not value.replace('+', '').replace(' ', '').isdigit():
            raise serializers.ValidationError("El teléfono debe contener solo números y símbolos válidos")
        return value

class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)

class RegistrarDuenoSerializer(serializers.Serializer):
    id_usuario = serializers.IntegerField(min_value=1)
    
    def validate_id_usuario(self, value):
        # Aquí podrías agregar validación para verificar que el usuario existe
        if value <= 0:
            raise serializers.ValidationError("ID de usuario debe ser mayor a 0")
        return value



class CrearEsteticaSerializer(serializers.Serializer):
    nombre = serializers.CharField(max_length=100)
    descripcion = serializers.CharField(required=False, allow_blank=True, default='')
    telefono = serializers.CharField(max_length=15, required=False, allow_blank=True, default='')
    email = serializers.EmailField(max_length=100, required=False, allow_blank=True, default='')
    horario_apertura = serializers.TimeField()
    horario_cierre = serializers.TimeField()
    direccion = serializers.CharField()
    latitud = serializers.DecimalField(max_digits=10, decimal_places=8)
    longitud = serializers.DecimalField(max_digits=11, decimal_places=8)
    ciudad = serializers.CharField(max_length=100)
    departamento = serializers.CharField(max_length=100)
    pais = serializers.CharField(max_length=100, required=False, default='Colombia')
    barrio = serializers.CharField(max_length=100, required=False, allow_blank=True, default='')
    codigo_postal = serializers.CharField(max_length=20, required=False, allow_blank=True, default='')
    referencias = serializers.CharField(required=False, allow_blank=True, default='')
    
    # Imagen opcional para pruebas
    imagen_principal = serializers.ImageField(
        required=False,
        allow_null=True,
        help_text="Imagen principal de la estética"
    )

    def validate(self, data):
        if data['horario_apertura'] >= data['horario_cierre']:
            raise serializers.ValidationError({
                'horario_apertura': 'El horario de apertura debe ser antes del horario de cierre'
            })
        
        latitud = float(data['latitud'])
        longitud = float(data['longitud'])
        
        if not (-90 <= latitud <= 90):
            raise serializers.ValidationError({
                'latitud': 'La latitud debe estar entre -90 y 90 grados'
            })
        
        if not (-180 <= longitud <= 180):
            raise serializers.ValidationError({
                'longitud': 'La longitud debe estar entre -180 y 180 grados'
            })
        
        telefono = data.get('telefono', '')
        if telefono and not telefono.replace('+', '').replace(' ', '').isdigit():
            raise serializers.ValidationError({
                'telefono': 'El teléfono debe contener solo números y símbolos válidos'
            })
        
        return data
    
class ServicioSerializer(serializers.Serializer):
    id_servicio = serializers.IntegerField(read_only=True)
    id_estetica = serializers.IntegerField(required=True)
    nombre = serializers.CharField(max_length=100)
    duracion = serializers.IntegerField(min_value=1, help_text="Duración en minutos")
    precio = serializers.DecimalField(max_digits=10, decimal_places=2)
    foto = serializers.ImageField(required=False, allow_null=True)  # Cambiado a ImageField
    descripcion = serializers.CharField(required=False, allow_blank=True, default='')
    estado_servicio = serializers.BooleanField(default=True)

    def validate_precio(self, value):
        if value <= 0:
            raise serializers.ValidationError("El precio debe ser mayor a 0")
        return value

    def validate_duracion(self, value):
        if value <= 0:
            raise serializers.ValidationError("La duración debe ser mayor a 0 minutos")
        return value
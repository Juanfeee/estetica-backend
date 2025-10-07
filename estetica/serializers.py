from rest_framework import serializers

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
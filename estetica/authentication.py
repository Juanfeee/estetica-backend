from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import InvalidToken, AuthenticationFailed
from django.db import connection

class CustomJWTAuthentication(JWTAuthentication):
    def get_user(self, validated_token):
        try:
            # Obtener el user_id del token
            user_id = validated_token['user_id']
            
            # Buscar el usuario en tu tabla personalizada usando procedimientos almacenados
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT id_usuario, email, nombre FROM usuarios WHERE id_usuario = %s",
                    [user_id]
                )
                usuario = cursor.fetchone()
            
            if not usuario:
                raise AuthenticationFailed('User not found', code='user_not_found')
            
            # Crear un objeto usuario simple con los datos
            from django.contrib.auth.models import User
            user = User()
            user.id = usuario[0]  # id_usuario
            user.username = usuario[1]  # email
            user.email = usuario[1]  # email
            user.first_name = usuario[2]  # nombre
            
            # Agregar datos adicionales como atributos
            user.user_id = usuario[0]
            user.id_rol = validated_token.get('id_rol')
            
            return user
            
        except Exception as e:
            raise AuthenticationFailed('User not found', code='user_not_found')
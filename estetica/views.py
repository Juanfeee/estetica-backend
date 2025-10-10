from django.shortcuts import render

from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response
from django.db import connection
from .serializers import CrearEsteticaSerializer, LoginSerializer, UsuarioSerializer
from rest_framework_simplejwt.tokens import RefreshToken
from .serializers import RegistrarDuenoSerializer



# API para registrar un usuario
@api_view(['POST'])
def registrar_usuario_api(request):
    """
    API para registrar un usuario usando el procedimiento almacenado
    """
    serializer = UsuarioSerializer(data=request.data)
    
    if serializer.is_valid():
        datos_validados = serializer.validated_data
        
        try:
            # Llamar al procedimiento almacenado (sin campos de ubicación)
            with connection.cursor() as cursor:
                cursor.callproc('registrar_usuario', [
                    datos_validados['email'],
                    datos_validados['password'],
                    datos_validados.get('telefono', ''),
                    datos_validados['genero'],
                    datos_validados['nombre'],
                    datos_validados['id_rol']
                ])
                resultado = cursor.fetchone()
                id_usuario = resultado[0]
            
            return Response({
                'estado': 'éxito',
                'id_usuario': id_usuario,
                'mensaje': 'Usuario registrado correctamente'
            }, status=status.HTTP_201_CREATED)
            
        except Exception as e:
            return Response({
                'estado': 'error',
                'mensaje': str(e)
            }, status=status.HTTP_400_BAD_REQUEST)
    
    else:
        return Response({
            'estado': 'error',
            'mensaje': 'Datos inválidos',
            'errores': serializer.errors
        }, status=status.HTTP_400_BAD_REQUEST)

#Api para el login
@api_view(['POST'])
def login_usuario_api(request):
    """
    API para autenticar usuario y retornar JWT
    """
    serializer = LoginSerializer(data=request.data)
    
    if serializer.is_valid():
        email = serializer.validated_data['email']
        password = serializer.validated_data['password']
        
        try:
            # Verificar credenciales
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT id_usuario, email, nombre, id_rol FROM usuarios WHERE email = %s AND password = %s",
                    [email, password]
                )
                usuario = cursor.fetchone()
            
            if usuario:
                
                # Crear tokens JWT manualmente
                refresh = RefreshToken()
                
                # Agregar datos personalizados al token
                refresh['user_id'] = usuario[0]
                refresh['email'] = usuario[1]
                refresh['nombre'] = usuario[2]
                refresh['id_rol'] = usuario[3]
                
                return Response({
                    'estado': 'éxito',
                    'mensaje': 'Login exitoso',
                    'tokens': {
                        'access': str(refresh.access_token),
                        'refresh': str(refresh)
                    }
                }, status=status.HTTP_200_OK)
            else:
                return Response({
                    'estado': 'error',
                    'mensaje': 'Credenciales inválidas'
                }, status=status.HTTP_401_UNAUTHORIZED)
                
        except Exception as e:
            return Response({
                'estado': 'error',
                'mensaje': f'Error en el servidor: {str(e)}'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    else:
        return Response({
            'estado': 'error',
            'mensaje': 'Datos inválidos',
            'errores': serializer.errors
        }, status=status.HTTP_400_BAD_REQUEST)


#Api para registrar un usuario dueño
@api_view(['POST'])
def registrar_dueno_api(request):
    """
    API para registrar un usuario como dueño
    """
    serializer = RegistrarDuenoSerializer(data=request.data)
    
    if not serializer.is_valid():
        return Response({
            'estado': 'error',
            'mensaje': 'Datos inválidos',
            'errores': serializer.errors
        }, status=status.HTTP_400_BAD_REQUEST)

    id_usuario = serializer.validated_data['id_usuario']

    try:
        with connection.cursor() as cursor:
            cursor.callproc('registrar_dueno', [id_usuario])
            resultado = cursor.fetchone()
            id_dueno = resultado[0]

        return Response({
            'estado': 'éxito',
            'id_dueno': id_dueno,
            'mensaje': 'Dueño registrado correctamente'
        }, status=status.HTTP_201_CREATED)

    except Exception as e:
        error_message = str(e)
        return Response({
            'estado': 'error',
            'mensaje': error_message
        }, status=status.HTTP_400_BAD_REQUEST)
        



#Api para crear una estetica


@api_view(['POST'])
def crear_estetica_api(request):

    if request.method == 'POST':
        serializer = CrearEsteticaSerializer(data=request.data)
        
        if not serializer.is_valid():
            return Response({
                'estado': 'error',
                'mensaje': 'Datos inválidos',
                'errores': serializer.errors
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            datos = serializer.validated_data
            
            with connection.cursor() as cursor:
                # Llamar al procedimiento almacenado
                cursor.callproc('crear_estetica', [
                    datos['nombre'],
                    datos.get('descripcion', ''),
                    datos['id_dueno'],
                    datos['direccion'],
                    datos['latitud'],  # Ya convertido a float por el serializer
                    datos['longitud'], # Ya convertido a float por el serializer
                    datos['ciudad'],
                    datos['municipio'],
                    datos['departamento'],
                    datos.get('barrio', ''),
                    datos.get('telefono', ''),
                    datos.get('email', ''),
                    datos.get('horario_atencion', '')
                ])
                
                # Obtener el resultado (ID de la estética creada)
                resultado = cursor.fetchone()
                id_estetica = resultado[0] if resultado else None
                
                if id_estetica:
                    return Response({
                        'estado': 'éxito',
                        'id_estetica': id_estetica,
                        'mensaje': 'Estética creada correctamente'
                    }, status=status.HTTP_201_CREATED)
                else:
                    return Response({
                        'estado': 'error',
                        'mensaje': 'No se pudo obtener el ID de la estética creada'
                    }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

        except Exception as e:
            error_message = str(e)
            
            # Manejar errores específicos
            if 'ya está registrado' in error_message.lower():
                return Response({
                    'estado': 'error',
                    'mensaje': error_message
                }, status=status.HTTP_409_CONFLICT)
                
            elif 'dueño con id' in error_message.lower() and 'no existe' in error_message.lower():
                return Response({
                    'estado': 'error',
                    'mensaje': error_message
                }, status=status.HTTP_404_NOT_FOUND)
                
            elif 'validación' in error_message.lower() or 'duplicado' in error_message.lower():
                return Response({
                    'estado': 'error',
                    'mensaje': error_message
                }, status=status.HTTP_400_BAD_REQUEST)
                
            else:
                return Response({
                    'estado': 'error',
                    'mensaje': f'Error al crear la estética: {error_message}'
                }, status=status.HTTP_400_BAD_REQUEST)
    """
    API para crear una nueva estética usando el procedimiento almacenado
    """
    serializer = CrearEsteticaSerializer(data=request.data)
    
    if not serializer.is_valid():
        return Response({
            'estado': 'error',
            'mensaje': 'Datos inválidos',
            'errores': serializer.errors
        }, status=status.HTTP_400_BAD_REQUEST)

    try:
        # Extraer datos validados
        datos = serializer.validated_data
        
        # Llamar al procedimiento almacenado
        with connection.cursor() as cursor:
            cursor.callproc('crear_estetica', [
                datos['nombre'],
                datos.get('descripcion', ''),
                datos['id_dueno'],
                datos['direccion'],
                datos['latitud'],
                datos['longitud'],
                datos['ciudad'],
                datos['municipio'],
                datos['departamento'],
                datos.get('barrio', ''),
                datos.get('telefono', ''),
                datos.get('email', ''),
                datos.get('horario_atencion', '')
            ])
            
            # Obtener el resultado del procedimiento almacenado
            resultado = cursor.fetchone()
            
            # El procedimiento retorna JSON, así que lo parseamos
            if resultado and resultado[0]:
                resultado_json = resultado[0]
                return Response(resultado_json, status=status.HTTP_201_CREATED)
            else:
                return Response({
                    'estado': 'error',
                    'mensaje': 'No se recibió respuesta del servidor'
                }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    except Exception as e:
        error_message = str(e)
        
        # Manejar errores específicos de PostgreSQL
        if 'ya está registrado' in error_message.lower():
            return Response({
                'estado': 'error',
                'mensaje': error_message
            }, status=status.HTTP_409_CONFLICT)
        elif 'no existe' in error_message.lower():
            return Response({
                'estado': 'error',
                'mensaje': error_message
            }, status=status.HTTP_404_NOT_FOUND)
        elif 'validación' in error_message.lower():
            return Response({
                'estado': 'error',
                'mensaje': error_message
            }, status=status.HTTP_400_BAD_REQUEST)
        else:
            return Response({
                'estado': 'error',
                'mensaje': f'Error al crear la estética: {error_message}'
            }, status=status.HTTP_400_BAD_REQUEST)
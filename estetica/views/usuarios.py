from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django.db import connection
from ..serializers import LoginSerializer, UsuarioSerializer, RegistrarDuenoSerializer
from rest_framework_simplejwt.tokens import RefreshToken
import logging

logger = logging.getLogger(__name__)

class DatabaseService:
    """Servicio para manejar operaciones de base de datos"""
    
    @staticmethod
    def call_procedure(proc_name, params):
        """Ejecuta procedimiento almacenado y retorna resultados"""
        try:
            with connection.cursor() as cursor:
                cursor.callproc(proc_name, params)
                
                # Manejar diferentes tipos de retorno
                if cursor.description:
                    columns = [col[0] for col in cursor.description]
                    results = [dict(zip(columns, row)) for row in cursor.fetchall()]
                    return True, results, "Success"
                else:
                    # Para procedimientos que no retornan tabla
                    try:
                        if cursor.nextset():
                            if cursor.description:
                                columns = [col[0] for col in cursor.description]
                                result_data = cursor.fetchone()
                                if result_data:
                                    result_dict = dict(zip(columns, result_data))
                                    return result_dict.get('success', True), [result_dict], result_dict.get('mensaje', 'Success')
                    except:
                        pass
                    
                    return True, [], "Success"
                    
        except Exception as e:
            logger.error(f"Error en procedimiento {proc_name}: {str(e)}")
            return False, [], str(e)
    
    @staticmethod
    def call_function(func_name, params):
        """Ejecuta función PostgreSQL"""
        try:
            with connection.cursor() as cursor:
                # Para funciones que retornan un valor escalar
                placeholders = ', '.join(['%s'] * len(params))
                cursor.execute(f"SELECT {func_name}({placeholders})", params)
                result = cursor.fetchone()
                
                if result:
                    return True, result[0], "Success"
                return False, None, "No result"
                
        except Exception as e:
            logger.error(f"Error en función {func_name}: {str(e)}")
            return False, None, str(e)

# API para registrar un usuario
@api_view(['POST'])
def registrar_usuario_api(request):
    """
    API para registrar un usuario usando el procedimiento almacenado
    """
    serializer = UsuarioSerializer(data=request.data)
    
    if not serializer.is_valid():
        return Response({
            'success': False,
            'message': 'Datos inválidos',
            'errors': serializer.errors
        }, status=status.HTTP_400_BAD_REQUEST)
    
    datos_validados = serializer.validated_data
    
    # Llamar a la función PostgreSQL
    success, id_usuario, message = DatabaseService.call_function('registrar_usuario', [
        datos_validados['email'],
        datos_validados['password'],
        datos_validados.get('telefono', ''),
        datos_validados['genero'],
        datos_validados['nombre'],
        datos_validados['id_rol']
    ])
    
    if success and id_usuario:
        response_data = {
            'success': True,
            'id_usuario': id_usuario,
            'message': 'Usuario registrado correctamente'
        }
        
        # Si el rol es 4 (dueño), buscar y agregar el id_dueno a la respuesta
        if datos_validados['id_rol'] == 4:
            try:
                with connection.cursor() as cursor:
                    cursor.execute(
                        "SELECT id_dueno FROM duenos WHERE id_usuario = %s",
                        [id_usuario]
                    )
                    dueno = cursor.fetchone()
                    if dueno:
                        response_data['id_dueno'] = dueno[0]
                        response_data['message'] = 'Usuario registrado como dueño correctamente'
            except Exception as e:
                logger.error(f"Error obteniendo id_dueno: {str(e)}")
        
        return Response(response_data, status=status.HTTP_201_CREATED)
    else:
        return Response({
            'success': False,
            'message': message
        }, status=status.HTTP_400_BAD_REQUEST)

# API para el login
@api_view(['POST'])
def login_usuario_api(request):
    """
    API para autenticar usuario y retornar JWT
    """
    serializer = LoginSerializer(data=request.data)
    
    if not serializer.is_valid():
        return Response({
            'success': False,
            'message': 'Datos inválidos',
            'errors': serializer.errors
        }, status=status.HTTP_400_BAD_REQUEST)
    
    email = serializer.validated_data['email']
    password = serializer.validated_data['password']
    
    try:
        # Verificar credenciales y obtener información completa
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT 
                    u.id_usuario, 
                    u.email, 
                    u.nombre, 
                    u.id_rol,
                    COALESCE(d.id_dueno, NULL) as id_dueno
                FROM usuarios u 
                LEFT JOIN duenos d ON u.id_usuario = d.id_usuario
                WHERE u.email = %s AND u.password = %s
            """, [email, password])
            usuario = cursor.fetchone()
        
        if usuario:
            id_usuario, email, nombre, id_rol, id_dueno = usuario
            
            # Crear tokens JWT (CON id_rol e id_dueno)
            usuario_data = {
                'id_usuario': id_usuario,
                'email': email,
                'nombre': nombre,
                'id_rol': id_rol,
                'id_dueno': id_dueno  # Incluir id_dueno en la respuesta
            }
            
            refresh = RefreshToken()
            refresh['user_id'] = id_usuario    # id_usuario
            refresh['email'] = email           # email
            refresh['nombre'] = nombre         # nombre
            refresh['id_rol'] = id_rol         # id_rol 
            refresh['id_dueno'] = id_dueno     # id_dueno (puede ser None)
            
            return Response({
                'success': True,
                'message': 'Login exitoso',
                'user': usuario_data,  
                'tokens': {
                    'access': str(refresh.access_token),
                    'refresh': str(refresh)
                }
            }, status=status.HTTP_200_OK)
        else:
            return Response({
                'success': False,
                'message': 'Credenciales inválidas'
            }, status=status.HTTP_401_UNAUTHORIZED)
            
    except Exception as e:
        logger.error(f"Error en login: {str(e)}")
        return Response({
            'success': False,
            'message': 'Error en el servidor'
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

# API para registrar un usuario dueño
@api_view(['POST'])
def registrar_dueno_api(request):
    """
    API para registrar un usuario como dueño
    """
    serializer = RegistrarDuenoSerializer(data=request.data)
    
    if not serializer.is_valid():
        return Response({
            'success': False,
            'message': 'Datos inválidos',
            'errors': serializer.errors
        }, status=status.HTTP_400_BAD_REQUEST)

    id_usuario = serializer.validated_data['id_usuario']

    # Llamar a la función PostgreSQL
    success, result, message = DatabaseService.call_function('registrar_dueno', [id_usuario])
    
    if success and result:
        return Response({
            'success': True,
            'id_dueno': result,
            'message': 'Dueño registrado correctamente'
        }, status=status.HTTP_201_CREATED)
    else:
        return Response({
            'success': False,
            'message': message
        }, status=status.HTTP_400_BAD_REQUEST)

# API para obtener perfil de usuario
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def obtener_perfil_usuario_api(request):
    """
    API para obtener el perfil del usuario autenticado
    """
    try:
        user_id = request.user.id
        
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT 
                    u.id_usuario, u.email, u.nombre, u.telefono, u.genero, u.id_rol,
                    COALESCE(d.id_dueno, NULL) as id_dueno,
                    u.fecha_creacion, u.fecha_actualizacion
                FROM usuarios u 
                LEFT JOIN duenos d ON u.id_usuario = d.id_usuario
                WHERE u.id_usuario = %s
            """, [user_id])
            
            usuario = cursor.fetchone()
            
        if usuario:
            columnas = [col[0] for col in cursor.description]
            usuario_data = dict(zip(columnas, usuario))
            
            return Response({
                'success': True,
                'user': usuario_data
            }, status=status.HTTP_200_OK)
        else:
            return Response({
                'success': False,
                'message': 'Usuario no encontrado'
            }, status=status.HTTP_404_NOT_FOUND)
            
    except Exception as e:
        logger.error(f"Error obteniendo perfil: {str(e)}")
        return Response({
            'success': False,
            'message': 'Error en el servidor'
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
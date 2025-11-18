from django.shortcuts import render
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response
from django.db import connection
from .serializers import CrearEsteticaSerializer, LoginSerializer, UsuarioSerializer, RegistrarDuenoSerializer
from rest_framework_simplejwt.tokens import RefreshToken
import logging
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework_simplejwt.tokens import AccessToken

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


    try:
        user_id = request.user.id
        
        print(f"🔍 DEBUG - User ID extraído: {user_id}")
        
        with connection.cursor() as cursor:
            cursor.execute(
                """SELECT u.id_usuario, u.id_rol, d.id_dueno 
                   FROM usuarios u 
                   LEFT JOIN duenos d ON u.id_usuario = d.id_usuario 
                   WHERE u.id_usuario = %s""",
                [user_id]
            )
            usuario_info = cursor.fetchone()
        
        print(f"🔍 DEBUG - Info de BD: {usuario_info}")
        
        if not usuario_info:
            return Response({
                'success': False,
                'message': f'Usuario con ID {user_id} no encontrado'
            }, status=status.HTTP_404_NOT_FOUND)
        
        user_id_db, user_rol, id_dueno = usuario_info
        
        print(f"✅ id_usuario: {user_id_db}, rol: {user_rol}, id_dueno: {id_dueno}")
        
        if user_rol not in [1, 4]:
            return Response({
                'success': False,
                'message': f'No tienes permisos. Tu rol es: {user_rol}'
            }, status=status.HTTP_403_FORBIDDEN)
        
        if user_rol == 4 and not id_dueno:
            return Response({
                'success': False,
                'message': 'Usuario dueño no tiene registro en tabla duenos'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        # 🔍 DEBUG: Ver qué datos llegan del frontend
        print(f"📥 Datos recibidos del frontend: {request.data}")
        
        serializer = CrearEsteticaSerializer(data=request.data)
        
        # 🔍 DEBUG: Ver si el serializer es válido
        print(f"🔍 Serializer is_valid: {serializer.is_valid()}")
        
        if not serializer.is_valid():
            print(f"❌ Errores del serializer: {serializer.errors}")
            return Response({
                'success': False,
                'message': 'Datos inválidos',
                'errors': serializer.errors
            }, status=status.HTTP_400_BAD_REQUEST)
        
        datos = serializer.validated_data
        
        # Asignar id_dueno automáticamente
        if user_rol == 4:
            datos['id_dueno'] = id_dueno
        elif user_rol == 1:
            if 'id_dueno' not in datos or not datos['id_dueno']:
                return Response({
                    'success': False,
                    'message': 'Los administradores deben especificar un id_dueno'
                }, status=status.HTTP_400_BAD_REQUEST)
        
        # 🔍 DEBUG: Ver datos validados antes de enviar al SP
        print(f"📤 Datos a enviar al procedimiento almacenado:")
        print(f"   - nombre: {datos['nombre']}")
        print(f"   - id_dueno: {datos['id_dueno']}")
        print(f"   - horario_apertura: {datos['horario_apertura']}")
        print(f"   - horario_cierre: {datos['horario_cierre']}")
        print(f"   - latitud: {datos['latitud']}")
        print(f"   - longitud: {datos['longitud']}")
        print(f"   - ciudad: {datos['ciudad']}")
        print(f"   - departamento: {datos['departamento']}")
        
        # Llamar procedimiento almacenado
        success, results, message = DatabaseService.call_procedure('sp_crear_estetica', [
            datos['nombre'],
            datos.get('descripcion', ''),
            datos['id_dueno'],
            datos.get('telefono', ''),
            datos.get('email', ''),
            datos['horario_apertura'].strftime('%H:%M:%S'),
            datos['horario_cierre'].strftime('%H:%M:%S'),
            datos['direccion'],
            float(datos['latitud']),
            float(datos['longitud']),
            datos['ciudad'],
            datos['departamento'],
            datos.get('pais', 'Colombia'),
            datos.get('barrio', ''),
            datos.get('codigo_postal', ''),
            datos.get('referencias', '')
        ])
        
        # 🔍 DEBUG: Ver resultado del SP
        print(f"📊 Resultado del procedimiento almacenado:")
        print(f"   - success: {success}")
        print(f"   - results: {results}")
        print(f"   - message: {message}")
        
        if success and results:
            result_data = results[0]
            return Response({
                'success': result_data.get('resultado_success', True),
                'id_estetica': result_data.get('resultado_id'),
                'message': result_data.get('resultado_mensaje', 'Estética creada exitosamente')
            }, status=status.HTTP_201_CREATED)
        else:
            print(f"❌ Error del SP: {message}")
            return Response({
                'success': False,
                'message': message
            }, status=status.HTTP_400_BAD_REQUEST)
            
    except Exception as e:
        import traceback
        error_trace = traceback.format_exc()
        print(f"❌ EXCEPCIÓN COMPLETA:")
        print(error_trace)
        return Response({
            'success': False,
            'message': f'Error: {str(e)}'
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        
    try:
        # OPCIÓN 1: Usar request.user directamente (si Django Simple JWT está bien configurado)
        user_id = request.user.id
        
        # OPCIÓN 2: Si la opción 1 no funciona, extraer del token manualmente
        # from rest_framework_simplejwt.tokens import AccessToken
        # token = request.META.get('HTTP_AUTHORIZATION', '').split(' ')[1]
        # access_token = AccessToken(token)
        # user_id = access_token['user_id']
        
        print(f"🔍 DEBUG - User ID extraído: {user_id}")
        
        # Obtener info del usuario desde la BD
        with connection.cursor() as cursor:
            cursor.execute(
                """SELECT u.id_usuario, u.id_rol, d.id_dueno 
                   FROM usuarios u 
                   LEFT JOIN duenos d ON u.id_usuario = d.id_usuario 
                   WHERE u.id_usuario = %s""",
                [user_id]
            )
            usuario_info = cursor.fetchone()
        
        print(f"🔍 DEBUG - Info de BD: {usuario_info}")
        
        if not usuario_info:
            return Response({
                'success': False,
                'message': f'Usuario con ID {user_id} no encontrado en la base de datos'
            }, status=status.HTTP_404_NOT_FOUND)
        
        user_id_db, user_rol, id_dueno = usuario_info
        
        print(f"✅ id_usuario: {user_id_db}, rol: {user_rol}, id_dueno: {id_dueno}")
        
        # Verificar permisos
        if user_rol not in [1, 4]:
            return Response({
                'success': False,
                'message': f'No tienes permisos. Tu rol es: {user_rol}'
            }, status=status.HTTP_403_FORBIDDEN)
        
        # Si es dueño y no tiene id_dueno, ERROR
        if user_rol == 4 and not id_dueno:
            return Response({
                'success': False,
                'message': 'Tu usuario no está registrado como dueño en el sistema'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        # Resto de tu código...
        serializer = CrearEsteticaSerializer(data=request.data)
        
        if not serializer.is_valid():
            return Response({
                'success': False,
                'message': 'Datos inválidos',
                'errors': serializer.errors
            }, status=status.HTTP_400_BAD_REQUEST)
        
        datos = serializer.validated_data
        
        # Asignar id_dueno automáticamente si es rol 4
        if user_rol == 4:
            datos['id_dueno'] = id_dueno
        
        # Llamar procedimiento almacenado...
        success, results, message = DatabaseService.call_procedure('sp_crear_estetica', [
            datos['nombre'],
            datos.get('descripcion', ''),
            datos['id_dueno'],  # ← Aquí ya tiene el id_dueno
            datos.get('telefono', ''),
            datos.get('email', ''),
            datos['horario_apertura'].strftime('%H:%M:%S'),
            datos['horario_cierre'].strftime('%H:%M:%S'),
            datos['direccion'],
            float(datos['latitud']),
            float(datos['longitud']),
            datos['ciudad'],
            datos['departamento'],
            datos.get('pais', 'Colombia'),
            datos.get('barrio', ''),
            datos.get('codigo_postal', ''),
            datos.get('referencias', '')
        ])
        
        if success and results:
            result_data = results[0]
            return Response({
                'success': result_data.get('resultado_success', True),
                'id_estetica': result_data.get('resultado_id'),
                'message': result_data.get('resultado_mensaje', 'Estética creada exitosamente')
            }, status=status.HTTP_201_CREATED)
        else:
            return Response({
                'success': False,
                'message': message
            }, status=status.HTTP_400_BAD_REQUEST)
            
    except Exception as e:
        import traceback
        print(f"❌ ERROR: {traceback.format_exc()}")
        return Response({
            'success': False,
            'message': f'Error: {str(e)}'
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)    

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def crear_estetica_api(request):
    """
    Crear estética - Adaptada a tu estructura de BD
    """
    try:
        user_id = request.user.id
        print(f"🔍 User ID autenticado: {user_id}")
        
        # Obtener rol e id_dueno desde la base de datos
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT u.id_rol, COALESCE(d.id_dueno, NULL) as id_dueno
                FROM usuarios u 
                LEFT JOIN duenos d ON u.id_usuario = d.id_usuario
                WHERE u.id_usuario = %s
            """, [user_id])
            result = cursor.fetchone()
            
        if not result:
            return Response({
                'error': 'Usuario no encontrado'
            }, status=status.HTTP_404_NOT_FOUND)
            
        id_rol, id_dueno = result
        print(f"✅ Datos usuario - id_rol: {id_rol}, id_dueno: {id_dueno}")
        
        # Validar permisos
        if id_rol != 4:
            return Response({
                'error': 'Solo los dueños pueden crear estéticas'
            }, status=status.HTTP_403_FORBIDDEN)
            
        if not id_dueno:
            return Response({
                'error': 'Usuario no tiene id_dueno asignado'
            }, status=status.HTTP_400_BAD_REQUEST)

        # Validar datos del serializer
        serializer = CrearEsteticaSerializer(data=request.data)
        
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        datos_validados = serializer.validated_data.copy()

        # Procesar imagen si se proporcionó
        imagen_url = None
        imagen_nombre = None
        
        if 'imagen_principal' in request.FILES:
            imagen_principal = request.FILES['imagen_principal']
            
            # Generar nombre único para la imagen
            import uuid
            import os
            from django.core.files.storage import default_storage
            from django.core.files.base import ContentFile
            
            extension = os.path.splitext(imagen_principal.name)[1]
            nombre_unico = f"{uuid.uuid4()}{extension}"
            
            # Ruta donde se guardará la imagen
            ruta_imagen = f"esteticas/{nombre_unico}"
            
            # Guardar la imagen físicamente
            ruta_completa = default_storage.save(ruta_imagen, ContentFile(imagen_principal.read()))
            imagen_url = f"/media/{ruta_completa}"
            imagen_nombre = imagen_principal.name
            
            print(f"✅ Imagen guardada: {imagen_url}")

        # Insertar en BD - AHORA INCLUYENDO LOS CAMPOS DE IMAGEN
        with connection.cursor() as cursor:
            cursor.execute("""
                INSERT INTO esteticas 
                (nombre, descripcion, id_dueno, telefono, email, horario_apertura, 
                 horario_cierre, imagen_url, imagen_nombre, activa, fecha_creacion, fecha_actualizacion)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, NOW(), NOW())
                RETURNING id_estetica
            """, [
                datos_validados['nombre'],
                datos_validados.get('descripcion', ''),
                id_dueno,
                datos_validados.get('telefono', ''),
                datos_validados.get('email', ''),
                datos_validados['horario_apertura'],
                datos_validados['horario_cierre'],
                imagen_url,           # Nuevo campo
                imagen_nombre,        # Nuevo campo  
                True                  # activa = TRUE
            ])
            
            id_estetica = cursor.fetchone()[0]
            print(f"✅ Estética creada con ID: {id_estetica}")

            # Insertar ubicación
            cursor.execute("""
                INSERT INTO ubicaciones_estetica 
                (id_estetica, direccion, latitud, longitud, ciudad, departamento, 
                 pais, barrio, codigo_postal, referencias, es_principal)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """, [
                id_estetica,
                datos_validados['direccion'],
                float(datos_validados['latitud']),
                float(datos_validados['longitud']),
                datos_validados['ciudad'],
                datos_validados['departamento'],
                datos_validados.get('pais', 'Colombia'),
                datos_validados.get('barrio', ''),
                datos_validados.get('codigo_postal', ''),
                datos_validados.get('referencias', ''),
                True  # es_principal = TRUE
            ])

        return Response({
            'mensaje': 'Estética creada exitosamente',
            'id_estetica': id_estetica,
            'id_dueno': id_dueno,
            'imagen_subida': bool(imagen_url),
            'imagen_url': imagen_url
        }, status=status.HTTP_201_CREATED)

    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        print(f"🔍 Traceback: {traceback.format_exc()}")
        return Response({
            'error': 'Error interno del servidor'
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

# API para buscar estéticas cercanas
@api_view(['GET'])
def buscar_esteticas_cercanas_api(request):
    """
    API para buscar estéticas cercanas por geolocalización
    """
    latitud = request.GET.get('latitud')
    longitud = request.GET.get('longitud')
    radio_km = request.GET.get('radio_km', 5.0)
    limite = request.GET.get('limite', 10)
    
    if not latitud or not longitud:
        return Response({
            'success': False,
            'message': 'Se requieren latitud y longitud'
        }, status=status.HTTP_400_BAD_REQUEST)
    
    try:
        success, results, message = DatabaseService.call_procedure('sp_buscar_esteticas_cercanas', [
            float(latitud), float(longitud), float(radio_km), int(limite)
        ])
        
        return Response({
            'success': success,
            'data': results,
            'message': message,
            'total': len(results)
        }, status=status.HTTP_200_OK)
        
    except ValueError as e:
        return Response({
            'success': False,
            'message': 'Parámetros numéricos inválidos'
        }, status=status.HTTP_400_BAD_REQUEST)

# API para obtener estética por ID
@api_view(['GET'])
def obtener_estetica_api(request, id_estetica):
    """
    API para obtener información de una estética específica
    """
    success, results, message = DatabaseService.call_procedure('sp_obtener_estetica', [int(id_estetica)])
    
    if success and results:
        return Response({
            'success': True,
            'data': results[0],
            'message': 'Estética encontrada'
        }, status=status.HTTP_200_OK)
    else:
        return Response({
            'success': False,
            'message': message or 'Estética no encontrada'
        }, status=status.HTTP_404_NOT_FOUND)

# views.py
@api_view(['POST'])
@permission_classes([IsAuthenticated])
def crear_servicio_api(request):
    """
    Crear un nuevo servicio para una estética - Maneja foto como AgregarEstetica
    """
    try:
        # Verificar que el usuario es dueño de la estética
        user_id = request.user.id
        
        serializer = ServicioSerializer(data=request.data)
        if not serializer.is_valid():
            print(f"❌ Errores del serializer: {serializer.errors}")
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        datos = serializer.validated_data
        id_estetica = datos['id_estetica']

        print(f"📊 Datos del servicio recibidos: {datos}")

        # Verificar permisos
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT e.id_estetica, e.nombre
                FROM esteticas e 
                JOIN duenos d ON e.id_dueno = d.id_dueno 
                WHERE e.id_estetica = %s AND d.id_usuario = %s
            """, [id_estetica, user_id])
            
            resultado = cursor.fetchone()
            if not resultado:
                return Response({
                    'error': 'No tienes permisos para agregar servicios a esta estética'
                }, status=status.HTTP_403_FORBIDDEN)
            
            print(f"✅ Permisos verificados - Estética: {resultado[1]}")

        # Insertar servicio
        with connection.cursor() as cursor:
            # Procesar imagen si se proporciona (igual que en AgregarEstetica)
            foto_url = None
            if 'foto' in request.FILES:
                foto = request.FILES['foto']
                print(f"📸 Procesando foto: {foto.name}, tamaño: {foto.size} bytes")
                
                # Generar nombre único para la imagen (misma lógica que estéticas)
                import uuid
                import os
                from django.core.files.storage import default_storage
                from django.core.files.base import ContentFile
                
                extension = os.path.splitext(foto.name)[1]
                nombre_unico = f"{uuid.uuid4()}{extension}"
                ruta_foto = f"servicios/{id_estetica}/{nombre_unico}"  # Misma estructura de carpetas
                
                # Guardar la imagen físicamente
                ruta_completa = default_storage.save(ruta_foto, ContentFile(foto.read()))
                foto_url = f"/media/{ruta_completa}"
                
                print(f"✅ Foto guardada: {foto_url}")

            # Insertar en la base de datos
            cursor.execute("""
                INSERT INTO servicio 
                (id_estetica, nombre, duracion, precio, foto, descripcion, estado_servicio)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                RETURNING id_servicio
            """, [
                id_estetica,
                datos['nombre'],
                datos['duracion'],
                float(datos['precio']),
                foto_url,
                datos.get('descripcion', ''),
                datos.get('estado_servicio', True)
            ])
            
            id_servicio = cursor.fetchone()[0]
            print(f"✅ Servicio creado con ID: {id_servicio}")

        return Response({
            'mensaje': 'Servicio creado exitosamente',
            'id_servicio': id_servicio,
            'foto_subida': bool(foto_url),
            'foto_url': foto_url
        }, status=status.HTTP_201_CREATED)

    except Exception as e:
        print(f"❌ Error al crear servicio: {e}")
        import traceback
        print(f"🔍 Traceback completo: {traceback.format_exc()}")
        return Response({
            'error': 'Error interno del servidor al crear el servicio'
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

@api_view(['GET'])
def obtener_servicios_estetica_api(request, id_estetica):
    """
    Obtener todos los servicios de una estética - Incluye URLs completas de fotos
    """
    try:
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT 
                    id_servicio, nombre, duracion, precio, foto, descripcion, estado_servicio,
                    fecha_creacion, fecha_actualizacion
                FROM servicio 
                WHERE id_estetica = %s
                ORDER BY estado_servicio DESC, nombre
            """, [id_estetica])
            
            columnas = [col[0] for col in cursor.description]
            servicios = []
            
            for row in cursor.fetchall():
                servicio = dict(zip(columnas, row))
                
                # Construir URL completa de la foto (igual que en estéticas)
                if servicio['foto']:
                    servicio['foto_url'] = f"http://localhost:8000{servicio['foto']}"
                else:
                    servicio['foto_url'] = None
                
                servicios.append(servicio)

        return Response({
            'servicios': servicios,
            'total': len(servicios)
        })

    except Exception as e:
        print(f"❌ Error al obtener servicios: {e}")
        return Response({
            'error': 'Error al obtener los servicios'
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)



@api_view(['PUT'])
@permission_classes([IsAuthenticated])
def actualizar_servicio_api(request, id_servicio):
    """
    Actualizar un servicio existente - Maneja foto como AgregarEstetica
    """
    try:
        user_id = request.user.id
        print(f"🔄 Actualizando servicio {id_servicio}...")
        
        # Verificar permisos primero
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT s.id_servicio, s.id_estetica, s.foto
                FROM servicio s
                JOIN esteticas e ON s.id_estetica = e.id_estetica
                JOIN duenos d ON e.id_dueno = d.id_dueno 
                WHERE s.id_servicio = %s AND d.id_usuario = %s
            """, [id_servicio, user_id])
            
            resultado = cursor.fetchone()
            if not resultado:
                return Response({
                    'error': 'No tienes permisos para modificar este servicio'
                }, status=status.HTTP_403_FORBIDDEN)
            
            servicio_actual = {
                'id_servicio': resultado[0],
                'id_estetica': resultado[1],
                'foto_actual': resultado[2]
            }
        
        print(f"✅ Permisos verificados - Servicio: {servicio_actual}")

        serializer = ServicioSerializer(data=request.data, partial=True)
        if not serializer.is_valid():
            print(f"❌ Errores del serializer: {serializer.errors}")
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        datos = serializer.validated_data
        print(f"📊 Datos validados para actualizar: {datos}")

        # Actualizar servicio en la base de datos
        with connection.cursor() as cursor:
            # Construir query dinámica
            campos = []
            valores = []
            
            for campo, valor in datos.items():
                if campo != 'foto':  # Manejar foto por separado
                    campos.append(f"{campo} = %s")
                    if campo == 'precio':
                        valores.append(float(valor))
                    else:
                        valores.append(valor)
            
            # Procesar nueva imagen si se proporciona (IGUAL QUE CREAR)
            nueva_foto_url = servicio_actual['foto_actual']  # Mantener la actual por defecto
            
            if 'foto' in request.FILES:
                foto = request.FILES['foto']
                print(f"📸 Procesando nueva foto: {foto.name}, tamaño: {foto.size} bytes")
                
                # Generar nombre único para la imagen
                import uuid
                import os
                from django.core.files.storage import default_storage
                from django.core.files.base import ContentFile
                
                extension = os.path.splitext(foto.name)[1]
                nombre_unico = f"{uuid.uuid4()}{extension}"
                ruta_foto = f"servicios/{servicio_actual['id_estetica']}/{nombre_unico}"
                
                # Guardar la nueva imagen físicamente
                ruta_completa = default_storage.save(ruta_foto, ContentFile(foto.read()))
                nueva_foto_url = f"/media/{ruta_completa}"
                
                # Eliminar la foto anterior si existe
                if servicio_actual['foto_actual']:
                    try:
                        ruta_foto_anterior = servicio_actual['foto_actual'].replace('/media/', '')
                        if default_storage.exists(ruta_foto_anterior):
                            default_storage.delete(ruta_foto_anterior)
                            print(f"🗑️ Foto anterior eliminada: {ruta_foto_anterior}")
                    except Exception as e:
                        print(f"⚠️ Error eliminando foto anterior: {e}")
                
                campos.append("foto = %s")
                valores.append(nueva_foto_url)
                print(f"✅ Nueva foto guardada: {nueva_foto_url}")

            # Si se envía foto como null, eliminar la foto existente
            elif 'foto' in request.data and request.data['foto'] is None:
                if servicio_actual['foto_actual']:
                    try:
                        ruta_foto_anterior = servicio_actual['foto_actual'].replace('/media/', '')
                        if default_storage.exists(ruta_foto_anterior):
                            default_storage.delete(ruta_foto_anterior)
                            print(f"🗑️ Foto eliminada por solicitud: {ruta_foto_anterior}")
                    except Exception as e:
                        print(f"⚠️ Error eliminando foto: {e}")
                
                campos.append("foto = %s")
                valores.append(None)
                nueva_foto_url = None

            # Ejecutar actualización si hay campos para actualizar
            if campos:
                query = f"UPDATE servicio SET {', '.join(campos)} WHERE id_servicio = %s"
                valores.append(id_servicio)
                cursor.execute(query, valores)
                print(f"✅ Servicio actualizado - Campos modificados: {len(campos)}")
            else:
                print("ℹ️ No hay campos para actualizar")

        return Response({
            'mensaje': 'Servicio actualizado exitosamente',
            'foto_actualizada': 'foto' in request.FILES or ('foto' in request.data and request.data['foto'] is None),
            'foto_url': f"http://localhost:8000{nueva_foto_url}" if nueva_foto_url else None
        })

    except Exception as e:
        print(f"❌ Error al actualizar servicio: {e}")
        import traceback
        print(f"🔍 Traceback completo: {traceback.format_exc()}")
        return Response({
            'error': 'Error interno del servidor al actualizar el servicio'
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
@api_view(['GET'])
def obtener_servicio_detalle_api(request, id_servicio):
    """
    Obtener detalles de un servicio específico
    """
    try:
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT 
                    s.id_servicio, s.id_estetica, s.nombre, s.duracion, s.precio, 
                    s.foto, s.descripcion, s.estado_servicio,
                    s.fecha_creacion, s.fecha_actualizacion,
                    e.nombre as nombre_estetica
                FROM servicio s
                JOIN esteticas e ON s.id_estetica = e.id_estetica
                WHERE s.id_servicio = %s
            """, [id_servicio])
            
            resultado = cursor.fetchone()
            if not resultado:
                return Response({
                    'error': 'Servicio no encontrado'
                }, status=status.HTTP_404_NOT_FOUND)
            
            columnas = [col[0] for col in cursor.description]
            servicio = dict(zip(columnas, resultado))
            
            # Construir URL completa de la foto
            if servicio['foto']:
                servicio['foto_url'] = f"http://localhost:8000{servicio['foto']}"
            else:
                servicio['foto_url'] = None

        return Response(servicio)

    except Exception as e:
        print(f"❌ Error al obtener servicio: {e}")
        return Response({
            'error': 'Error al obtener el servicio'
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
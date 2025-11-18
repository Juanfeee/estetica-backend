from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django.db import connection
from django.core.files.storage import default_storage
from django.core.files.base import ContentFile
from ..serializers import CrearEsteticaSerializer
import logging
import uuid
import os
import traceback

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
        print(f"🔍 Traceback: {traceback.format_exc()}")
        return Response({
            'error': 'Error interno del servidor'
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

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

@api_view(['GET'])
def listar_esteticas_api(request):
    """
    API para listar todas las estéticas
    """
    try:
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT 
                    e.id_estetica, e.nombre, e.descripcion, e.telefono, e.email,
                    e.horario_apertura, e.horario_cierre, e.imagen_url,
                    e.activa, e.fecha_creacion,
                    u.direccion, u.ciudad, u.departamento, u.latitud, u.longitud,
                    d.nombre as nombre_dueno
                FROM esteticas e
                JOIN ubicaciones_estetica u ON e.id_estetica = u.id_estetica
                JOIN duenos d ON e.id_dueno = d.id_dueno
                WHERE u.es_principal = TRUE AND e.activa = TRUE
                ORDER BY e.fecha_creacion DESC
            """)
            
            columns = [col[0] for col in cursor.description]
            esteticas = [dict(zip(columns, row)) for row in cursor.fetchall()]
            
            # Construir URLs completas para las imágenes
            for estetica in esteticas:
                if estetica['imagen_url']:
                    estetica['imagen_url_completa'] = f"http://localhost:8000{estetica['imagen_url']}"
                else:
                    estetica['imagen_url_completa'] = None

        return Response({
            'success': True,
            'data': esteticas,
            'total': len(esteticas)
        }, status=status.HTTP_200_OK)
        
    except Exception as e:
        logger.error(f"Error listando estéticas: {str(e)}")
        return Response({
            'success': False,
            'message': 'Error al obtener las estéticas'
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

@api_view(['PUT'])
@permission_classes([IsAuthenticated])
def actualizar_estetica_api(request, id_estetica):
    """
    API para actualizar información de una estética
    """
    try:
        user_id = request.user.id
        
        # Verificar que el usuario es dueño de la estética
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT e.id_estetica 
                FROM esteticas e
                JOIN duenos d ON e.id_dueno = d.id_dueno
                WHERE e.id_estetica = %s AND d.id_usuario = %s
            """, [id_estetica, user_id])
            
            if not cursor.fetchone():
                return Response({
                    'success': False,
                    'message': 'No tienes permisos para modificar esta estética'
                }, status=status.HTTP_403_FORBIDDEN)

        serializer = CrearEsteticaSerializer(data=request.data, partial=True)
        
        if not serializer.is_valid():
            return Response({
                'success': False,
                'message': 'Datos inválidos',
                'errors': serializer.errors
            }, status=status.HTTP_400_BAD_REQUEST)

        datos = serializer.validated_data
        
        # Actualizar estética en la base de datos
        with connection.cursor() as cursor:
            # Construir query dinámica para estéticas
            campos_estetica = []
            valores_estetica = []
            
            campos_permitidos = ['nombre', 'descripcion', 'telefono', 'email', 
                               'horario_apertura', 'horario_cierre']
            
            for campo in campos_permitidos:
                if campo in datos:
                    campos_estetica.append(f"{campo} = %s")
                    valores_estetica.append(datos[campo])
            
            # Procesar nueva imagen si se proporciona
            if 'imagen_principal' in request.FILES:
                imagen_principal = request.FILES['imagen_principal']
                
                # Generar nombre único para la nueva imagen
                extension = os.path.splitext(imagen_principal.name)[1]
                nombre_unico = f"{uuid.uuid4()}{extension}"
                ruta_imagen = f"esteticas/{nombre_unico}"
                
                # Guardar la nueva imagen
                ruta_completa = default_storage.save(ruta_imagen, ContentFile(imagen_principal.read()))
                nueva_imagen_url = f"/media/{ruta_completa}"
                
                campos_estetica.append("imagen_url = %s")
                campos_estetica.append("imagen_nombre = %s")
                valores_estetica.append(nueva_imagen_url)
                valores_estetica.append(imagen_principal.name)
            
            if campos_estetica:
                campos_estetica.append("fecha_actualizacion = NOW()")
                query_estetica = f"UPDATE esteticas SET {', '.join(campos_estetica)} WHERE id_estetica = %s"
                valores_estetica.append(id_estetica)
                cursor.execute(query_estetica, valores_estetica)

            # Actualizar ubicación si se proporciona
            campos_ubicacion = []
            valores_ubicacion = []
            
            campos_ubicacion_permitidos = ['direccion', 'latitud', 'longitud', 'ciudad', 
                                         'departamento', 'pais', 'barrio', 'codigo_postal', 'referencias']
            
            for campo in campos_ubicacion_permitidos:
                if campo in datos:
                    campos_ubicacion.append(f"{campo} = %s")
                    if campo in ['latitud', 'longitud']:
                        valores_ubicacion.append(float(datos[campo]))
                    else:
                        valores_ubicacion.append(datos[campo])
            
            if campos_ubicacion:
                query_ubicacion = f"UPDATE ubicaciones_estetica SET {', '.join(campos_ubicacion)} WHERE id_estetica = %s AND es_principal = TRUE"
                valores_ubicacion.append(id_estetica)
                cursor.execute(query_ubicacion, valores_ubicacion)

        return Response({
            'success': True,
            'message': 'Estética actualizada exitosamente'
        }, status=status.HTTP_200_OK)

    except Exception as e:
        logger.error(f"Error actualizando estética: {str(e)}")
        return Response({
            'success': False,
            'message': 'Error al actualizar la estética'
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def listar_esteticas_usuario_api(request):
    """
    API para listar las estéticas del usuario autenticado
    """
    try:
        user_id = request.user.id
        
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT 
                    e.id_estetica, e.nombre, e.descripcion, e.telefono, e.email,
                    e.horario_apertura, e.horario_cierre, e.imagen_url,
                    e.activa, e.fecha_creacion,
                    u.ciudad, u.departamento
                FROM esteticas e
                JOIN duenos d ON e.id_dueno = d.id_dueno
                LEFT JOIN ubicaciones_estetica u ON e.id_estetica = u.id_estetica AND u.es_principal = TRUE
                WHERE d.id_usuario = %s AND e.activa = TRUE
                ORDER BY e.fecha_creacion DESC
            """, [user_id])
            
            columns = [col[0] for col in cursor.description]
            esteticas = [dict(zip(columns, row)) for row in cursor.fetchall()]

        return Response({
            'success': True,
            'data': esteticas,
            'total': len(esteticas)
        }, status=status.HTTP_200_OK)
        
    except Exception as e:
        logger.error(f"Error listando estéticas del usuario: {str(e)}")
        return Response({
            'success': False,
            'message': 'Error al obtener las estéticas'
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
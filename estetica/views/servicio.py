from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django.db import connection
from django.core.files.storage import default_storage
from django.core.files.base import ContentFile
from ..serializers import ServicioSerializer
import logging
import uuid
import os
import traceback

logger = logging.getLogger(__name__)

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def crear_servicio_api(request):
    """
    Crear un nuevo servicio para una estética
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
            # Procesar imagen si se proporciona
            foto_url = None
            if 'foto' in request.FILES:
                foto = request.FILES['foto']
                print(f"📸 Procesando foto: {foto.name}, tamaño: {foto.size} bytes")
                
                # Generar nombre único para la imagen
                extension = os.path.splitext(foto.name)[1]
                nombre_unico = f"{uuid.uuid4()}{extension}"
                ruta_foto = f"servicios/{id_estetica}/{nombre_unico}"
                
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
                
                # Construir URL completa de la foto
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
    Actualizar un servicio existente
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
            
            # Procesar nueva imagen si se proporciona
            nueva_foto_url = servicio_actual['foto_actual']  # Mantener la actual por defecto
            
            if 'foto' in request.FILES:
                foto = request.FILES['foto']
                print(f"📸 Procesando nueva foto: {foto.name}, tamaño: {foto.size} bytes")
                
                # Generar nombre único para la imagen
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

@api_view(['DELETE'])
@permission_classes([IsAuthenticated])
def eliminar_servicio_api(request, id_servicio):
    """
    Eliminar un servicio (cambiar estado a inactivo)
    """
    try:
        user_id = request.user.id
        
        # Verificar permisos
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT s.id_servicio
                FROM servicio s
                JOIN esteticas e ON s.id_estetica = e.id_estetica
                JOIN duenos d ON e.id_dueno = d.id_dueno 
                WHERE s.id_servicio = %s AND d.id_usuario = %s
            """, [id_servicio, user_id])
            
            if not cursor.fetchone():
                return Response({
                    'error': 'No tienes permisos para eliminar este servicio'
                }, status=status.HTTP_403_FORBIDDEN)

            # Cambiar estado a inactivo en lugar de eliminar
            cursor.execute("""
                UPDATE servicio 
                SET estado_servicio = FALSE, fecha_actualizacion = NOW()
                WHERE id_servicio = %s
            """, [id_servicio])

        return Response({
            'mensaje': 'Servicio eliminado exitosamente'
        }, status=status.HTTP_200_OK)

    except Exception as e:
        print(f"❌ Error al eliminar servicio: {e}")
        return Response({
            'error': 'Error al eliminar el servicio'
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
from django.shortcuts import render
from rest_framework import status
from rest_framework.response import Response
from django.db import connection
from .serializers import CrearEsteticaSerializer, LoginSerializer, UsuarioSerializer, RegistrarDuenoSerializer, CrearCitaSerializer, CancelarCitaSerializer
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from django.core.mail import send_mail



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
        
# ---------------------------
# Crear cita (sin autenticación)
# ---------------------------
@api_view(['POST'])
def crear_cita_api(request):
    """
    Endpoint: POST api/crear-cita/
    Body esperado:
    {
      "id_user": 10,            <- REQUERIDO (ya no viene del token)
      "id_estetica": 1,
      "id_servicio": 1,
      "inicio_cita": "2025-10-15T09:00:00-05:00",
      "fin_cita": "2025-10-15T09:45:00-05:00",
      "foto_referencia_url": "...",   <- opcional
      "notas": "..."                  <- opcional
    }
    """
    # Extraer id_user antes de validar para que el serializer no lo espere
    payload = request.data.copy() if hasattr(request.data, 'copy') else dict(request.data)
    id_user = payload.pop('id_user', None)

    if id_user is None:
        return Response({'estado': 'error', 'mensaje': 'id_user requerido en body'}, status=status.HTTP_400_BAD_REQUEST)

    try:
        id_user = int(id_user)
    except Exception:
        return Response({'estado': 'error', 'mensaje': 'id_user inválido (debe ser entero)'},
                        status=status.HTTP_400_BAD_REQUEST)

    # Validar el resto con el serializer
    serializer = CrearCitaSerializer(data=payload)
    if not serializer.is_valid():
        return Response({'estado': 'error', 'mensaje': 'Datos inválidos', 'errores': serializer.errors},
                        status=status.HTTP_400_BAD_REQUEST)

    data = serializer.validated_data

    # Llamar al procedimiento almacenado registrar_cita
    try:
        with connection.cursor() as cursor:
            cursor.callproc('registrar_cita', [
                data['id_estetica'],
                data['id_servicio'],
                id_user,
                data['inicio_cita'],
                data['fin_cita'],
                data.get('estado_cita', 'PENDIENTE'),
                data.get('foto_referencia_url'),
                data.get('notas')
            ])
            resultado = cursor.fetchone()
    except Exception as e:
        return Response({'estado': 'error', 'mensaje': f'Error al crear cita: {str(e)}'},
                        status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    if not resultado:
        return Response({'estado': 'error', 'mensaje': 'Respuesta inesperada del procedimiento'},
                        status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    # Interpretar resultado (JSON o (success, message, created_id))
    try:
        if len(resultado) == 1:
            posible = resultado[0]
            if isinstance(posible, str):
                import json
                try:
                    parsed = json.loads(posible)
                    return Response(parsed, status=status.HTTP_201_CREATED)
                except Exception:
                    return Response({'estado': 'ok', 'resultado': posible}, status=status.HTTP_201_CREATED)
            if isinstance(posible, dict):
                return Response(posible, status=status.HTTP_201_CREATED)
    except Exception:
        pass

    try:
        success = resultado[0]
        message = resultado[1] if len(resultado) > 1 else None
        created_id = resultado[2] if len(resultado) > 2 else None
        status_code = status.HTTP_201_CREATED if success else status.HTTP_400_BAD_REQUEST

        # Notificación por consola si se creó correctamente
        if success and created_id:
            try:
                subject = f"Nueva cita creada (id {created_id})"
                body = (
                    f"Se ha creado la cita {created_id} para el usuario {id_user} en la estética {data['id_estetica']}.\n"
                    f"Inicio: {data['inicio_cita']}\nFin: {data['fin_cita']}\nServicio: {data['id_servicio']}"
                )
                send_mail(subject, body, 'no-reply@estetica.local', ['test@example.com'], fail_silently=True)
            except Exception:
                pass

        return Response({'success': bool(success), 'message': message, 'id_cita': created_id}, status=status_code)
    except Exception as e:
        return Response({'estado': 'error', 'mensaje': f'Respuesta inesperada del procedimiento: {str(e)}', 'raw': str(resultado)},
                        status=status.HTTP_500_INTERNAL_SERVER_ERROR)


# ---------------------------
# Listar citas de un usuario (sin autenticación)
# ---------------------------
@api_view(['GET', 'POST'])
def listar_mis_citas_api(request):
    """
    GET: /api/mis-citas/?id_user=10
    O POST con body: { "id_user": 10 }
    Devuelve las citas del usuario ordenadas por inicio_cita.
    """
    # Obtener id_user de query param (GET) o de body (POST)
    id_user = None
    if request.method == 'GET':
        q = request.GET.get('id_user')
        if q:
            try:
                id_user = int(q)
            except Exception:
                return Response({'success': False, 'message': 'id_user inválido en query param'}, status=status.HTTP_400_BAD_REQUEST)
    else:
        body = request.data
        id_user_body = body.get('id_user')
        if id_user_body is not None:
            try:
                id_user = int(id_user_body)
            except Exception:
                return Response({'success': False, 'message': 'id_user inválido en body'}, status=status.HTTP_400_BAD_REQUEST)

    if not id_user:
        return Response({'success': False, 'message': 'id_user requerido (query param o body)'}, status=status.HTTP_400_BAD_REQUEST)

    try:
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT id_cita, id_estetica, id_servicio, inicio_cita, fin_cita, estado_cita, foto_referencia_url, notas, creado_el
                FROM cita
                WHERE id_user = %s
                ORDER BY inicio_cita ASC
            """, [id_user])
            rows = cursor.fetchall()
    except Exception as e:
        return Response({'success': False, 'message': f'Error al listar citas: {str(e)}'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    citas = []
    for r in rows:
        citas.append({
            'id_cita': r[0],
            'id_estetica': r[1],
            'id_servicio': r[2],
            'inicio_cita': r[3],
            'fin_cita': r[4],
            'estado_cita': r[5],
            'foto_referencia_url': r[6],
            'notas': r[7],
            'creado_el': r[8],
        })

    return Response({'success': True, 'citas': citas}, status=status.HTTP_200_OK)


# ---------------------------
# Cancelar cita (sin autenticación)
# ---------------------------
@api_view(['POST'])
def cancelar_cita_api(request):
    """
    Body esperado:
    {
      "id_user": 10,   <- REQUERIDO
      "id_cita": 5
    }
    """
    serializer = CancelarCitaSerializer(data=request.data)
    if not serializer.is_valid():
        return Response({'success': False, 'errors': serializer.errors}, status=status.HTTP_400_BAD_REQUEST)

    id_user = request.data.get('id_user')
    if id_user is None:
        return Response({'success': False, 'message': 'id_user requerido en body'}, status=status.HTTP_400_BAD_REQUEST)
    try:
        id_user = int(id_user)
    except Exception:
        return Response({'success': False, 'message': 'id_user inválido (debe ser entero)'}, status=status.HTTP_400_BAD_REQUEST)

    id_cita = serializer.validated_data['id_cita']

    try:
        with connection.cursor() as cursor:
            cursor.callproc('cancelar_cita', [id_cita, id_user])
            resultado = cursor.fetchone()
    except Exception as e:
        return Response({'success': False, 'message': f'Error al cancelar cita: {str(e)}'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    if not resultado:
        return Response({'success': False, 'message': 'Respuesta inesperada del procedimiento'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    success, message = resultado[0], resultado[1]
    status_code = status.HTTP_200_OK if success else status.HTTP_400_BAD_REQUEST
    return Response({'success': success, 'message': message}, status=status_code)

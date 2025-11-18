from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView
from .views.usuarios import *
from .views.estetica import *
from .views.servicio import *
from django.conf import settings
from django.conf.urls.static import static

app_name = 'estetica'

urlpatterns = [
    # ==================== AUTENTICACIÓN Y USUARIOS ====================
    path('api/registrar/', registrar_usuario_api, name='registrar_usuario_api'),
    path('api/login/', login_usuario_api, name='login_usuario_api'),
    path('api/token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
    path('api/registrar_dueno/', registrar_dueno_api, name='registrar_dueno'),
    path('api/perfil/', obtener_perfil_usuario_api, name='obtener_perfil_usuario'),
    
    # ==================== ESTÉTICAS ====================
    path('api/crear-estetica/', crear_estetica_api, name='crear_estetica'),
    path('api/esteticas-cercanas/', buscar_esteticas_cercanas_api, name='esteticas_cercanas'),
    path('api/esteticas/', listar_esteticas_api, name='listar_esteticas'),
    path('api/esteticas/<int:id_estetica>/', obtener_estetica_api, name='obtener_estetica'),
    path('api/esteticas/<int:id_estetica>/actualizar/', actualizar_estetica_api, name='actualizar_estetica'),
    path('api/mis-esteticas/', listar_esteticas_usuario_api, name='listar_esteticas_usuario'),

    # ==================== SERVICIOS ====================
    path('api/servicios/crear/', crear_servicio_api, name='crear_servicio'),
    path('api/esteticas/<int:id_estetica>/servicios/', obtener_servicios_estetica_api, name='obtener_servicios_estetica'),
    path('api/servicios/<int:id_servicio>/', actualizar_servicio_api, name='actualizar_servicio'),
    path('api/servicios/<int:id_servicio>/detalle/', obtener_servicio_detalle_api, name='obtener_servicio_detalle'),
    path('api/servicios/<int:id_servicio>/eliminar/', eliminar_servicio_api, name='eliminar_servicio'),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
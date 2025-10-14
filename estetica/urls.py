from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView
from . import views

app_name = 'estetica'

urlpatterns = [
    path('api/registrar/', views.registrar_usuario_api, name='registrar_usuario_api'),
    path('api/login/', views.login_usuario_api, name='login_usuario_api'),
    path('api/token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
    path('api/registrar_dueno/', views.registrar_dueno_api, name='registrar_dueno'),
    path('api/crear-estetica/', views.crear_estetica_api, name='crear_estetica'),
    path('api/crear-cita/', views.crear_cita_api, name='crear_cita'),
    path('api/mis-citas/', views.listar_mis_citas_api, name='mis_citas'),
    path('api/cancelar-cita/', views.cancelar_cita_api, name='cancelar_cita'),
]
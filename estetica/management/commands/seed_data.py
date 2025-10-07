from django.core.management.base import BaseCommand
from django.db import connection
from django.db.utils import IntegrityError



class Command(BaseCommand):
    help = 'Llena la base de datos con datos de ejemplo'

    def handle(self, *args, **options):
        self.stdout.write(' Iniciando seed de datos...')
        
        try:
            self.insertar_roles()
            self.insertar_usuarios()
            self.insertar_duenos()
            
            self.stdout.write(
                self.style.SUCCESS('✅ Seed completado exitosamente!')
            )
            
        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f'❌ Error en seed: {e}')
            )

    def insertar_roles(self):
        """Insertar roles del sistema"""
        with connection.cursor() as cursor:
            cursor.execute("""
                INSERT INTO roles (id_rol, rol) VALUES
                (1, 'admin'),
                (2, 'cliente'),
                (3, 'empleado'),
                (4, 'dueno')
                ON CONFLICT (id_rol) DO NOTHING;
            """)
        self.stdout.write('✅ Roles insertados')
        

    def insertar_usuarios(self):
        """Insertar usuarios de ejemplo para cada rol"""
        with connection.cursor() as cursor:
            cursor.execute("""
                INSERT INTO usuarios (email, password, telefono, genero, nombre, id_rol) VALUES
                -- Admin
                ('admin@estetica.com', 'admin123', '3111111111', 'M', 'Carlos Admin', 1),
                
                -- Clientes
                ('cliente1@email.com', 'cliente123', '3122222222', 'F', 'Ana García', 2),
                ('cliente2@email.com', 'cliente123', '3133333333', 'M', 'Luis Rodríguez', 2),
                ('cliente2@email.com', 'cliente123', '3133333333', 'M', 'Luis Rodríguez', 2),
                ('cliente3@email.com', 'cliente123', '3144444444', 'F', 'María López', 2),
                
                -- Empleados
                ('empleado1@estetica.com', 'empleado123', '3155555555', 'F', 'Sofia Martínez', 3),
                ('empleado2@estetica.com', 'empleado123', '3166666666', 'M', 'Pedro Hernández', 3),
                
                -- Dueños
                ('dueno1@estetica.com', 'dueno123', '3177777777', 'M', 'Roberto Dueño', 4),
                ('dueno2@estetica.com', 'dueno123', '3188888888', 'F', 'Laura Empresaria', 4)
                ON CONFLICT (email) DO NOTHING;
            """)
        self.stdout.write('✅ Usuarios insertados')


    def insertar_duenos(self):
        """Registrar dueños usando el procedimiento almacenado"""
        with connection.cursor() as cursor:
            # Obtener IDs de usuarios con rol dueño
            cursor.execute("SELECT id_usuario FROM usuarios WHERE id_rol = 4")
            duenos_ids = [row[0] for row in cursor.fetchall()]
            
            for usuario_id in duenos_ids:
                try:
                    cursor.callproc('registrar_dueno', [usuario_id])
                    self.stdout.write(f'✅ Dueño registrado para usuario {usuario_id}')
                except Exception as e:
                    self.stdout.write(f'⚠️  Dueño ya existe para usuario {usuario_id}')

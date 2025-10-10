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
            self.insertar_esteticas()
            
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

    def insertar_esteticas(self):
        esteticas_data = [
            {
                "nombre": "Belleza Total",
                "descripcion": "Estética integral para toda la familia",
                "id_dueno": 1,
                "direccion": "Calle 123 #45-67",
                "latitud": 4.7110,
                "longitud": -74.0721,
                "ciudad": "Bogotá",
                "municipio": "Bogotá",
                "departamento": "Cundinamarca",
                "barrio": "Chapinero",
                "telefono": "3101234567",
                "email": "contacto@bellezatotal.com",
                "horario_atencion": "Lunes a Viernes 8am - 6pm"
            },
            {
                "nombre": "Glamour Studio",
                "descripcion": "Estética especializada en cortes modernos y coloración",
                "id_dueno": 1,
                "direccion": "Avenida 85 #12-45",
                "latitud": 4.6754412,
                "longitud": -74.056043,
                "ciudad": "Bogotá",
                "municipio": "Bogotá D.C.",
                "departamento": "Bogotá",
                "barrio": "Usaquén",
                "telefono": "3112345678",
                "email": "info@glamourstudio.com",
                "horario_atencion": "Martes a Domingo 9:00-19:00"
            },
            {
                "nombre": "Peluquería Elite",
                "descripcion": "Servicios de peluquería profesional para hombres y mujeres",
                "id_dueno": 2,
                "direccion": "Carrera 15 #88-25",
                "latitud": 4.6832315,
                "longitud": -74.048789,
                "ciudad": "Bogotá",
                "municipio": "Bogotá D.C.",
                "departamento": "Bogotá",
                "barrio": "Rosales",
                "telefono": "3123456789",
                "email": "reservas@peluqueríaelite.com",
                "horario_atencion": "Lunes a Sábado 8:00-19:00"
            },
            {
                "nombre": "Nails & Beauty",
                "descripcion": "Especialistas en uñas, pestañas y tratamientos express",
                "id_dueno": 2,
                "direccion": "Centro Comercial Andino Local 234",
                "latitud": 4.6678321,
                "longitud": -74.055621,
                "ciudad": "Bogotá",
                "municipio": "Bogotá D.C.",
                "departamento": "Bogotá",
                "barrio": "Santa Bárbara",
                "telefono": "3134567890",
                "email": "nailsbeauty@gmail.com",
                "horario_atencion": "Lunes a Domingo 10:00-20:00"
            },
            {
                "nombre": "Skin Care Center",
                "descripcion": "Clínica especializada en dermatología y tratamientos faciales",
                "id_dueno": 1,
                "direccion": "Calle 72 #5-67",
                "latitud": 4.6589123,
                "longitud": -74.061234,
                "ciudad": "Bogotá",
                "municipio": "Bogotá D.C.",
                "departamento": "Bogotá",
                "barrio": "Quinta Camacho",
                "telefono": "3145678901",
                "email": "skincare@clinicalinda.com",
                "horario_atencion": "Lunes a Viernes 8:00-18:00, Sábados 8:00-13:00"
            }
        ]

        with connection.cursor() as cursor:
            for estetica in esteticas_data:
                try:
                    # Llamar al procedimiento almacenado crear_estetica
                    cursor.callproc('crear_estetica', [
                        estetica['nombre'],
                        estetica['descripcion'],
                        estetica['id_dueno'],
                        estetica['direccion'],
                        float(estetica['latitud']),
                        float(estetica['longitud']),
                        estetica['ciudad'],
                        estetica['municipio'],
                        estetica['departamento'],
                        estetica['barrio'],
                        estetica['telefono'],
                        estetica['email'],
                        estetica['horario_atencion']
                    ])
                    
                    # Obtener el ID de la estética creada
                    resultado = cursor.fetchone()
                    id_estetica = resultado[0] if resultado else None
                    
                    self.stdout.write(
                        self.style.SUCCESS(f"✅ Estética '{estetica['nombre']}' creada (ID: {id_estetica})")
                    )
                    
                except Exception as e:
                    error_msg = str(e)
                    if 'ya está registrado' in error_msg.lower():
                        self.stdout.write(
                            self.style.WARNING(f"⏭️  Estética '{estetica['nombre']}' ya existe")
                        )
                    elif 'dueño con id' in error_msg.lower() and 'no existe' in error_msg.lower():
                        self.stdout.write(
                            self.style.ERROR(f"❌ Dueño no encontrado para estética '{estetica['nombre']}'")
                        )
                    else:
                        self.stdout.write(
                            self.style.ERROR(f"❌ Error con '{estetica['nombre']}': {error_msg}")
                        )
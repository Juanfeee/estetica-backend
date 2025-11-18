# esteticas/management/commands/seed_data.py
from django.core.management.base import BaseCommand
from django.db import connection

class Command(BaseCommand):
    help = 'Llena la base de datos con usuarios, roles y duenos'

    def add_arguments(self, parser):
        parser.add_argument(
            '--clear',
            action='store_true',
            help='Clear existing data before seeding',
        )

    def handle(self, *args, **options):
        if options['clear']:
            self.clear_data()
        
        self.stdout.write('🚀 Iniciando seed de usuarios...')
        
        try:
            self.insertar_roles()
            self.insertar_usuarios()
            self.insertar_duenos()
            
            self.stdout.write(
                self.style.SUCCESS('\n✅ Seed de usuarios completado exitosamente!')
            )
            
        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f'\n❌ Error en seed: {e}')
            )

    def clear_data(self):
        """Limpiar datos existentes"""
        self.stdout.write(self.style.WARNING('Clearing existing data...'))
        
        with connection.cursor() as cursor:
            # Eliminar en orden debido a foreign keys
            cursor.execute("DELETE FROM ubicaciones_estetica;")
            cursor.execute("DELETE FROM esteticas;")
            cursor.execute("DELETE FROM duenos;")
            cursor.execute("DELETE FROM usuarios;")
            cursor.execute("DELETE FROM roles;")
            
        self.stdout.write(self.style.SUCCESS('✓ Data cleared'))

    def insertar_roles(self):
        """Insertar roles del sistema"""
        self.stdout.write('\n📋 Insertando roles...')
        
        roles_data = [
            (1, 'admin'),
            (2, 'cliente'),
            (3, 'empleado'),
            (4, 'dueno')
        ]
        
        with connection.cursor() as cursor:
            for id_rol, nombre_rol in roles_data:
                # Verificar si ya existe
                cursor.execute("""
                    SELECT id_rol FROM roles WHERE id_rol = %s;
                """, [id_rol])
                
                existing = cursor.fetchone()
                
                if existing:
                    self.stdout.write(
                        self.style.WARNING(f'  ⚠ Rol ya existe: {nombre_rol}')
                    )
                else:
                    cursor.execute("""
                        INSERT INTO roles (id_rol, rol)
                        VALUES (%s, %s);
                    """, [id_rol, nombre_rol])
                    
                    self.stdout.write(
                        self.style.SUCCESS(f'  ✓ Created rol: {nombre_rol}')
                    )

    def insertar_usuarios(self):
        """Insertar usuarios de ejemplo para cada rol"""
        self.stdout.write('\n👥 Insertando usuarios...')
        
        usuarios_data = [
            # Admin
            {
                'email': 'admin@estetica.com',
                'password': 'admin123',
                'telefono': '3111111111',
                'genero': 'M',
                'nombre': 'Carlos Admin',
                'id_rol': 1
            },
            
            # Clientes
            {
                'email': 'cliente1@email.com',
                'password': 'cliente123',
                'telefono': '3122222222',
                'genero': 'F',
                'nombre': 'Ana García',
                'id_rol': 2
            },
            {
                'email': 'cliente2@email.com',
                'password': 'cliente123',
                'telefono': '3133333333',
                'genero': 'M',
                'nombre': 'Luis Rodríguez',
                'id_rol': 2
            },
            {
                'email': 'cliente3@email.com',
                'password': 'cliente123',
                'telefono': '3144444444',
                'genero': 'F',
                'nombre': 'María López',
                'id_rol': 2
            },
            {
                'email': 'cliente4@email.com',
                'password': 'cliente123',
                'telefono': '3145555555',
                'genero': 'O',
                'nombre': 'Alex Morales',
                'id_rol': 2
            },
            
            # Empleados
            {
                'email': 'empleado1@estetica.com',
                'password': 'empleado123',
                'telefono': '3155555555',
                'genero': 'F',
                'nombre': 'Sofia Martínez',
                'id_rol': 3
            },
            {
                'email': 'empleado2@estetica.com',
                'password': 'empleado123',
                'telefono': '3166666666',
                'genero': 'M',
                'nombre': 'Pedro Hernández',
                'id_rol': 3
            },
            
            # Dueños
            {
                'email': 'dueno1@estetica.com',
                'password': 'dueno123',
                'telefono': '3001234567',
                'genero': 'M',
                'nombre': 'Juan Pérez',
                'id_rol': 4
            },
            {
                'email': 'dueno2@estetica.com',
                'password': 'dueno123',
                'telefono': '3009876543',
                'genero': 'F',
                'nombre': 'María García',
                'id_rol': 4
            },
            {
                'email': 'dueno3@estetica.com',
                'password': 'dueno123',
                'telefono': '3107654321',
                'genero': 'M',
                'nombre': 'Carlos Rodríguez',
                'id_rol': 4
            },
            {
                'email': 'dueno4@estetica.com',
                'password': 'dueno123',
                'telefono': '3156789012',
                'genero': 'F',
                'nombre': 'Ana Martínez',
                'id_rol': 4
            }
        ]
        
        with connection.cursor() as cursor:
            for usuario in usuarios_data:
                # Verificar si ya existe
                cursor.execute("""
                    SELECT id_usuario FROM usuarios WHERE email = %s;
                """, [usuario['email']])
                
                existing = cursor.fetchone()
                
                if existing:
                    self.stdout.write(
                        self.style.WARNING(f'  ⚠ Usuario ya existe: {usuario["email"]}')
                    )
                else:
                    cursor.execute("""
                        INSERT INTO usuarios (email, password, telefono, genero, nombre, id_rol)
                        VALUES (%s, %s, %s, %s, %s, %s)
                        RETURNING id_usuario;
                    """, [
                        usuario['email'],
                        usuario['password'],
                        usuario['telefono'],
                        usuario['genero'],
                        usuario['nombre'],
                        usuario['id_rol']
                    ])
                    
                    id_usuario = cursor.fetchone()[0]
                    rol_nombre = self.get_rol_nombre(usuario['id_rol'])
                    
                    self.stdout.write(
                        self.style.SUCCESS(
                            f'  ✓ Created usuario: {usuario["nombre"]} ({rol_nombre}) - ID: {id_usuario}'
                        )
                    )

    def insertar_duenos(self):
        """Registrar dueños en la tabla duenos"""
        self.stdout.write('\n🏢 Registrando dueños...')
        
        with connection.cursor() as cursor:
            # Obtener usuarios con rol dueño (id_rol = 4)
            cursor.execute("""
                SELECT id_usuario, nombre
                FROM usuarios 
                WHERE id_rol = 4
                ORDER BY nombre;
            """)
            
            usuarios_duenos = cursor.fetchall()
            
            if not usuarios_duenos:
                self.stdout.write(
                    self.style.WARNING('  ⚠ No hay usuarios con rol dueño')
                )
                return
            
            for id_usuario, nombre in usuarios_duenos:
                try:
                    # Verificar si ya existe en tabla duenos usando id_usuario
                    cursor.execute("""
                        SELECT id_dueno FROM duenos WHERE id_usuario = %s;
                    """, [id_usuario])
                    
                    existing = cursor.fetchone()
                    
                    if existing:
                        self.stdout.write(
                            self.style.WARNING(f'  ⚠ Dueño ya existe: {nombre}')
                        )
                        continue
                    
                    # Insertar dueño (la tabla duenos solo tiene id_usuario y fecha_registro)
                    cursor.execute("""
                        INSERT INTO duenos (id_usuario)
                        VALUES (%s)
                        RETURNING id_dueno;
                    """, [id_usuario])
                    
                    id_dueno = cursor.fetchone()[0]
                    
                    self.stdout.write(
                        self.style.SUCCESS(f'  ✓ Dueño registrado: {nombre} (ID: {id_dueno})')
                    )
                    
                except Exception as e:
                    self.stdout.write(
                        self.style.ERROR(f'  ✗ Error registrando dueño {nombre}: {str(e)}')
                    )

    def get_rol_nombre(self, id_rol):
        """Obtener nombre del rol por ID"""
        roles = {
            1: 'admin',
            2: 'cliente',
            3: 'empleado',
            4: 'dueno'
        }
        return roles.get(id_rol, 'desconocido')
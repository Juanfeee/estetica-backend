# esteticas/management/commands/seed_esteticas.py
from django.core.management.base import BaseCommand
from django.db import connection

class Command(BaseCommand):
    help = 'Seed database with esteticas and ubicaciones'

    def add_arguments(self, parser):
        parser.add_argument(
            '--clear',
            action='store_true',
            help='Clear existing esteticas data before seeding',
        )

    def handle(self, *args, **options):
        if options['clear']:
            self.clear_data()

        self.stdout.write('🏪 Seeding esteticas...')
        
        self.seed_esteticas()
        
        self.stdout.write(
            self.style.SUCCESS('\n✅ Esteticas seeded successfully!')
        )

    def clear_data(self):
        """Limpiar datos"""
        self.stdout.write(self.style.WARNING('Clearing esteticas data...'))
        
        with connection.cursor() as cursor:
            cursor.execute("DELETE FROM ubicaciones_estetica;")
            cursor.execute("DELETE FROM esteticas;")
            
        self.stdout.write(self.style.SUCCESS('✓ Esteticas data cleared'))

    def seed_esteticas(self):
        """Insertar estéticas y ubicaciones"""

        # Obtener dueños
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT d.id_dueno, u.nombre, u.email
                FROM duenos d
                INNER JOIN usuarios u ON d.id_usuario = u.id_usuario
                ORDER BY u.nombre;
            """)
            
            duenos_info = cursor.fetchall()
            
            if not duenos_info:
                self.stdout.write(
                    self.style.ERROR('  ✗ No hay dueños registrados. Ejecuta seed_usuarios primero.')
                )
                return
            
            duenos = {nombre: id_dueno for id_dueno, nombre, email in duenos_info}
            
            self.stdout.write(f'\n  📋 Dueños disponibles: {len(duenos)}')
            for nombre in duenos.keys():
                self.stdout.write(f'    • {nombre}')

        # DATOS
        esteticas_data = [
            {
                'nombre': 'Estética Bella Vista',
                'descripcion': 'Servicios completos de belleza y estética facial y corporal',
                'dueno_nombre': 'Juan Pérez',
                'telefono': '3101234567',
                'email': 'bellavista@estetica.com',
                'horario_apertura': '09:00:00',
                'horario_cierre': '19:00:00',
                'imagen_url': 'https://images.unsplash.com/photo-1560066984-138dadb4c035?w=800',
                'imagen_nombre': 'bella-vista.jpg',
                'ubicacion': {
                    'direccion': 'Calle 100 #15-20',
                    'latitud': '4.68049000',
                    'longitud': '-74.05494000',
                    'ciudad': 'Bogotá',
                    'departamento': 'Cundinamarca',
                    'pais': 'Colombia',
                    'barrio': 'Chicó',
                    'codigo_postal': '110111',
                    'referencias': 'Al lado del Centro Comercial Andino'
                }
            },
            
        ]

        self.stdout.write('\n🏢 Insertando estéticas...')

        with connection.cursor() as cursor:
            for estetica in esteticas_data:

                id_dueno = duenos.get(estetica['dueno_nombre'])
                if not id_dueno:
                    self.stdout.write(
                        self.style.ERROR(f'  ✗ Dueño no encontrado: {estetica["dueno_nombre"]}')
                    )
                    continue

                # Verificar existencia
                cursor.execute("SELECT id_estetica FROM esteticas WHERE email = %s;", [estetica['email']])
                existing = cursor.fetchone()
                
                if existing:
                    self.stdout.write(
                        self.style.WARNING(f'  ⚠ Estética ya existe: {estetica["nombre"]}')
                    )
                    continue

                # INSERTAR ESTÉTICA (solo una vez)
                cursor.execute("""
                    INSERT INTO esteticas (
                        nombre, descripcion, id_dueno, telefono, email,
                        horario_apertura, horario_cierre,
                        imagen_url, imagen_nombre, activa
                    ) VALUES (
                        %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
                    )
                    RETURNING id_estetica;
                """, [
                    estetica['nombre'],
                    estetica['descripcion'],
                    id_dueno,
                    estetica['telefono'],
                    estetica['email'],
                    estetica['horario_apertura'],
                    estetica['horario_cierre'],
                    estetica['imagen_url'],
                    estetica['imagen_nombre'],
                    True
                ])

                id_estetica = cursor.fetchone()[0]

                # INSERTAR UBICACIÓN
                ubic = estetica['ubicacion']

                cursor.execute("""
                    INSERT INTO ubicaciones_estetica (
                        id_estetica, direccion, latitud, longitud,
                        ciudad, departamento, pais, barrio,
                        codigo_postal, referencias
                    ) VALUES (
                        %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
                    );
                """, [
                    id_estetica,
                    ubic['direccion'],
                    ubic['latitud'],
                    ubic['longitud'],
                    ubic['ciudad'],
                    ubic['departamento'],
                    ubic['pais'],
                    ubic['barrio'],
                    ubic['codigo_postal'],
                    ubic['referencias']
                ])

                self.stdout.write(
                    self.style.SUCCESS(f'  ✓ Created estetica: {estetica["nombre"]} (ID: {id_estetica})')
                )

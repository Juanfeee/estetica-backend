# Generated manually - crea tablas servicio y cita y procedimientos registrar_cita / cancelar_cita
from django.db import migrations

class Migration(migrations.Migration):

    dependencies = [
        ('estetica', '0003_creacion_procesos_almacenados'),
    ]

    operations = [
        migrations.RunSQL(
            # SQL forward: crear tablas e índices y funciones
            """
            -- Tabla servicio (según esquema que nos pasaste)
            CREATE TABLE IF NOT EXISTS servicio (
                id_servicio SERIAL PRIMARY KEY,
                id_estetica INTEGER NOT NULL REFERENCES esteticas(id_estetica) ON DELETE CASCADE,
                nombre_servicio TEXT NOT NULL,
                duracion_servicio INTEGER DEFAULT 60, -- minutos
                precio NUMERIC(10,2) DEFAULT 0,
                foto_url TEXT,
                descripcion TEXT,
                estado_servicio BOOLEAN DEFAULT TRUE,
                id_empleado INTEGER REFERENCES usuarios(id_usuario)
            );

            -- Tabla cita
            CREATE TABLE IF NOT EXISTS cita (
                id_cita SERIAL PRIMARY KEY,
                id_estetica INTEGER NOT NULL REFERENCES esteticas(id_estetica) ON DELETE CASCADE,
                id_servicio INTEGER NOT NULL REFERENCES servicio(id_servicio) ON DELETE CASCADE,
                id_user INTEGER NOT NULL REFERENCES usuarios(id_usuario) ON DELETE CASCADE,
                inicio_cita TIMESTAMPTZ NOT NULL,
                fin_cita TIMESTAMPTZ NOT NULL,
                estado_cita VARCHAR(30) NOT NULL DEFAULT 'PENDIENTE',
                foto_referencia_url TEXT,
                notas TEXT,
                creado_el TIMESTAMPTZ NOT NULL DEFAULT NOW()
            );

            -- Índices para acelerar búsquedas y solapamientos
            CREATE INDEX IF NOT EXISTS idx_cita_estetica_interval ON cita (id_estetica, inicio_cita, fin_cita);
            CREATE INDEX IF NOT EXISTS idx_cita_usuario ON cita (id_user, inicio_cita);

            ----------------------------------------------------------------
            -- Función registrar_cita
            ----------------------------------------------------------------
            CREATE OR REPLACE FUNCTION registrar_cita(
                p_id_estetica INTEGER,
                p_id_servicio INTEGER,
                p_id_user INTEGER,
                p_inicio TIMESTAMPTZ,
                p_fin TIMESTAMPTZ,
                p_estado VARCHAR,
                p_foto_url TEXT,
                p_notas TEXT
            ) RETURNS TABLE(success BOOLEAN, message TEXT, created_id INTEGER) AS $$
            DECLARE
                conflict_count INTEGER;
            BEGIN
                -- Validación básica: fin > inicio
                IF p_fin <= p_inicio THEN
                    RETURN QUERY SELECT false, 'fin_cita debe ser mayor que inicio_cita', NULL;
                    RETURN;
                END IF;

                -- Validar existencia de estética
                IF NOT EXISTS (SELECT 1 FROM esteticas WHERE id_estetica = p_id_estetica) THEN
                    RETURN QUERY SELECT false, 'Estética no encontrada', NULL;
                    RETURN;
                END IF;

                -- Validar existencia de servicio y que pertenezca a la estética
                IF NOT EXISTS (SELECT 1 FROM servicio WHERE id_servicio = p_id_servicio AND id_estetica = p_id_estetica) THEN
                    RETURN QUERY SELECT false, 'Servicio no encontrado para esa estética', NULL;
                    RETURN;
                END IF;

                -- Validar existencia de usuario
                IF NOT EXISTS (SELECT 1 FROM usuarios WHERE id_usuario = p_id_user) THEN
                    RETURN QUERY SELECT false, 'Usuario no encontrado', NULL;
                    RETURN;
                END IF;

                -- Validar horario (lunes=1 .. domingo=0/7 en extract isodow)
                IF NOT (EXTRACT(ISODOW FROM p_inicio) BETWEEN 1 AND 6 AND EXTRACT(ISODOW FROM p_fin) BETWEEN 1 AND 6) THEN
                    RETURN QUERY SELECT false, 'La cita debe ser Lunes a Sábado', NULL;
                    RETURN;
                END IF;

                -- Validar horas (8:00 - 18:00)
                IF ( (EXTRACT(HOUR FROM p_inicio) < 8) OR (EXTRACT(HOUR FROM p_fin) >= 19) OR
                     (EXTRACT(HOUR FROM p_fin) < 8) OR (EXTRACT(HOUR FROM p_inicio) >= 19) ) THEN
                    -- nota: se acepta fin hasta 18:59:59, evitar >=19
                    RETURN QUERY SELECT false, 'Horario fuera de atención (08:00-18:59)', NULL;
                    RETURN;
                END IF;

                -- Verificar solapamientos: mismo servicio en la misma estética y estados que bloquean
                SELECT COUNT(*) INTO conflict_count
                FROM cita
                WHERE id_estetica = p_id_estetica
                  AND id_servicio = p_id_servicio
                  AND estado_cita IN ('PENDIENTE','CONFIRMADA')
                  AND NOT (p_fin <= inicio_cita OR p_inicio >= fin_cita);

                IF conflict_count > 0 THEN
                    RETURN QUERY SELECT false, 'Horario no disponible (conflicto con otra cita)', NULL;
                    RETURN;
                END IF;

                -- Verificar solapamiento del usuario (para evitar doble reserva del mismo cliente)
                SELECT COUNT(*) INTO conflict_count
                FROM cita
                WHERE id_user = p_id_user
                  AND estado_cita IN ('PENDIENTE','CONFIRMADA')
                  AND NOT (p_fin <= inicio_cita OR p_inicio >= fin_cita);

                IF conflict_count > 0 THEN
                    RETURN QUERY SELECT false, 'Tienes otra cita en ese horario', NULL;
                    RETURN;
                END IF;

                -- Insertar la cita
                INSERT INTO cita (id_estetica, id_servicio, id_user, inicio_cita, fin_cita, estado_cita, foto_referencia_url, notas)
                VALUES (p_id_estetica, p_id_servicio, p_id_user, p_inicio, p_fin, COALESCE(p_estado,'PENDIENTE'), p_foto_url, p_notas)
                RETURNING id_cita INTO created_id;

                RETURN QUERY SELECT true, 'Cita creada', created_id;
            EXCEPTION
                WHEN OTHERS THEN
                    RETURN QUERY SELECT false, 'Error al crear cita: ' || SQLERRM, NULL;
            END;
            $$ LANGUAGE plpgsql;


            ----------------------------------------------------------------
            -- Función cancelar_cita: el usuario que creó la cita puede cancelarla
            ----------------------------------------------------------------
            CREATE OR REPLACE FUNCTION cancelar_cita(p_id_cita INTEGER, p_id_user INTEGER)
            RETURNS TABLE(success BOOLEAN, message TEXT) AS $$
            DECLARE
                v_id_user INTEGER;
            BEGIN
                IF NOT EXISTS (SELECT 1 FROM cita WHERE id_cita = p_id_cita) THEN
                    RETURN QUERY SELECT false, 'Cita no encontrada';
                    RETURN;
                END IF;

                SELECT id_user INTO v_id_user FROM cita WHERE id_cita = p_id_cita;

                IF v_id_user IS DISTINCT FROM p_id_user THEN
                    RETURN QUERY SELECT false, 'No autorizado para cancelar esta cita';
                    RETURN;
                END IF;

                UPDATE cita SET estado_cita = 'CANCELADA' WHERE id_cita = p_id_cita;

                RETURN QUERY SELECT true, 'Cita cancelada';
            EXCEPTION
                WHEN OTHERS THEN
                    RETURN QUERY SELECT false, 'Error al cancelar cita: ' || SQLERRM;
            END;
            $$ LANGUAGE plpgsql;
            """,
            # reverse_sql: eliminar funciones y tablas
            """
            DROP FUNCTION IF EXISTS cancelar_cita(INTEGER, INTEGER);
            DROP FUNCTION IF EXISTS registrar_cita(INTEGER, INTEGER, INTEGER, TIMESTAMPTZ, TIMESTAMPTZ, VARCHAR, TEXT, TEXT);
            DROP TABLE IF EXISTS cita CASCADE;
            DROP TABLE IF EXISTS servicio CASCADE;
            """
        )
    ]

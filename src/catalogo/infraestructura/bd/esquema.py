"""Tablas compartidas por los importadores del catálogo y de capturas."""

ESQUEMA = """
CREATE TABLE IF NOT EXISTS productos (
    empresa_id INTEGER NOT NULL,
    id_producto TEXT NOT NULL,
    plataforma TEXT NOT NULL,
    nombre TEXT NOT NULL,
    url TEXT,
    sku_padre TEXT,
    precio_padre TEXT,
    moneda_padre TEXT,
    disponible_padre INTEGER,
    variantes_pendientes INTEGER NOT NULL,
    PRIMARY KEY (empresa_id, id_producto)
);

CREATE TABLE IF NOT EXISTS variantes (
    empresa_id INTEGER NOT NULL,
    id_producto TEXT NOT NULL,
    id_variante TEXT NOT NULL,
    opcion TEXT,
    sku TEXT,
    precio TEXT,
    moneda TEXT,
    disponible INTEGER,
    PRIMARY KEY (empresa_id, id_producto, id_variante),
    FOREIGN KEY (empresa_id, id_producto)
        REFERENCES productos (empresa_id, id_producto)
);

CREATE TABLE IF NOT EXISTS capturas (
    id_captura TEXT PRIMARY KEY NOT NULL,
    inicio_utc TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS observaciones_precio (
    id_captura TEXT NOT NULL REFERENCES capturas (id_captura),
    empresa_id INTEGER NOT NULL,
    id_producto TEXT NOT NULL,
    nivel TEXT NOT NULL CHECK (nivel IN ('producto', 'variante')),
    id_oferta TEXT NOT NULL,
    precio TEXT NOT NULL,
    moneda TEXT NOT NULL,
    disponible INTEGER,
    PRIMARY KEY (id_captura, empresa_id, id_producto, nivel, id_oferta)
);

CREATE TABLE IF NOT EXISTS fichas_captura (
    id_captura TEXT NOT NULL REFERENCES capturas (id_captura),
    empresa_id INTEGER NOT NULL,
    id_producto TEXT NOT NULL,
    plataforma TEXT NOT NULL,
    ficha_json TEXT NOT NULL,
    PRIMARY KEY (id_captura, empresa_id, id_producto)
);

CREATE TABLE IF NOT EXISTS plantillas_dom (
    nombre TEXT PRIMARY KEY NOT NULL,
    arbol_json TEXT NOT NULL,
    reglas_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS resultados_dom (
    id INTEGER PRIMARY KEY,
    plantilla TEXT NOT NULL REFERENCES plantillas_dom (nombre),
    empresa_id INTEGER NOT NULL,
    productos_json TEXT NOT NULL,
    metricas_json TEXT NOT NULL,
    fecha TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);

CREATE TABLE IF NOT EXISTS revisiones_dom (
    id INTEGER PRIMARY KEY,
    empresa_id INTEGER NOT NULL,
    huella TEXT NOT NULL,
    diseno TEXT,
    plantilla TEXT REFERENCES plantillas_dom (nombre),
    motivo TEXT,
    estado TEXT NOT NULL DEFAULT 'pendiente'
        CHECK (estado IN ('pendiente', 'aprobada', 'descartada'))
);
CREATE INDEX IF NOT EXISTS decisiones_dom ON revisiones_dom (empresa_id, diseno, estado, id);
"""

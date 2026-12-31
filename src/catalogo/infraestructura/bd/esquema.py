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
"""

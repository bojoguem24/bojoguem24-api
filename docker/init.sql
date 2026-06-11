-- ============================================================
-- bojoguem24 database initialisation (runs once on first start)
-- ============================================================

CREATE USER bojoguem WITH PASSWORD 'bojoguem123';
CREATE DATABASE bojoguem24 OWNER bojoguem;

\c bojoguem24

-- Extensions
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pg_trgm";
CREATE EXTENSION IF NOT EXISTS "btree_gin";

-- Grant permissions
GRANT ALL PRIVILEGES ON DATABASE bojoguem24 TO bojoguem;
GRANT ALL PRIVILEGES ON SCHEMA public TO bojoguem;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON TABLES TO bojoguem;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON SEQUENCES TO bojoguem;

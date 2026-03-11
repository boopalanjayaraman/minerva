-- EHRbase requires uuid-ossp extension
-- This script runs once when the PostgreSQL container first initialises.

CREATE EXTENSION IF NOT EXISTS "uuid-ossp" SCHEMA pg_catalog;

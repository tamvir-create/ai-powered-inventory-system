-- Master PostgreSQL setup script for Smart Woven Pants Inventory.
-- Run this file with psql from the directory containing all three SQL files:
--   psql -U postgres -f postgresql_setup.sql
--
-- This script creates the database, enables pgvector, then runs the schema
-- files. It uses psql meta-commands (\connect and \ir).

CREATE DATABASE smart_woven_pants_inventory;

\connect smart_woven_pants_inventory

CREATE EXTENSION IF NOT EXISTS vector;

\ir database_schema.sql
\ir knowledge_base.sql

SELECT 'Smart Woven Pants Inventory database setup completed.' AS setup_status;

-- =============================================================================
-- Daily AI Scholar v2.0 - PostgreSQL Initialization Script
-- =============================================================================
-- This script runs when PostgreSQL container is first created

-- Enable pgvector extension for vector similarity search
CREATE EXTENSION IF NOT EXISTS vector;

-- Enable UUID extension
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- Log successful initialization
DO $$
BEGIN
    RAISE NOTICE 'PostgreSQL initialized with pgvector and uuid-ossp extensions';
END $$;

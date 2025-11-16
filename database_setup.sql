-- MLoS Data Governance & Synchronization System (MDGSS)
-- Database Schema Setup for Master and Analyst Databases

-- Enable PostGIS extension
CREATE EXTENSION IF NOT EXISTS postgis;
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- Create roles for different user types
CREATE ROLE master_db_admin LOGIN PASSWORD 'master_admin_2024!';
CREATE ROLE analyst_role LOGIN;
CREATE ROLE readonly_role LOGIN;

-- Grant necessary privileges to roles
GRANT USAGE ON SCHEMA public TO master_db_admin, analyst_role, readonly_role;
GRANT CREATE ON SCHEMA public TO master_db_admin;

-- Create states lookup table
CREATE TABLE IF NOT EXISTS states (
    id SERIAL PRIMARY KEY,
    state_name VARCHAR(100) UNIQUE NOT NULL,
    state_code VARCHAR(10) UNIQUE NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Insert Nigerian states (sample)
INSERT INTO states (state_name, state_code) VALUES
('Borno', 'BO'),
('Adamawa', 'AD'),
('Yobe', 'YO'),
('Bauchi', 'BA'),
('Gombe', 'GO'),
('Taraba', 'TA')
ON CONFLICT (state_name) DO NOTHING;

-- Create users table for authentication
CREATE TABLE IF NOT EXISTS users (
    id SERIAL PRIMARY KEY,
    username VARCHAR(50) UNIQUE NOT NULL,
    email VARCHAR(100) UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    role VARCHAR(20) NOT NULL CHECK (role IN ('master_admin', 'analyst', 'readonly')),
    state_id INTEGER REFERENCES states(id),
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    last_login TIMESTAMP
);

-- Create audit log table
CREATE TABLE IF NOT EXISTS audit_log (
    id SERIAL PRIMARY KEY,
    table_name VARCHAR(100) NOT NULL,
    operation VARCHAR(10) NOT NULL CHECK (operation IN ('INSERT', 'UPDATE', 'DELETE')),
    old_values JSONB,
    new_values JSONB,
    user_id INTEGER REFERENCES users(id),
    username VARCHAR(50),
    state_name VARCHAR(100),
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    sync_status VARCHAR(20) DEFAULT 'pending' CHECK (sync_status IN ('pending', 'synced', 'rejected'))
);

-- Main MLoS table structure
CREATE TABLE IF NOT EXISTS mlos (
    id SERIAL PRIMARY KEY,
    settlement_name VARCHAR(255) NOT NULL,
    state_name VARCHAR(100) NOT NULL,
    lga_name VARCHAR(100),
    ward_name VARCHAR(100),
    longitude DECIMAL(10, 8),
    latitude DECIMAL(10, 8),
    geom GEOMETRY(POINT, 4326),
    population INTEGER,
    settlement_type VARCHAR(50),
    accessibility VARCHAR(100),
    data_source VARCHAR(100),
    collection_date DATE,
    validation_status VARCHAR(20) DEFAULT 'pending' CHECK (validation_status IN ('pending', 'validated', 'rejected')),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    created_by INTEGER REFERENCES users(id),
    updated_by INTEGER REFERENCES users(id),
    version INTEGER DEFAULT 1,
    is_active BOOLEAN DEFAULT TRUE,
    sync_status VARCHAR(20) DEFAULT 'pending' CHECK (sync_status IN ('pending', 'synced', 'rejected')),
    master_record_id INTEGER -- For tracking relationship with master DB
);

-- Create spatial index on geometry column
CREATE INDEX IF NOT EXISTS idx_mlos_geom ON mlos USING GIST (geom);
CREATE INDEX IF NOT EXISTS idx_mlos_state ON mlos (state_name);
CREATE INDEX IF NOT EXISTS idx_mlos_sync_status ON mlos (sync_status);

-- Data validation constraints
CREATE TABLE IF NOT EXISTS validation_rules (
    id SERIAL PRIMARY KEY,
    table_name VARCHAR(100) NOT NULL,
    column_name VARCHAR(100) NOT NULL,
    rule_type VARCHAR(50) NOT NULL,
    rule_value TEXT NOT NULL,
    error_message TEXT NOT NULL,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Insert validation rules
INSERT INTO validation_rules (table_name, column_name, rule_type, rule_value, error_message) VALUES
('mlos', 'longitude', 'range', '-180,180', 'Longitude must be between -180 and 180'),
('mlos', 'latitude', 'range', '-90,90', 'Latitude must be between -90 and 90'),
('mlos', 'settlement_name', 'not_null', '', 'Settlement name is required'),
('mlos', 'state_name', 'not_null', '', 'State name is required'),
('mlos', 'population', 'positive', '', 'Population must be positive number')
ON CONFLICT DO NOTHING;

-- Sync configuration table
CREATE TABLE IF NOT EXISTS sync_config (
    id SERIAL PRIMARY KEY,
    state_name VARCHAR(100) UNIQUE NOT NULL,
    last_sync_time TIMESTAMP,
    sync_frequency_hours INTEGER DEFAULT 24,
    auto_sync_enabled BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Function to update geometry from longitude/latitude
CREATE OR REPLACE FUNCTION update_geometry()
RETURNS TRIGGER AS $$
BEGIN
    IF NEW.longitude IS NOT NULL AND NEW.latitude IS NOT NULL THEN
        NEW.geom = ST_SetSRID(ST_MakePoint(NEW.longitude, NEW.latitude), 4326);
    END IF;
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Trigger to auto-update geometry
CREATE TRIGGER trigger_update_geometry
    BEFORE INSERT OR UPDATE ON mlos
    FOR EACH ROW
    EXECUTE FUNCTION update_geometry();

-- Function to log changes
CREATE OR REPLACE FUNCTION log_mlos_changes()
RETURNS TRIGGER AS $$
BEGIN
    IF TG_OP = 'DELETE' then
        INSERT INTO audit_log (table_name, operation, old_values, username, state_name)
        VALUES ('mlos', 'DELETE', row_to_json(OLD), current_user, OLD.state_name);
        RETURN OLD;
    ELSIF TG_OP = 'UPDATE' then
        INSERT INTO audit_log (table_name, operation, old_values, new_values, username, state_name)
        VALUES ('mlos', 'UPDATE', row_to_json(OLD), row_to_json(NEW), current_user, NEW.state_name);
        RETURN NEW;
    ELSIF TG_OP = 'INSERT' then
        INSERT INTO audit_log (table_name, operation, new_values, username, state_name)
        VALUES ('mlos', 'INSERT', row_to_json(NEW), current_user, NEW.state_name);
        RETURN NEW;
    END IF;
    RETURN NULL;
END;
$$ LANGUAGE plpgsql;

-- Trigger for audit logging
CREATE TRIGGER trigger_audit_mlos
    AFTER INSERT OR UPDATE OR DELETE ON mlos
    FOR EACH ROW
    EXECUTE FUNCTION log_mlos_changes();

-- Grant appropriate permissions
GRANT ALL ON ALL TABLES IN SCHEMA public TO master_db_admin;
GRANT ALL ON ALL SEQUENCES IN SCHEMA public TO master_db_admin;

-- Analysts can only see/modify data from their assigned state
GRANT SELECT, INSERT, UPDATE ON mlos TO analyst_role;
GRANT SELECT ON states, users, validation_rules TO analyst_role;
GRANT INSERT ON audit_log TO analyst_role;

-- Row-level security for state-based access
ALTER TABLE mlos ENABLE ROW LEVEL SECURITY;

-- Policy for analysts to only access their state data
CREATE POLICY analyst_state_access ON mlos
    FOR ALL TO analyst_role
    USING (state_name = (
        SELECT s.state_name 
        FROM users u 
        JOIN states s ON u.state_id = s.id 
        WHERE u.username = current_user
    ));

-- Policy for master admin to access all data
CREATE POLICY master_admin_access ON mlos
    FOR ALL TO master_db_admin
    USING (true);

-- Create views for data quality reporting
CREATE OR REPLACE VIEW v_data_quality_summary AS
SELECT 
    state_name,
    COUNT(*) as total_records,
    COUNT(CASE WHEN longitude IS NULL OR latitude IS NULL THEN 1 END) as missing_coordinates,
    COUNT(CASE WHEN settlement_name IS NULL OR settlement_name = '' THEN 1 END) as missing_names,
    COUNT(CASE WHEN validation_status = 'validated' THEN 1 END) as validated_records,
    COUNT(CASE WHEN validation_status = 'pending' THEN 1 END) as pending_records,
    COUNT(CASE WHEN validation_status = 'rejected' THEN 1 END) as rejected_records,
    COUNT(CASE WHEN sync_status = 'synced' THEN 1 END) as synced_records,
    COUNT(CASE WHEN sync_status = 'pending' THEN 1 END) as pending_sync_records,
    MAX(updated_at) as last_update
FROM mlos
WHERE is_active = TRUE
GROUP BY state_name;

-- View for sync status
CREATE OR REPLACE VIEW v_sync_status AS
SELECT 
    s.state_name,
    sc.last_sync_time,
    sc.auto_sync_enabled,
    COUNT(m.id) as total_records,
    COUNT(CASE WHEN m.sync_status = 'pending' THEN 1 END) as pending_sync,
    COUNT(CASE WHEN m.sync_status = 'synced' THEN 1 END) as synced_records
FROM states s
LEFT JOIN sync_config sc ON s.state_name = sc.state_name
LEFT JOIN mlos m ON s.state_name = m.state_name AND m.is_active = TRUE
GROUP BY s.state_name, sc.last_sync_time, sc.auto_sync_enabled;

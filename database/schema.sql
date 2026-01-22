-- ANPR Production System Database Schema
-- This schema implements the complete data model with optimized indexing,
-- partitioning, and security features as specified in the design document.

-- Enable required extensions
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pgcrypto";
CREATE EXTENSION IF NOT EXISTS "pg_stat_statements";
CREATE EXTENSION IF NOT EXISTS "pg_partman";

-- Create custom types for better type safety
CREATE TYPE source_type AS ENUM ('UPLOAD', 'STREAM', 'BATCH');
CREATE TYPE validation_status AS ENUM ('VALID', 'INVALID', 'UNCERTAIN', 'PENDING');
CREATE TYPE user_role AS ENUM ('ADMIN', 'OPERATOR', 'VIEWER', 'API_USER');
CREATE TYPE audit_action AS ENUM (
    'LOGIN', 'LOGOUT', 'CREATE', 'READ', 'UPDATE', 'DELETE',
    'SECURITY_LOGIN_FAILED', 'SECURITY_ACCOUNT_LOCKED', 'SECURITY_MFA_FAILED',
    'SECURITY_UNAUTHORIZED_ACCESS', 'SECURITY_SUSPICIOUS_ACTIVITY'
);

-- Roles and permissions tables
CREATE TABLE roles (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(255) UNIQUE NOT NULL,
    description TEXT,
    permissions JSONB NOT NULL DEFAULT '[]',
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Users table with comprehensive security features
CREATE TABLE users (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    username VARCHAR(255) UNIQUE NOT NULL,
    email VARCHAR(255) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    salt VARCHAR(255) NOT NULL,
    mfa_secret VARCHAR(255),
    mfa_enabled BOOLEAN NOT NULL DEFAULT FALSE,
    role_id UUID NOT NULL REFERENCES roles(id),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    last_login TIMESTAMPTZ,
    failed_login_attempts INTEGER DEFAULT 0,
    locked_until TIMESTAMPTZ,
    password_changed_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    session_token VARCHAR(512),
    session_expires_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    
    -- Security constraints
    CONSTRAINT chk_failed_attempts CHECK (failed_login_attempts >= 0 AND failed_login_attempts <= 10),
    CONSTRAINT chk_password_age CHECK (password_changed_at <= NOW()),
    CONSTRAINT chk_session_validity CHECK (
        (session_token IS NULL AND session_expires_at IS NULL) OR
        (session_token IS NOT NULL AND session_expires_at IS NOT NULL)
    )
);

-- ANPR Results table with time-based partitioning
CREATE TABLE anpr_results (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    timestamp TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    
    -- Image metadata
    image_width INTEGER NOT NULL,
    image_height INTEGER NOT NULL,
    image_format VARCHAR(10) NOT NULL,
    image_size_bytes INTEGER NOT NULL,
    image_checksum VARCHAR(64) NOT NULL,
    camera_id VARCHAR(255),
    location_lat DECIMAL(10, 8),
    location_lng DECIMAL(11, 8),
    
    -- Detection results (encrypted)
    detections_encrypted BYTEA NOT NULL,
    detections_key_id UUID NOT NULL,
    
    -- Processing metadata
    processing_time_ms INTEGER NOT NULL,
    confidence_score DECIMAL(5,4) NOT NULL,
    detection_count INTEGER NOT NULL DEFAULT 0,
    
    -- Source information
    source_type source_type NOT NULL,
    source_id VARCHAR(255) NOT NULL,
    user_id UUID NOT NULL REFERENCES users(id),
    session_id UUID NOT NULL,
    ip_address INET NOT NULL,
    user_agent TEXT,
    
    -- Audit fields
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    
    -- Constraints
    CONSTRAINT chk_image_dimensions CHECK (image_width > 0 AND image_height > 0),
    CONSTRAINT chk_image_size CHECK (image_size_bytes > 0),
    CONSTRAINT chk_processing_time CHECK (processing_time_ms >= 0),
    CONSTRAINT chk_confidence_score CHECK (confidence_score >= 0.0 AND confidence_score <= 1.0),
    CONSTRAINT chk_detection_count CHECK (detection_count >= 0),
    CONSTRAINT chk_location_lat CHECK (location_lat IS NULL OR (location_lat >= -90 AND location_lat <= 90)),
    CONSTRAINT chk_location_lng CHECK (location_lng IS NULL OR (location_lng >= -180 AND location_lng <= 180))
) PARTITION BY RANGE (timestamp);

-- Create monthly partitions for ANPR results (automated by pg_partman)
SELECT partman.create_parent(
    p_parent_table => 'public.anpr_results',
    p_control => 'timestamp',
    p_type => 'range',
    p_interval => 'monthly',
    p_premake => 3
);

-- Plate detections table (normalized from ANPR results for better querying)
CREATE TABLE plate_detections (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    anpr_result_id UUID NOT NULL REFERENCES anpr_results(id) ON DELETE CASCADE,
    
    -- Bounding box coordinates
    bbox_x INTEGER NOT NULL,
    bbox_y INTEGER NOT NULL,
    bbox_width INTEGER NOT NULL,
    bbox_height INTEGER NOT NULL,
    
    -- Plate text (encrypted)
    plate_text_encrypted BYTEA NOT NULL,
    plate_text_key_id UUID NOT NULL,
    
    -- Recognition metadata
    confidence DECIMAL(5,4) NOT NULL,
    country_code VARCHAR(3),
    validation_status validation_status NOT NULL DEFAULT 'PENDING',
    
    -- OCR metadata
    ocr_engine VARCHAR(50) NOT NULL,
    ocr_version VARCHAR(20) NOT NULL,
    character_confidences JSONB,
    
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    
    -- Constraints
    CONSTRAINT chk_bbox_coordinates CHECK (
        bbox_x >= 0 AND bbox_y >= 0 AND 
        bbox_width > 0 AND bbox_height > 0
    ),
    CONSTRAINT chk_confidence CHECK (confidence >= 0.0 AND confidence <= 1.0)
);

-- Encryption keys table for key management
CREATE TABLE encryption_keys (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    key_name VARCHAR(255) UNIQUE NOT NULL,
    key_data_encrypted BYTEA NOT NULL,
    algorithm VARCHAR(50) NOT NULL DEFAULT 'AES-256-GCM',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    expires_at TIMESTAMPTZ NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    rotation_count INTEGER NOT NULL DEFAULT 0,
    
    -- Constraints
    CONSTRAINT chk_key_expiry CHECK (expires_at > created_at),
    CONSTRAINT chk_rotation_count CHECK (rotation_count >= 0)
);

-- Audit logs table with time-based partitioning and integrity verification
CREATE TABLE audit_logs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    timestamp TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    
    -- User and session information
    user_id UUID REFERENCES users(id),
    username VARCHAR(255),
    session_id UUID,
    
    -- Action details
    action audit_action NOT NULL,
    resource_type VARCHAR(255) NOT NULL,
    resource_id VARCHAR(255),
    
    -- Request metadata
    ip_address INET NOT NULL,
    user_agent TEXT,
    request_id UUID,
    
    -- Additional details
    details JSONB,
    
    -- Integrity verification
    signature VARCHAR(512) NOT NULL,
    signature_algorithm VARCHAR(50) NOT NULL DEFAULT 'HMAC-SHA256',
    
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    
    -- Constraints
    CONSTRAINT chk_signature_not_empty CHECK (LENGTH(signature) > 0)
) PARTITION BY RANGE (timestamp);

-- Create monthly partitions for audit logs
SELECT partman.create_parent(
    p_parent_table => 'public.audit_logs',
    p_control => 'timestamp',
    p_type => 'range',
    p_interval => 'monthly',
    p_premake => 3
);

-- Configuration table for system settings
CREATE TABLE system_config (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    config_key VARCHAR(255) UNIQUE NOT NULL,
    config_value_encrypted BYTEA,
    config_value_plain TEXT,
    is_encrypted BOOLEAN NOT NULL DEFAULT FALSE,
    description TEXT,
    config_type VARCHAR(50) NOT NULL DEFAULT 'STRING',
    is_sensitive BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    
    -- Constraints
    CONSTRAINT chk_config_value CHECK (
        (is_encrypted = TRUE AND config_value_encrypted IS NOT NULL AND config_value_plain IS NULL) OR
        (is_encrypted = FALSE AND config_value_encrypted IS NULL AND config_value_plain IS NOT NULL)
    )
);

-- Webhook configurations table
CREATE TABLE webhook_configs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(255) NOT NULL,
    url VARCHAR(2048) NOT NULL,
    secret_key VARCHAR(255) NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    events JSONB NOT NULL DEFAULT '[]',
    headers JSONB DEFAULT '{}',
    timeout_seconds INTEGER NOT NULL DEFAULT 30,
    retry_count INTEGER NOT NULL DEFAULT 3,
    created_by UUID NOT NULL REFERENCES users(id),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    
    -- Constraints
    CONSTRAINT chk_timeout CHECK (timeout_seconds > 0 AND timeout_seconds <= 300),
    CONSTRAINT chk_retry_count CHECK (retry_count >= 0 AND retry_count <= 10)
);

-- Webhook delivery logs
CREATE TABLE webhook_deliveries (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    webhook_config_id UUID NOT NULL REFERENCES webhook_configs(id),
    anpr_result_id UUID REFERENCES anpr_results(id),
    event_type VARCHAR(100) NOT NULL,
    payload JSONB NOT NULL,
    response_status INTEGER,
    response_body TEXT,
    delivery_time_ms INTEGER,
    attempt_count INTEGER NOT NULL DEFAULT 1,
    delivered_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    
    -- Constraints
    CONSTRAINT chk_response_status CHECK (response_status IS NULL OR (response_status >= 100 AND response_status < 600)),
    CONSTRAINT chk_delivery_time CHECK (delivery_time_ms IS NULL OR delivery_time_ms >= 0),
    CONSTRAINT chk_attempt_count CHECK (attempt_count > 0)
);

-- Rate limiting table
CREATE TABLE rate_limits (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID REFERENCES users(id),
    ip_address INET,
    endpoint VARCHAR(255) NOT NULL,
    request_count INTEGER NOT NULL DEFAULT 1,
    window_start TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    window_duration_seconds INTEGER NOT NULL DEFAULT 60,
    limit_per_window INTEGER NOT NULL DEFAULT 100,
    
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    
    -- Constraints
    CONSTRAINT chk_request_count CHECK (request_count > 0),
    CONSTRAINT chk_window_duration CHECK (window_duration_seconds > 0),
    CONSTRAINT chk_limit_per_window CHECK (limit_per_window > 0),
    CONSTRAINT chk_user_or_ip CHECK (user_id IS NOT NULL OR ip_address IS NOT NULL)
);

-- Performance metrics table
CREATE TABLE performance_metrics (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    timestamp TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    service_name VARCHAR(100) NOT NULL,
    metric_name VARCHAR(100) NOT NULL,
    metric_value DECIMAL(15,6) NOT NULL,
    metric_unit VARCHAR(20),
    tags JSONB DEFAULT '{}',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
) PARTITION BY RANGE (timestamp);

-- Create daily partitions for performance metrics
SELECT partman.create_parent(
    p_parent_table => 'public.performance_metrics',
    p_control => 'timestamp',
    p_type => 'range',
    p_interval => 'daily',
    p_premake => 7
);

-- ============================================================================
-- INDEXES FOR OPTIMAL QUERY PERFORMANCE
-- ============================================================================

-- Users table indexes
CREATE INDEX idx_users_username ON users (username) WHERE is_active = TRUE;
CREATE INDEX idx_users_email ON users (email) WHERE is_active = TRUE;
CREATE INDEX idx_users_role ON users (role_id);
CREATE INDEX idx_users_session ON users (session_token) WHERE session_token IS NOT NULL;
CREATE INDEX idx_users_locked ON users (locked_until) WHERE locked_until IS NOT NULL;

-- ANPR Results indexes (optimized for common query patterns)
CREATE INDEX idx_anpr_results_timestamp ON anpr_results (timestamp DESC);
CREATE INDEX idx_anpr_results_user_time ON anpr_results (user_id, timestamp DESC);
CREATE INDEX idx_anpr_results_source ON anpr_results (source_type, source_id);
CREATE INDEX idx_anpr_results_confidence ON anpr_results (confidence_score DESC) WHERE confidence_score >= 0.8;
CREATE INDEX idx_anpr_results_camera ON anpr_results (camera_id, timestamp DESC) WHERE camera_id IS NOT NULL;
CREATE INDEX idx_anpr_results_location ON anpr_results (location_lat, location_lng) WHERE location_lat IS NOT NULL;
CREATE INDEX idx_anpr_results_processing_time ON anpr_results (processing_time_ms);

-- Composite indexes for complex queries
CREATE INDEX idx_anpr_results_time_confidence ON anpr_results (timestamp DESC, confidence_score DESC);
CREATE INDEX idx_anpr_results_user_source_time ON anpr_results (user_id, source_type, timestamp DESC);

-- Plate detections indexes
CREATE INDEX idx_plate_detections_anpr_result ON plate_detections (anpr_result_id);
CREATE INDEX idx_plate_detections_confidence ON plate_detections (confidence DESC);
CREATE INDEX idx_plate_detections_country ON plate_detections (country_code) WHERE country_code IS NOT NULL;
CREATE INDEX idx_plate_detections_validation ON plate_detections (validation_status);
CREATE INDEX idx_plate_detections_created ON plate_detections (created_at DESC);

-- Audit logs indexes
CREATE INDEX idx_audit_logs_timestamp ON audit_logs (timestamp DESC);
CREATE INDEX idx_audit_logs_user ON audit_logs (user_id, timestamp DESC) WHERE user_id IS NOT NULL;
CREATE INDEX idx_audit_logs_action ON audit_logs (action, timestamp DESC);
CREATE INDEX idx_audit_logs_resource ON audit_logs (resource_type, resource_id);
CREATE INDEX idx_audit_logs_ip ON audit_logs (ip_address, timestamp DESC);
CREATE INDEX idx_audit_logs_security ON audit_logs (timestamp DESC) WHERE action LIKE 'SECURITY_%';

-- Encryption keys indexes
CREATE INDEX idx_encryption_keys_active ON encryption_keys (key_name) WHERE is_active = TRUE;
CREATE INDEX idx_encryption_keys_expiry ON encryption_keys (expires_at) WHERE is_active = TRUE;

-- Webhook indexes
CREATE INDEX idx_webhook_configs_active ON webhook_configs (is_active, created_at DESC) WHERE is_active = TRUE;
CREATE INDEX idx_webhook_deliveries_config ON webhook_deliveries (webhook_config_id, created_at DESC);
CREATE INDEX idx_webhook_deliveries_anpr ON webhook_deliveries (anpr_result_id) WHERE anpr_result_id IS NOT NULL;
CREATE INDEX idx_webhook_deliveries_status ON webhook_deliveries (response_status, created_at DESC) WHERE response_status IS NOT NULL;

-- Rate limiting indexes
CREATE INDEX idx_rate_limits_user_endpoint ON rate_limits (user_id, endpoint, window_start DESC) WHERE user_id IS NOT NULL;
CREATE INDEX idx_rate_limits_ip_endpoint ON rate_limits (ip_address, endpoint, window_start DESC) WHERE ip_address IS NOT NULL;
CREATE INDEX idx_rate_limits_cleanup ON rate_limits (window_start) WHERE window_start < NOW() - INTERVAL '1 hour';

-- Performance metrics indexes
CREATE INDEX idx_performance_metrics_service_metric ON performance_metrics (service_name, metric_name, timestamp DESC);
CREATE INDEX idx_performance_metrics_timestamp ON performance_metrics (timestamp DESC);

-- ============================================================================
-- FUNCTIONS AND TRIGGERS
-- ============================================================================

-- Function to update the updated_at timestamp
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ language 'plpgsql';

-- Apply updated_at triggers to relevant tables
CREATE TRIGGER update_users_updated_at BEFORE UPDATE ON users
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_anpr_results_updated_at BEFORE UPDATE ON anpr_results
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_system_config_updated_at BEFORE UPDATE ON system_config
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_webhook_configs_updated_at BEFORE UPDATE ON webhook_configs
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_rate_limits_updated_at BEFORE UPDATE ON rate_limits
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

-- Function to generate audit log signature
CREATE OR REPLACE FUNCTION generate_audit_signature(
    p_timestamp TIMESTAMPTZ,
    p_user_id UUID,
    p_action TEXT,
    p_resource_type TEXT,
    p_resource_id TEXT,
    p_ip_address INET,
    p_details JSONB
) RETURNS TEXT AS $$
DECLARE
    signature_data TEXT;
    signature_key TEXT;
BEGIN
    -- Get the current signing key from system config
    SELECT config_value_plain INTO signature_key 
    FROM system_config 
    WHERE config_key = 'audit_signature_key' AND is_encrypted = FALSE;
    
    IF signature_key IS NULL THEN
        RAISE EXCEPTION 'Audit signature key not found in system configuration';
    END IF;
    
    -- Create signature data string
    signature_data := CONCAT(
        EXTRACT(EPOCH FROM p_timestamp)::TEXT, '|',
        COALESCE(p_user_id::TEXT, ''), '|',
        p_action, '|',
        p_resource_type, '|',
        COALESCE(p_resource_id, ''), '|',
        p_ip_address::TEXT, '|',
        COALESCE(p_details::TEXT, '{}')
    );
    
    -- Generate HMAC-SHA256 signature
    RETURN encode(hmac(signature_data, signature_key, 'sha256'), 'hex');
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- Trigger to automatically generate audit log signatures
CREATE OR REPLACE FUNCTION audit_log_signature_trigger()
RETURNS TRIGGER AS $$
BEGIN
    NEW.signature = generate_audit_signature(
        NEW.timestamp,
        NEW.user_id,
        NEW.action::TEXT,
        NEW.resource_type,
        NEW.resource_id,
        NEW.ip_address,
        NEW.details
    );
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER audit_logs_signature_trigger 
    BEFORE INSERT ON audit_logs
    FOR EACH ROW EXECUTE FUNCTION audit_log_signature_trigger();

-- Function to clean up old rate limit records
CREATE OR REPLACE FUNCTION cleanup_old_rate_limits()
RETURNS INTEGER AS $$
DECLARE
    deleted_count INTEGER;
BEGIN
    DELETE FROM rate_limits 
    WHERE window_start < NOW() - INTERVAL '1 hour';
    
    GET DIAGNOSTICS deleted_count = ROW_COUNT;
    RETURN deleted_count;
END;
$$ LANGUAGE plpgsql;

-- ============================================================================
-- INITIAL DATA AND CONFIGURATION
-- ============================================================================

-- Insert default roles
INSERT INTO roles (name, description, permissions) VALUES
('ADMIN', 'System Administrator with full access', 
 '["*"]'::jsonb),
('OPERATOR', 'System Operator with processing and monitoring access', 
 '["anpr:process", "anpr:read", "monitoring:read", "webhooks:manage"]'::jsonb),
('VIEWER', 'Read-only access to ANPR results', 
 '["anpr:read"]'::jsonb),
('API_USER', 'External API access with limited permissions', 
 '["anpr:process", "anpr:read"]'::jsonb);

-- Insert system configuration defaults
INSERT INTO system_config (config_key, config_value_plain, description, config_type, is_sensitive) VALUES
('max_file_size_mb', '50', 'Maximum file size for image uploads in MB', 'INTEGER', FALSE),
('session_timeout_minutes', '60', 'User session timeout in minutes', 'INTEGER', FALSE),
('max_failed_login_attempts', '3', 'Maximum failed login attempts before account lockout', 'INTEGER', FALSE),
('account_lockout_duration_minutes', '30', 'Account lockout duration in minutes', 'INTEGER', FALSE),
('rate_limit_requests_per_minute', '100', 'Rate limit for API requests per minute per user', 'INTEGER', FALSE),
('webhook_timeout_seconds', '30', 'Webhook delivery timeout in seconds', 'INTEGER', FALSE),
('data_retention_days', '2555', 'Data retention period in days (7 years)', 'INTEGER', FALSE),
('backup_interval_hours', '6', 'Database backup interval in hours', 'INTEGER', FALSE),
('key_rotation_days', '90', 'Encryption key rotation interval in days', 'INTEGER', FALSE),
('audit_signature_key', encode(gen_random_bytes(32), 'hex'), 'HMAC key for audit log signatures', 'STRING', TRUE);

-- Create initial admin user (password should be changed on first login)
DO $$
DECLARE
    admin_role_id UUID;
    salt_value VARCHAR(255);
BEGIN
    -- Get admin role ID
    SELECT id INTO admin_role_id FROM roles WHERE name = 'ADMIN';
    
    -- Generate salt
    salt_value := encode(gen_random_bytes(32), 'hex');
    
    -- Insert admin user
    INSERT INTO users (username, email, password_hash, salt, role_id, is_active)
    VALUES (
        'admin',
        'admin@anpr-system.local',
        crypt('ChangeMe123!', salt_value),
        salt_value,
        admin_role_id,
        TRUE
    );
END $$;

-- ============================================================================
-- VIEWS FOR COMMON QUERIES
-- ============================================================================

-- View for ANPR results with decrypted data (requires proper permissions)
CREATE VIEW anpr_results_view AS
SELECT 
    ar.id,
    ar.timestamp,
    ar.image_width,
    ar.image_height,
    ar.image_format,
    ar.image_size_bytes,
    ar.camera_id,
    ar.location_lat,
    ar.location_lng,
    ar.processing_time_ms,
    ar.confidence_score,
    ar.detection_count,
    ar.source_type,
    ar.source_id,
    u.username,
    ar.created_at
FROM anpr_results ar
JOIN users u ON ar.user_id = u.id;

-- View for audit log summary
CREATE VIEW audit_summary_view AS
SELECT 
    DATE_TRUNC('hour', timestamp) as hour,
    action,
    COUNT(*) as event_count,
    COUNT(DISTINCT user_id) as unique_users,
    COUNT(DISTINCT ip_address) as unique_ips
FROM audit_logs
WHERE timestamp >= NOW() - INTERVAL '24 hours'
GROUP BY DATE_TRUNC('hour', timestamp), action
ORDER BY hour DESC, event_count DESC;

-- View for system performance metrics
CREATE VIEW performance_summary_view AS
SELECT 
    service_name,
    metric_name,
    AVG(metric_value) as avg_value,
    MIN(metric_value) as min_value,
    MAX(metric_value) as max_value,
    COUNT(*) as sample_count
FROM performance_metrics
WHERE timestamp >= NOW() - INTERVAL '1 hour'
GROUP BY service_name, metric_name
ORDER BY service_name, metric_name;

-- ============================================================================
-- SECURITY POLICIES (Row Level Security)
-- ============================================================================

-- Enable RLS on sensitive tables
ALTER TABLE anpr_results ENABLE ROW LEVEL SECURITY;
ALTER TABLE audit_logs ENABLE ROW LEVEL SECURITY;
ALTER TABLE users ENABLE ROW LEVEL SECURITY;

-- Policy for ANPR results - users can only see their own data unless they're admin
CREATE POLICY anpr_results_access_policy ON anpr_results
    FOR ALL TO PUBLIC
    USING (
        user_id = current_setting('app.current_user_id')::UUID OR
        EXISTS (
            SELECT 1 FROM users u 
            JOIN roles r ON u.role_id = r.id 
            WHERE u.id = current_setting('app.current_user_id')::UUID 
            AND r.name = 'ADMIN'
        )
    );

-- Policy for audit logs - only admins can access
CREATE POLICY audit_logs_admin_policy ON audit_logs
    FOR ALL TO PUBLIC
    USING (
        EXISTS (
            SELECT 1 FROM users u 
            JOIN roles r ON u.role_id = r.id 
            WHERE u.id = current_setting('app.current_user_id')::UUID 
            AND r.name = 'ADMIN'
        )
    );

-- Policy for users - users can see their own record, admins can see all
CREATE POLICY users_access_policy ON users
    FOR ALL TO PUBLIC
    USING (
        id = current_setting('app.current_user_id')::UUID OR
        EXISTS (
            SELECT 1 FROM users u 
            JOIN roles r ON u.role_id = r.id 
            WHERE u.id = current_setting('app.current_user_id')::UUID 
            AND r.name = 'ADMIN'
        )
    );

-- ============================================================================
-- MAINTENANCE AND MONITORING
-- ============================================================================

-- Function to get database health statistics
CREATE OR REPLACE FUNCTION get_database_health()
RETURNS TABLE (
    metric_name TEXT,
    metric_value NUMERIC,
    metric_unit TEXT,
    status TEXT
) AS $$
BEGIN
    RETURN QUERY
    SELECT 
        'total_anpr_results'::TEXT,
        COUNT(*)::NUMERIC,
        'records'::TEXT,
        CASE WHEN COUNT(*) > 0 THEN 'OK' ELSE 'WARNING' END::TEXT
    FROM anpr_results
    
    UNION ALL
    
    SELECT 
        'avg_processing_time_ms'::TEXT,
        AVG(processing_time_ms)::NUMERIC,
        'milliseconds'::TEXT,
        CASE 
            WHEN AVG(processing_time_ms) < 100 THEN 'OK'
            WHEN AVG(processing_time_ms) < 500 THEN 'WARNING'
            ELSE 'CRITICAL'
        END::TEXT
    FROM anpr_results
    WHERE timestamp >= NOW() - INTERVAL '1 hour'
    
    UNION ALL
    
    SELECT 
        'active_users'::TEXT,
        COUNT(*)::NUMERIC,
        'users'::TEXT,
        'OK'::TEXT
    FROM users
    WHERE is_active = TRUE
    
    UNION ALL
    
    SELECT 
        'database_size'::TEXT,
        pg_database_size(current_database())::NUMERIC / (1024*1024*1024),
        'GB'::TEXT,
        'OK'::TEXT;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- Create a scheduled job to clean up old data (requires pg_cron extension)
-- This would typically be set up separately in production
COMMENT ON FUNCTION cleanup_old_rate_limits() IS 'Run this function every hour to clean up old rate limit records';

-- Grant appropriate permissions
GRANT USAGE ON SCHEMA public TO anpr_user;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO anpr_user;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO anpr_user;
GRANT EXECUTE ON ALL FUNCTIONS IN SCHEMA public TO anpr_user;

-- Create read-only user for monitoring
CREATE USER anpr_monitor WITH PASSWORD 'monitor_password_change_me';
GRANT CONNECT ON DATABASE anpr_main TO anpr_monitor;
GRANT USAGE ON SCHEMA public TO anpr_monitor;
GRANT SELECT ON performance_metrics, audit_summary_view, performance_summary_view TO anpr_monitor;
GRANT EXECUTE ON FUNCTION get_database_health() TO anpr_monitor;

COMMENT ON DATABASE anpr_main IS 'ANPR Production System Main Database - Contains all ANPR processing data with encryption, partitioning, and comprehensive audit logging';
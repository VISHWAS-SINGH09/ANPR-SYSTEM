#!/bin/bash

# ANPR Production System Database Backup and Restore Script
# This script provides automated backup, restore, and replication management
# for the PostgreSQL database with encryption and point-in-time recovery.

set -euo pipefail

# Configuration
POSTGRES_HOST="${POSTGRES_HOST:-postgres-service}"
POSTGRES_PORT="${POSTGRES_PORT:-5432}"
POSTGRES_DB="${POSTGRES_DB:-anpr_main}"
POSTGRES_USER="${POSTGRES_USER:-anpr_user}"
BACKUP_DIR="${BACKUP_DIR:-/var/backups/postgresql}"
ENCRYPTION_KEY_FILE="${ENCRYPTION_KEY_FILE:-/etc/secrets/backup-encryption-key}"
RETENTION_DAYS="${RETENTION_DAYS:-30}"
S3_BUCKET="${S3_BUCKET:-}"
AWS_REGION="${AWS_REGION:-us-east-1}"

# Logging
LOG_FILE="/var/log/anpr-backup.log"
exec 1> >(tee -a "$LOG_FILE")
exec 2>&1

log() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] $1"
}

error() {
    log "ERROR: $1"
    exit 1
}

# Check dependencies
check_dependencies() {
    local deps=("pg_dump" "pg_restore" "psql" "openssl" "gzip")
    
    for dep in "${deps[@]}"; do
        if ! command -v "$dep" &> /dev/null; then
            error "Required dependency '$dep' not found"
        fi
    done
    
    if [[ -n "$S3_BUCKET" ]] && ! command -v "aws" &> /dev/null; then
        error "AWS CLI required for S3 backup but not found"
    fi
}

# Create backup directory
setup_backup_dir() {
    mkdir -p "$BACKUP_DIR"
    chmod 700 "$BACKUP_DIR"
}

# Generate backup filename
get_backup_filename() {
    local timestamp=$(date '+%Y%m%d_%H%M%S')
    echo "${POSTGRES_DB}_backup_${timestamp}.sql.gz.enc"
}

# Encrypt file
encrypt_file() {
    local input_file="$1"
    local output_file="$2"
    
    if [[ ! -f "$ENCRYPTION_KEY_FILE" ]]; then
        error "Encryption key file not found: $ENCRYPTION_KEY_FILE"
    fi
    
    openssl enc -aes-256-cbc -salt -in "$input_file" -out "$output_file" -pass file:"$ENCRYPTION_KEY_FILE"
    rm "$input_file"  # Remove unencrypted file
}

# Decrypt file
decrypt_file() {
    local input_file="$1"
    local output_file="$2"
    
    if [[ ! -f "$ENCRYPTION_KEY_FILE" ]]; then
        error "Encryption key file not found: $ENCRYPTION_KEY_FILE"
    fi
    
    openssl enc -aes-256-cbc -d -in "$input_file" -out "$output_file" -pass file:"$ENCRYPTION_KEY_FILE"
}

# Upload to S3
upload_to_s3() {
    local file_path="$1"
    local s3_key="$2"
    
    if [[ -n "$S3_BUCKET" ]]; then
        log "Uploading backup to S3: s3://$S3_BUCKET/$s3_key"
        aws s3 cp "$file_path" "s3://$S3_BUCKET/$s3_key" --region "$AWS_REGION" --storage-class STANDARD_IA
        
        # Verify upload
        if aws s3 ls "s3://$S3_BUCKET/$s3_key" --region "$AWS_REGION" > /dev/null; then
            log "S3 upload successful"
        else
            error "S3 upload verification failed"
        fi
    fi
}

# Download from S3
download_from_s3() {
    local s3_key="$1"
    local local_path="$2"
    
    if [[ -n "$S3_BUCKET" ]]; then
        log "Downloading backup from S3: s3://$S3_BUCKET/$s3_key"
        aws s3 cp "s3://$S3_BUCKET/$s3_key" "$local_path" --region "$AWS_REGION"
    else
        error "S3_BUCKET not configured"
    fi
}

# Create full database backup
create_backup() {
    log "Starting database backup for $POSTGRES_DB"
    
    local backup_filename=$(get_backup_filename)
    local temp_file="/tmp/${backup_filename%.enc}"
    local final_file="$BACKUP_DIR/$backup_filename"
    
    # Create compressed dump
    log "Creating database dump..."
    PGPASSWORD="$POSTGRES_PASSWORD" pg_dump \
        -h "$POSTGRES_HOST" \
        -p "$POSTGRES_PORT" \
        -U "$POSTGRES_USER" \
        -d "$POSTGRES_DB" \
        --verbose \
        --no-password \
        --format=custom \
        --compress=9 \
        --no-privileges \
        --no-owner \
        --exclude-table-data='rate_limits' \
        --exclude-table-data='performance_metrics' \
        | gzip > "$temp_file"
    
    if [[ ${PIPESTATUS[0]} -ne 0 ]]; then
        error "pg_dump failed"
    fi
    
    # Encrypt backup
    log "Encrypting backup..."
    encrypt_file "$temp_file" "$final_file"
    
    # Upload to S3 if configured
    if [[ -n "$S3_BUCKET" ]]; then
        local s3_key="anpr-backups/$(date '+%Y/%m/%d')/$backup_filename"
        upload_to_s3 "$final_file" "$s3_key"
    fi
    
    log "Backup completed: $final_file"
    
    # Create backup metadata
    cat > "$BACKUP_DIR/${backup_filename}.meta" << EOF
{
    "filename": "$backup_filename",
    "database": "$POSTGRES_DB",
    "timestamp": "$(date -u '+%Y-%m-%dT%H:%M:%SZ')",
    "size_bytes": $(stat -c%s "$final_file"),
    "checksum": "$(sha256sum "$final_file" | cut -d' ' -f1)",
    "encrypted": true,
    "compression": "gzip",
    "s3_uploaded": $([ -n "$S3_BUCKET" ] && echo "true" || echo "false")
}
EOF
    
    return 0
}

# Restore database from backup
restore_backup() {
    local backup_file="$1"
    local target_db="${2:-$POSTGRES_DB}"
    
    log "Starting database restore from $backup_file to $target_db"
    
    if [[ ! -f "$backup_file" ]]; then
        # Try to download from S3
        if [[ -n "$S3_BUCKET" ]]; then
            local s3_key="anpr-backups/$(basename "$backup_file")"
            download_from_s3 "$s3_key" "$backup_file"
        else
            error "Backup file not found: $backup_file"
        fi
    fi
    
    local temp_file="/tmp/restore_$(date +%s).sql.gz"
    
    # Decrypt backup
    log "Decrypting backup..."
    decrypt_file "$backup_file" "$temp_file"
    
    # Create target database if it doesn't exist
    log "Preparing target database..."
    PGPASSWORD="$POSTGRES_PASSWORD" psql \
        -h "$POSTGRES_HOST" \
        -p "$POSTGRES_PORT" \
        -U "$POSTGRES_USER" \
        -d postgres \
        -c "SELECT 1 FROM pg_database WHERE datname='$target_db'" | grep -q 1 || \
    PGPASSWORD="$POSTGRES_PASSWORD" psql \
        -h "$POSTGRES_HOST" \
        -p "$POSTGRES_PORT" \
        -U "$POSTGRES_USER" \
        -d postgres \
        -c "CREATE DATABASE $target_db OWNER $POSTGRES_USER"
    
    # Restore database
    log "Restoring database..."
    gunzip -c "$temp_file" | PGPASSWORD="$POSTGRES_PASSWORD" pg_restore \
        -h "$POSTGRES_HOST" \
        -p "$POSTGRES_PORT" \
        -U "$POSTGRES_USER" \
        -d "$target_db" \
        --verbose \
        --no-password \
        --clean \
        --if-exists \
        --no-privileges \
        --no-owner
    
    if [[ ${PIPESTATUS[1]} -ne 0 ]]; then
        error "Database restore failed"
    fi
    
    # Clean up
    rm -f "$temp_file"
    
    log "Database restore completed successfully"
}

# Clean up old backups
cleanup_old_backups() {
    log "Cleaning up backups older than $RETENTION_DAYS days"
    
    find "$BACKUP_DIR" -name "*.sql.gz.enc" -mtime +$RETENTION_DAYS -delete
    find "$BACKUP_DIR" -name "*.meta" -mtime +$RETENTION_DAYS -delete
    
    # Clean up S3 backups if configured
    if [[ -n "$S3_BUCKET" ]]; then
        local cutoff_date=$(date -d "$RETENTION_DAYS days ago" '+%Y-%m-%d')
        log "Cleaning up S3 backups older than $cutoff_date"
        
        aws s3api list-objects-v2 \
            --bucket "$S3_BUCKET" \
            --prefix "anpr-backups/" \
            --query "Contents[?LastModified<='$cutoff_date'].Key" \
            --output text | \
        while read -r key; do
            if [[ -n "$key" && "$key" != "None" ]]; then
                aws s3 rm "s3://$S3_BUCKET/$key"
                log "Deleted S3 object: $key"
            fi
        done
    fi
}

# List available backups
list_backups() {
    log "Available local backups:"
    
    if [[ -d "$BACKUP_DIR" ]]; then
        for backup in "$BACKUP_DIR"/*.sql.gz.enc; do
            if [[ -f "$backup" ]]; then
                local meta_file="${backup}.meta"
                local size=$(stat -c%s "$backup" 2>/dev/null || echo "unknown")
                local date=$(stat -c%y "$backup" 2>/dev/null || echo "unknown")
                
                echo "  $(basename "$backup") - Size: $size bytes - Date: $date"
                
                if [[ -f "$meta_file" ]]; then
                    echo "    Metadata: $(cat "$meta_file")"
                fi
            fi
        done
    else
        echo "  No local backups found"
    fi
    
    if [[ -n "$S3_BUCKET" ]]; then
        log "Available S3 backups:"
        aws s3 ls "s3://$S3_BUCKET/anpr-backups/" --recursive --human-readable
    fi
}

# Verify backup integrity
verify_backup() {
    local backup_file="$1"
    
    log "Verifying backup integrity: $backup_file"
    
    if [[ ! -f "$backup_file" ]]; then
        error "Backup file not found: $backup_file"
    fi
    
    local meta_file="${backup_file}.meta"
    if [[ -f "$meta_file" ]]; then
        local expected_checksum=$(jq -r '.checksum' "$meta_file" 2>/dev/null || echo "")
        if [[ -n "$expected_checksum" ]]; then
            local actual_checksum=$(sha256sum "$backup_file" | cut -d' ' -f1)
            if [[ "$expected_checksum" == "$actual_checksum" ]]; then
                log "Checksum verification passed"
            else
                error "Checksum verification failed. Expected: $expected_checksum, Actual: $actual_checksum"
            fi
        fi
    fi
    
    # Test decryption
    local temp_file="/tmp/verify_$(date +%s).sql.gz"
    decrypt_file "$backup_file" "$temp_file"
    
    # Test gzip integrity
    if gzip -t "$temp_file"; then
        log "Backup file integrity verified successfully"
    else
        error "Backup file is corrupted"
    fi
    
    rm -f "$temp_file"
}

# Setup replication
setup_replication() {
    log "Setting up PostgreSQL replication"
    
    # This would typically involve:
    # 1. Configuring postgresql.conf for replication
    # 2. Setting up pg_hba.conf for replication user
    # 3. Creating replication slots
    # 4. Configuring standby server
    
    log "Replication setup requires manual configuration of postgresql.conf and pg_hba.conf"
    log "Please refer to PostgreSQL documentation for detailed replication setup"
}

# Health check
health_check() {
    log "Performing database health check"
    
    # Check database connectivity
    if PGPASSWORD="$POSTGRES_PASSWORD" psql \
        -h "$POSTGRES_HOST" \
        -p "$POSTGRES_PORT" \
        -U "$POSTGRES_USER" \
        -d "$POSTGRES_DB" \
        -c "SELECT 1" > /dev/null 2>&1; then
        log "Database connectivity: OK"
    else
        error "Database connectivity: FAILED"
    fi
    
    # Check database size
    local db_size=$(PGPASSWORD="$POSTGRES_PASSWORD" psql \
        -h "$POSTGRES_HOST" \
        -p "$POSTGRES_PORT" \
        -U "$POSTGRES_USER" \
        -d "$POSTGRES_DB" \
        -t -c "SELECT pg_size_pretty(pg_database_size('$POSTGRES_DB'))" | xargs)
    
    log "Database size: $db_size"
    
    # Check recent backup
    local latest_backup=$(find "$BACKUP_DIR" -name "*.sql.gz.enc" -type f -printf '%T@ %p\n' 2>/dev/null | sort -n | tail -1 | cut -d' ' -f2-)
    if [[ -n "$latest_backup" ]]; then
        local backup_age=$(( ($(date +%s) - $(stat -c%Y "$latest_backup")) / 3600 ))
        log "Latest backup: $(basename "$latest_backup") (${backup_age} hours old)"
        
        if [[ $backup_age -gt 24 ]]; then
            log "WARNING: Latest backup is more than 24 hours old"
        fi
    else
        log "WARNING: No backups found"
    fi
}

# Main function
main() {
    local command="${1:-help}"
    
    case "$command" in
        "backup")
            check_dependencies
            setup_backup_dir
            create_backup
            cleanup_old_backups
            ;;
        "restore")
            local backup_file="${2:-}"
            local target_db="${3:-$POSTGRES_DB}"
            
            if [[ -z "$backup_file" ]]; then
                error "Usage: $0 restore <backup_file> [target_database]"
            fi
            
            check_dependencies
            restore_backup "$backup_file" "$target_db"
            ;;
        "list")
            list_backups
            ;;
        "verify")
            local backup_file="${2:-}"
            
            if [[ -z "$backup_file" ]]; then
                error "Usage: $0 verify <backup_file>"
            fi
            
            verify_backup "$backup_file"
            ;;
        "cleanup")
            cleanup_old_backups
            ;;
        "health")
            health_check
            ;;
        "setup-replication")
            setup_replication
            ;;
        "help"|*)
            cat << EOF
ANPR Database Backup and Restore Script

Usage: $0 <command> [options]

Commands:
    backup                     Create encrypted database backup
    restore <file> [db]        Restore database from backup file
    list                       List available backups
    verify <file>              Verify backup file integrity
    cleanup                    Remove old backups based on retention policy
    health                     Perform database health check
    setup-replication          Setup PostgreSQL replication (manual steps)
    help                       Show this help message

Environment Variables:
    POSTGRES_HOST              PostgreSQL host (default: postgres-service)
    POSTGRES_PORT              PostgreSQL port (default: 5432)
    POSTGRES_DB                Database name (default: anpr_main)
    POSTGRES_USER              Database user (default: anpr_user)
    POSTGRES_PASSWORD          Database password (required)
    BACKUP_DIR                 Backup directory (default: /var/backups/postgresql)
    ENCRYPTION_KEY_FILE        Backup encryption key file (required)
    RETENTION_DAYS             Backup retention in days (default: 30)
    S3_BUCKET                  S3 bucket for remote backups (optional)
    AWS_REGION                 AWS region (default: us-east-1)

Examples:
    $0 backup                  # Create a new backup
    $0 restore /path/to/backup.sql.gz.enc  # Restore from backup
    $0 list                    # List all available backups
    $0 verify /path/to/backup.sql.gz.enc   # Verify backup integrity
    $0 health                  # Check database health

EOF
            ;;
    esac
}

# Run main function with all arguments
main "$@"
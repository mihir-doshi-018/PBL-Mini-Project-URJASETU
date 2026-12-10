-- Smart Rural Load Shedding Optimization System
-- Database Schema for MySQL and SQLite compatible syntax

CREATE TABLE IF NOT EXISTS villages (
    village_id VARCHAR(50) PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    district VARCHAR(100) NOT NULL,
    taluka VARCHAR(100) DEFAULT '',
    population INT NOT NULL,
    has_primary_health_center BOOLEAN DEFAULT FALSE,
    has_water_treatment BOOLEAN DEFAULT FALSE,
    outage_debt_mwh DOUBLE NOT NULL DEFAULT 0.0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS feeders (
    feeder_id VARCHAR(50) PRIMARY KEY,
    feeder_code VARCHAR(50) UNIQUE NOT NULL,
    village_id VARCHAR(50) NOT NULL,
    name VARCHAR(100) NOT NULL,
    feeder_type VARCHAR(50) NOT NULL, -- 'HOSPITAL_EMERGENCY', 'DRINKING_WATER', 'AGRICULTURAL_PUMP', 'DOMESTIC_RURAL', 'COMMERCIAL'
    demand_mw DOUBLE NOT NULL,
    criticality DOUBLE NOT NULL DEFAULT 0.5, -- Score between 0.0 and 1.0
    min_supply_mw DOUBLE NOT NULL DEFAULT 0.0,
    status VARCHAR(20) NOT NULL DEFAULT 'ONLINE', -- 'ONLINE', 'SHED', 'PARTIAL'
    is_critical BOOLEAN DEFAULT FALSE,
    priority_tier INT NOT NULL DEFAULT 3, -- 1=Critical, 2=Domestic, 3=Commercial, 4=Agricultural
    smart_meter_limiting BOOLEAN DEFAULT FALSE,
    min_on_slots INT NOT NULL DEFAULT 2,
    min_off_slots INT NOT NULL DEFAULT 1,
    max_toggles_per_day INT NOT NULL DEFAULT 4,
    irrigation_start_hour INT NULL,
    irrigation_end_hour INT NULL,
    prev_on BOOLEAN DEFAULT TRUE,
    consecutive_slots_in_state INT NOT NULL DEFAULT 2,
    toggles_used_today INT NOT NULL DEFAULT 0,
    FOREIGN KEY (village_id) REFERENCES villages(village_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS supply_readings (
    reading_id INT AUTO_INCREMENT PRIMARY KEY,
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    available_supply_mw DOUBLE NOT NULL,
    total_demand_mw DOUBLE NOT NULL,
    shortage_mw DOUBLE NOT NULL,
    drought_index DOUBLE DEFAULT 0.0, -- 0.0 (normal) to 1.0 (severe drought / El Nino)
    grid_frequency_hz DOUBLE DEFAULT 50.0,
    supply_uncertainty_mw DOUBLE DEFAULT 0.0
);

CREATE TABLE IF NOT EXISTS outage_history (
    outage_id INT AUTO_INCREMENT PRIMARY KEY,
    feeder_id VARCHAR(50) NOT NULL,
    start_time TIMESTAMP NOT NULL,
    end_time TIMESTAMP NULL,
    duration_minutes INT NOT NULL DEFAULT 0,
    reason VARCHAR(100) NOT NULL DEFAULT 'LOAD_SHEDDING',
    interruption_count INT NOT NULL DEFAULT 1,
    unserved_mwh DOUBLE NOT NULL DEFAULT 0.0,
    FOREIGN KEY (feeder_id) REFERENCES feeders(feeder_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS allocation_results (
    result_id VARCHAR(50) PRIMARY KEY,
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    available_supply_mw DOUBLE NOT NULL,
    total_demand_mw DOUBLE NOT NULL,
    shortage_mw DOUBLE NOT NULL,
    unserved_mw DOUBLE NOT NULL,
    fairness_index DOUBLE NOT NULL, -- Gini coefficient or variance of outage burden
    critical_protected_count INT NOT NULL,
    critical_at_risk_count INT NOT NULL,
    approval_status VARCHAR(30) DEFAULT 'PENDING', -- 'PENDING', 'APPROVED', 'OVERRIDDEN', 'REJECTED'
    operator_notes TEXT NULL,
    algorithm_used VARCHAR(50) DEFAULT 'OR_TOOLS_MILP'
);

CREATE TABLE IF NOT EXISTS feeder_allocations (
    id INT AUTO_INCREMENT PRIMARY KEY,
    result_id VARCHAR(50) NOT NULL,
    feeder_id VARCHAR(50) NOT NULL,
    requested_mw DOUBLE NOT NULL,
    allocated_mw DOUBLE NOT NULL,
    curtailed_mw DOUBLE NOT NULL,
    is_shed BOOLEAN DEFAULT FALSE,
    priority_score DOUBLE NOT NULL,
    fairness_penalty DOUBLE DEFAULT 0.0,
    decision_reason TEXT NOT NULL,
    FOREIGN KEY (result_id) REFERENCES allocation_results(result_id) ON DELETE CASCADE,
    FOREIGN KEY (feeder_id) REFERENCES feeders(feeder_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS audit_logs (
    log_id INT AUTO_INCREMENT PRIMARY KEY,
    result_id VARCHAR(50) NULL,
    action VARCHAR(50) NOT NULL, -- 'GENERATED', 'APPROVED', 'OVERRIDDEN', 'REJECTED', 'EXECUTED'
    operator_name VARCHAR(100) NOT NULL,
    details TEXT,
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

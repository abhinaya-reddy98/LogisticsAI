-- LogisticsAI MySQL schema (generated from the SQLAlchemy models)
-- The backend creates all of this automatically on first start; use this file only
-- if you prefer to create the tables by hand:  mysql -u root -p < database/schema.sql

CREATE DATABASE IF NOT EXISTS `logisticsai` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE `logisticsai`;

CREATE TABLE users (
  id INTEGER NOT NULL AUTO_INCREMENT, 
  email VARCHAR(255) NOT NULL, 
  full_name VARCHAR(120) NOT NULL, 
  hashed_password VARCHAR(255) NOT NULL, 
  created_at DATETIME NOT NULL, 
  PRIMARY KEY (id)
);

CREATE UNIQUE INDEX ix_users_email ON users (email);

CREATE TABLE shipments (
  id INTEGER NOT NULL AUTO_INCREMENT, 
  user_id INTEGER NOT NULL, 
  tracking_id VARCHAR(20) NOT NULL, 
  cargo_description VARCHAR(255) NOT NULL, 
  carrier VARCHAR(100) NOT NULL, 
  origin VARCHAR(150) NOT NULL, 
  destination VARCHAR(150) NOT NULL, 
  current_location VARCHAR(150) NOT NULL, 
  weight_kg FLOAT, 
  ship_date DATE NOT NULL, 
  estimated_delivery DATE NOT NULL, 
  status VARCHAR(20) NOT NULL, 
  progress_percent INTEGER NOT NULL, 
  risk_level VARCHAR(10) NOT NULL, 
  risk_source VARCHAR(10) NOT NULL, 
  created_at DATETIME NOT NULL, 
  updated_at DATETIME NOT NULL, 
  PRIMARY KEY (id), 
  FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE UNIQUE INDEX ix_shipments_tracking_id ON shipments (tracking_id);
CREATE INDEX ix_shipments_user_eta ON shipments (user_id, estimated_delivery);
CREATE INDEX ix_shipments_user_id ON shipments (user_id);
CREATE INDEX ix_shipments_user_status ON shipments (user_id, status);

CREATE TABLE ai_analyses (
  id INTEGER NOT NULL AUTO_INCREMENT, 
  shipment_id INTEGER NOT NULL, 
  source VARCHAR(20) NOT NULL, 
  model VARCHAR(60) NOT NULL, 
  risk_level VARCHAR(10) NOT NULL, 
  risk_score INTEGER NOT NULL, 
  predicted_delay_days INTEGER NOT NULL, 
  confidence VARCHAR(10) NOT NULL, 
  summary TEXT NOT NULL, 
  risk_factors JSON NOT NULL, 
  recommendations JSON NOT NULL, 
  fallback_reason VARCHAR(300), 
  created_at DATETIME NOT NULL, 
  PRIMARY KEY (id), 
  FOREIGN KEY(shipment_id) REFERENCES shipments (id) ON DELETE CASCADE
);

CREATE INDEX ix_ai_analyses_shipment_id ON ai_analyses (shipment_id);

CREATE TABLE tracking_events (
  id INTEGER NOT NULL AUTO_INCREMENT, 
  shipment_id INTEGER NOT NULL, 
  status VARCHAR(20) NOT NULL, 
  location VARCHAR(150) NOT NULL, 
  description VARCHAR(500) NOT NULL, 
  event_time DATETIME NOT NULL, 
  PRIMARY KEY (id), 
  FOREIGN KEY(shipment_id) REFERENCES shipments (id) ON DELETE CASCADE
);

CREATE INDEX ix_tracking_events_shipment_id ON tracking_events (shipment_id);

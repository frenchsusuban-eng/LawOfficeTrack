-- LawOfficeTrack: MySQL 8 schema (Physical Design)
CREATE DATABASE IF NOT EXISTS lawofficetrack CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE lawofficetrack;

CREATE TABLE role (
  role_id INT AUTO_INCREMENT PRIMARY KEY,
  role_name VARCHAR(30) NOT NULL UNIQUE,
  description VARCHAR(150)
);

CREATE TABLE user_account (
  user_id INT AUTO_INCREMENT PRIMARY KEY,
  role_id INT NOT NULL,
  full_name VARCHAR(100) NOT NULL,
  username VARCHAR(30) NOT NULL UNIQUE,
  password_hash VARCHAR(255) NOT NULL,
  is_active BOOLEAN NOT NULL DEFAULT TRUE,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (role_id) REFERENCES role(role_id)
);

CREATE TABLE client (
  client_id INT AUTO_INCREMENT PRIMARY KEY,
  client_type ENUM('Individual','Organization') NOT NULL DEFAULT 'Individual',
  last_name VARCHAR(50) NULL,
  first_name VARCHAR(50) NULL,
  middle_name VARCHAR(50) NULL,
  organization_name VARCHAR(150) NULL,
  birthday DATE NULL,
  address VARCHAR(200) NULL,
  contact_no VARCHAR(20) NULL,
  marital_status ENUM('Single','Married','Widowed','Separated') NULL,
  date_registered DATE NOT NULL DEFAULT (CURRENT_DATE),
  created_by INT NOT NULL,
  FOREIGN KEY (created_by) REFERENCES user_account(user_id),
  -- Only the name is required. An organization has no personal name or birthday.
  CONSTRAINT chk_client_type CHECK (
    (client_type = 'Individual' AND last_name IS NOT NULL AND first_name IS NOT NULL
       AND organization_name IS NULL)
    OR
    (client_type = 'Organization' AND organization_name IS NOT NULL AND last_name IS NULL
       AND first_name IS NULL AND middle_name IS NULL AND birthday IS NULL AND marital_status IS NULL)
  )
);

CREATE TABLE legal_case (
  case_id INT AUTO_INCREMENT PRIMARY KEY,
  case_number VARCHAR(20) NOT NULL UNIQUE,
  title VARCHAR(150) NOT NULL,
  case_type VARCHAR(50),
  background TEXT,
  narration_summary TEXT,
  legal_basis TEXT,
  status ENUM('Open','Ongoing','Closed','Dismissed') NOT NULL DEFAULT 'Open',
  date_opened DATE NOT NULL,
  date_closed DATE,
  court_name VARCHAR(100),
  court_case_no VARCHAR(50),
  is_confidential BOOLEAN NOT NULL DEFAULT FALSE,
  created_by INT NOT NULL,
  FOREIGN KEY (created_by) REFERENCES user_account(user_id)
);

CREATE TABLE consultation (
  consultation_id INT AUTO_INCREMENT PRIMARY KEY,
  client_id INT NOT NULL,
  case_id INT NULL,
  consultation_date DATE NOT NULL,
  concern VARCHAR(255),
  outcome ENUM('Advice only','Case opened') NOT NULL DEFAULT 'Advice only',
  created_by INT NOT NULL,
  FOREIGN KEY (client_id) REFERENCES client(client_id),
  FOREIGN KEY (case_id) REFERENCES legal_case(case_id),
  FOREIGN KEY (created_by) REFERENCES user_account(user_id)
);

CREATE TABLE case_client (
  case_id INT NOT NULL,
  client_id INT NOT NULL,
  party_role VARCHAR(30),
  PRIMARY KEY (case_id, client_id),
  FOREIGN KEY (case_id) REFERENCES legal_case(case_id),
  FOREIGN KEY (client_id) REFERENCES client(client_id)
);

CREATE TABLE appointment (
  appointment_id INT AUTO_INCREMENT PRIMARY KEY,
  client_id INT NOT NULL,
  case_id INT NULL,
  appointment_datetime DATETIME NOT NULL,
  purpose VARCHAR(150),
  status ENUM('Scheduled','Rescheduled','Cancelled','Missed','Completed') NOT NULL DEFAULT 'Scheduled',
  remarks VARCHAR(255),
  created_by INT NOT NULL,
  FOREIGN KEY (client_id) REFERENCES client(client_id),
  FOREIGN KEY (case_id) REFERENCES legal_case(case_id),
  FOREIGN KEY (created_by) REFERENCES user_account(user_id)
);

CREATE TABLE case_event (
  event_id INT AUTO_INCREMENT PRIMARY KEY,
  case_id INT NOT NULL,
  event_type ENUM('Hearing','Deadline','Other') NOT NULL,
  event_date DATE NOT NULL,
  event_time TIME NULL,
  court_order_summary TEXT,
  remind_days_before TINYINT UNSIGNED NOT NULL DEFAULT 3,
  status ENUM('Upcoming','Done','Postponed','Cancelled') NOT NULL DEFAULT 'Upcoming',
  created_by INT NOT NULL,
  FOREIGN KEY (case_id) REFERENCES legal_case(case_id),
  FOREIGN KEY (created_by) REFERENCES user_account(user_id)
);

CREATE TABLE service (
  service_id INT AUTO_INCREMENT PRIMARY KEY,
  service_name VARCHAR(60) NOT NULL UNIQUE,
  description VARCHAR(200),
  is_active BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE service_availment (
  availment_id INT AUTO_INCREMENT PRIMARY KEY,
  client_id INT NOT NULL,
  case_id INT NULL,
  service_id INT NOT NULL,
  availment_date DATE NOT NULL,
  description VARCHAR(150),
  fee_amount DECIMAL(10,2) NOT NULL CHECK (fee_amount >= 0),
  due_date DATE NULL,
  created_by INT NOT NULL,
  FOREIGN KEY (client_id) REFERENCES client(client_id),
  FOREIGN KEY (case_id) REFERENCES legal_case(case_id),
  FOREIGN KEY (service_id) REFERENCES service(service_id),
  FOREIGN KEY (created_by) REFERENCES user_account(user_id),
  CHECK (due_date IS NULL OR due_date >= availment_date)
);

CREATE TABLE payment_method (
  method_id INT AUTO_INCREMENT PRIMARY KEY,
  method_name VARCHAR(30) NOT NULL UNIQUE
);

CREATE TABLE payment (
  payment_id INT AUTO_INCREMENT PRIMARY KEY,
  availment_id INT NOT NULL,
  method_id INT NOT NULL,
  payment_date DATE NOT NULL,
  amount DECIMAL(10,2) NOT NULL CHECK (amount > 0),
  receipt_no VARCHAR(30) NOT NULL UNIQUE,
  reference_no VARCHAR(50) NULL,
  received_by INT NOT NULL,
  FOREIGN KEY (availment_id) REFERENCES service_availment(availment_id),
  FOREIGN KEY (method_id) REFERENCES payment_method(method_id),
  FOREIGN KEY (received_by) REFERENCES user_account(user_id)
);

CREATE TABLE expense_category (
  category_id INT AUTO_INCREMENT PRIMARY KEY,
  category_name VARCHAR(40) NOT NULL UNIQUE
);

CREATE TABLE expense (
  expense_id INT AUTO_INCREMENT PRIMARY KEY,
  category_id INT NOT NULL,
  expense_date DATE NOT NULL,
  description VARCHAR(150),
  amount DECIMAL(10,2) NOT NULL CHECK (amount > 0),
  receipt_ref VARCHAR(30),
  recorded_by INT NOT NULL,
  FOREIGN KEY (category_id) REFERENCES expense_category(category_id),
  FOREIGN KEY (recorded_by) REFERENCES user_account(user_id)
);

CREATE TABLE document (
  document_id INT AUTO_INCREMENT PRIMARY KEY,
  case_id INT NULL,
  availment_id INT NULL,
  title VARCHAR(150) NOT NULL,
  document_type VARCHAR(50),
  document_date DATE,
  storage_type ENUM('Physical','Digital','Both') NOT NULL DEFAULT 'Physical',
  physical_location VARCHAR(100),
  file_path VARCHAR(255),
  is_confidential BOOLEAN NOT NULL DEFAULT FALSE,
  created_by INT NOT NULL,
  FOREIGN KEY (case_id) REFERENCES legal_case(case_id),
  FOREIGN KEY (availment_id) REFERENCES service_availment(availment_id),
  FOREIGN KEY (created_by) REFERENCES user_account(user_id),
  CHECK (case_id IS NOT NULL OR availment_id IS NOT NULL)
);

CREATE TABLE audit_log (
  log_id BIGINT AUTO_INCREMENT PRIMARY KEY,
  user_id INT NOT NULL,
  action_type ENUM('LOGIN','INSERT','UPDATE','DELETE') NOT NULL,
  table_name VARCHAR(40),
  record_id INT,
  action_time DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  details VARCHAR(255),
  FOREIGN KEY (user_id) REFERENCES user_account(user_id)
);

-- Indexes for the searches the owner asked for
CREATE INDEX idx_client_name ON client (last_name, first_name);
CREATE INDEX idx_client_org ON client (organization_name);
CREATE INDEX idx_case_status ON legal_case (status);
CREATE INDEX idx_event_date ON case_event (event_date);
CREATE INDEX idx_appt_datetime ON appointment (appointment_datetime);
CREATE INDEX idx_availment_date ON service_availment (availment_date);
CREATE INDEX idx_payment_date ON payment (payment_date);
CREATE INDEX idx_expense_date ON expense (expense_date);

-- Starting data
INSERT INTO role (role_name, description) VALUES
 ('Owner','Full access'),
 ('Assistant','Basic client info, schedules, admin records, documents'),
 ('Financial','Financial records and reports only');
INSERT INTO service (service_name) VALUES
 ('Legal consultation'),('Document preparation'),('Drafting of pleadings'),
 ('Notarial service'),('Court representation');
INSERT INTO payment_method (method_name) VALUES ('Cash'),('E-wallet');
INSERT INTO expense_category (category_name) VALUES
 ('Rent'),('Electricity'),('Supplies'),('Transportation'),('Other');

-- Balance of each fee (BR16, BR17): fee minus total payments, never below 0.
-- extra_paid holds any amount paid above the fee. is_overdue flags unpaid fees past their due date.
CREATE VIEW v_fee_balance AS
SELECT sa.availment_id, sa.client_id, sa.fee_amount, sa.due_date,
       COALESCE(SUM(p.amount), 0) AS total_paid,
       GREATEST(sa.fee_amount - COALESCE(SUM(p.amount), 0), 0) AS balance,
       GREATEST(COALESCE(SUM(p.amount), 0) - sa.fee_amount, 0) AS extra_paid,
       (sa.due_date IS NOT NULL AND sa.due_date < CURDATE()
        AND sa.fee_amount > COALESCE(SUM(p.amount), 0)) AS is_overdue
FROM service_availment sa
LEFT JOIN payment p ON p.availment_id = sa.availment_id
GROUP BY sa.availment_id, sa.client_id, sa.fee_amount, sa.due_date;

-- Sample report (BR20, BR21): times availed and revenue per service
-- SELECT s.service_name, COUNT(DISTINCT sa.availment_id) AS times_availed,
--        COALESCE(SUM(p.amount), 0) AS revenue_collected
-- FROM service s
-- LEFT JOIN service_availment sa ON sa.service_id = s.service_id
-- LEFT JOIN payment p ON p.availment_id = sa.availment_id
-- GROUP BY s.service_name ORDER BY times_availed DESC;

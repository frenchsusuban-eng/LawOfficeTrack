-- FICTIONAL demo data for testing and screenshots. Never use real clients.
-- Run ONCE on a fresh database, after create_owner.py (the Owner must be user_id 1):
--   mysql -u root -p lawofficetrack < sample_data.sql
USE lawofficetrack;

INSERT INTO client (last_name, first_name, middle_name, birthday, address, contact_no, marital_status, created_by) VALUES
 ('Dela Cruz','Juan','Santos','1981-03-12','Purok 1, Libona, Bukidnon','0900-000-0001','Married',1),
 ('Reyes','Maria','Lopez','1988-07-25','Purok 3, Libona, Bukidnon','0900-000-0002','Single',1),
 ('Garcia','Pedro',NULL,'1965-01-09','Purok 5, Libona, Bukidnon','0900-000-0003','Widowed',1),
 ('Santos','Ana','Cruz','1997-11-30','Crossing, Libona, Bukidnon','0900-000-0004','Married',1);

INSERT INTO legal_case (case_number, title, case_type, background, legal_basis, status, date_opened, court_name, is_confidential, created_by) VALUES
 ('2026-001','Land boundary dispute','Civil','Demo background only.','Demo legal basis only.','Ongoing', DATE_SUB(CURDATE(), INTERVAL 30 DAY),'MCTC Libona',0,1),
 ('2026-002','Family matter','Family','Demo background only.','Demo legal basis only.','Open', DATE_SUB(CURDATE(), INTERVAL 10 DAY),NULL,1,1);

INSERT INTO case_client (case_id, client_id, party_role) VALUES (1,1,'Plaintiff'),(1,3,'Defendant'),(2,2,'Petitioner');

INSERT INTO consultation (client_id, case_id, consultation_date, concern, outcome, created_by) VALUES
 (1,1,DATE_SUB(CURDATE(), INTERVAL 31 DAY),'Boundary of a farm lot','Case opened',1),
 (4,NULL,DATE_SUB(CURDATE(), INTERVAL 3 DAY),'Asked about requirements for an affidavit','Advice only',1);

INSERT INTO case_event (case_id, event_type, event_date, event_time, court_order_summary, remind_days_before, status, created_by) VALUES
 (1,'Hearing',DATE_ADD(CURDATE(), INTERVAL 2 DAY),'09:00:00',NULL,3,'Upcoming',1),
 (1,'Deadline',DATE_ADD(CURDATE(), INTERVAL 20 DAY),NULL,NULL,3,'Upcoming',1);

INSERT INTO appointment (client_id, case_id, appointment_datetime, purpose, status, created_by) VALUES
 (2,2,TIMESTAMP(CURDATE(),'14:00:00'),'Follow-up','Scheduled',1),
 (4,NULL,TIMESTAMP(DATE_ADD(CURDATE(), INTERVAL 1 DAY),'15:00:00'),'Notarize an affidavit','Scheduled',1);

-- service ids: 1 consultation, 2 document prep, 3 pleadings, 4 notarial, 5 court representation
INSERT INTO service_availment (client_id, case_id, service_id, availment_date, description, fee_amount, due_date, created_by) VALUES
 (1,1,5,DATE_SUB(CURDATE(), INTERVAL 30 DAY),'Court representation',5000.00,DATE_SUB(CURDATE(), INTERVAL 5 DAY),1),
 (4,NULL,4,DATE_SUB(CURDATE(), INTERVAL 3 DAY),'Affidavit',150.00,NULL,1),
 (2,2,2,DATE_SUB(CURDATE(), INTERVAL 10 DAY),'Petition draft',1500.00,DATE_ADD(CURDATE(), INTERVAL 14 DAY),1),
 (3,NULL,4,DATE_SUB(CURDATE(), INTERVAL 20 DAY),'Deed of sale',500.00,NULL,1);

-- payment method ids: 1 cash, 2 e-wallet
INSERT INTO payment (availment_id, method_id, payment_date, amount, receipt_no, reference_no, received_by) VALUES
 (1,1,DATE_SUB(CURDATE(), INTERVAL 30 DAY),2000.00,'R-0001',NULL,1),
 (2,2,DATE_SUB(CURDATE(), INTERVAL 3 DAY),150.00,'R-0002','EW-DEMO-1',1),
 (3,1,DATE_SUB(CURDATE(), INTERVAL 10 DAY),500.00,'R-0003',NULL,1),
 (4,1,DATE_SUB(CURDATE(), INTERVAL 20 DAY),600.00,'R-0004',NULL,1);

-- expense category ids: 1 rent, 2 electricity, 3 supplies, 4 transportation, 5 other
INSERT INTO expense (category_id, expense_date, description, amount, receipt_ref, recorded_by) VALUES
 (1,DATE_SUB(CURDATE(), INTERVAL 15 DAY),'Office rent',3000.00,'OR-101',1),
 (2,DATE_SUB(CURDATE(), INTERVAL 12 DAY),'Electricity bill',850.00,'OR-102',1),
 (3,DATE_SUB(CURDATE(), INTERVAL 5 DAY),'Bond paper and ink',620.00,'OR-103',1);

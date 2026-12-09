-- PostgreSQL 15+. Schma initial de dveloppement seulement; aucune donne relle.
BEGIN;
CREATE EXTENSION IF NOT EXISTS pgcrypto;
CREATE TYPE visit_status AS ENUM ('open','in_progress','completed','cancelled');
CREATE TYPE lab_status AS ENUM ('ordered','collected','in_progress','resulted','verified','cancelled');
CREATE TYPE invoice_status AS ENUM ('draft','issued','partially_paid','paid','void');
CREATE TABLE app_users (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), username text NOT NULL UNIQUE,
 display_name text NOT NULL, password_hash text NOT NULL,
 active boolean NOT NULL DEFAULT true, created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE roles (id uuid PRIMARY KEY DEFAULT gen_random_uuid(), code text NOT NULL UNIQUE, name text NOT NULL);
CREATE TABLE user_roles (
 user_id uuid NOT NULL REFERENCES app_users(id), role_id uuid NOT NULL REFERENCES roles(id),
 granted_at timestamptz NOT NULL DEFAULT now(), granted_by uuid REFERENCES app_users(id), PRIMARY KEY(user_id,role_id)
);
INSERT INTO roles(code,name) VALUES ('reception','Accueil'),('cashier','Caisse'),('clinician','Mdecin'),('lab_technician','Laboratoire'),('lab_verifier','Validation laboratoire'),('clinic_admin','Administration'),('auditor','Audit');
CREATE TABLE patients (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), given_name text NOT NULL, middle_name text,
 family_name text NOT NULL, date_of_birth date, sex_at_birth text, phone text, email text, address text,
 emergency_contact_name text, emergency_contact_phone text, preferred_language text,
 created_at timestamptz NOT NULL DEFAULT now(), created_by uuid NOT NULL REFERENCES app_users(id),
 updated_at timestamptz NOT NULL DEFAULT now(), updated_by uuid NOT NULL REFERENCES app_users(id), archived_at timestamptz
);
CREATE TABLE patient_identifiers (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), patient_id uuid NOT NULL REFERENCES patients(id),
 type text NOT NULL DEFAULT 'clinic_mrn', value text NOT NULL, assigning_facility text NOT NULL DEFAULT 'clinic',
 is_primary boolean NOT NULL DEFAULT false, issued_at timestamptz NOT NULL DEFAULT now(), retired_at timestamptz,
 issued_by uuid NOT NULL REFERENCES app_users(id), UNIQUE(assigning_facility,type,value)
);
CREATE UNIQUE INDEX one_active_primary_id ON patient_identifiers(patient_id) WHERE is_primary AND retired_at IS NULL;
CREATE INDEX identifier_lookup ON patient_identifiers(value) WHERE retired_at IS NULL;
-- Les numros lisibles sont allous par transaction; ne pas driver leur unicit des initiales.
CREATE SEQUENCE clinic_patient_number_seq START 1;
CREATE TABLE encounters (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), patient_id uuid NOT NULL REFERENCES patients(id),
 encounter_number bigint GENERATED ALWAYS AS IDENTITY UNIQUE, status visit_status NOT NULL DEFAULT 'open',
 visit_type text NOT NULL DEFAULT 'outpatient', reason text, arrived_at timestamptz NOT NULL DEFAULT now(),
 closed_at timestamptz, created_by uuid NOT NULL REFERENCES app_users(id), closed_by uuid REFERENCES app_users(id),
 created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX encounter_history ON encounters(patient_id,arrived_at DESC);
CREATE TABLE clinical_notes (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), encounter_id uuid NOT NULL REFERENCES encounters(id),
 author_id uuid NOT NULL REFERENCES app_users(id), note_type text NOT NULL DEFAULT 'consultation', body text NOT NULL,
 signed_at timestamptz, signed_by uuid REFERENCES app_users(id), created_at timestamptz NOT NULL DEFAULT now(),
 amended_from uuid REFERENCES clinical_notes(id), amendment_reason text
);
CREATE TABLE diagnoses (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), encounter_id uuid NOT NULL REFERENCES encounters(id),
 code_system text, code text, label text NOT NULL, is_primary boolean NOT NULL DEFAULT false,
 recorded_by uuid NOT NULL REFERENCES app_users(id), recorded_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE medication_catalog (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), local_code text UNIQUE, name text NOT NULL,
 strength text, form text, active boolean NOT NULL DEFAULT true
);
CREATE TABLE prescriptions (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), encounter_id uuid NOT NULL REFERENCES encounters(id),
 prescriber_id uuid NOT NULL REFERENCES app_users(id), status text NOT NULL DEFAULT 'active',
 prescribed_at timestamptz NOT NULL DEFAULT now(), cancelled_at timestamptz, cancellation_reason text
);
CREATE TABLE prescription_items (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), prescription_id uuid NOT NULL REFERENCES prescriptions(id),
 medication_id uuid REFERENCES medication_catalog(id), medication_name_snapshot text NOT NULL,
 dose text NOT NULL, route text, frequency text, duration text, quantity text, instructions text
);
CREATE TABLE lab_tests (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), local_code text NOT NULL UNIQUE, name text NOT NULL,
 specimen_type text, unit text, reference_range text, active boolean NOT NULL DEFAULT true
);
CREATE TABLE lab_orders (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), encounter_id uuid NOT NULL REFERENCES encounters(id),
 ordered_by uuid NOT NULL REFERENCES app_users(id), status lab_status NOT NULL DEFAULT 'ordered',
 priority text NOT NULL DEFAULT 'routine', ordered_at timestamptz NOT NULL DEFAULT now(),
 collected_at timestamptz, collected_by uuid REFERENCES app_users(id), clinical_question text
);
CREATE INDEX lab_worklist ON lab_orders(status,ordered_at);
CREATE TABLE lab_results (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), lab_order_id uuid NOT NULL REFERENCES lab_orders(id),
 lab_test_id uuid NOT NULL REFERENCES lab_tests(id), value text, unit text, reference_range_snapshot text,
 abnormal_flag text, result_comment text, performed_by uuid REFERENCES app_users(id), performed_at timestamptz,
 verified_by uuid REFERENCES app_users(id), verified_at timestamptz, amended_from uuid REFERENCES lab_results(id),
 amendment_reason text
);
CREATE TABLE invoices (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), encounter_id uuid NOT NULL REFERENCES encounters(id),
 invoice_number bigint GENERATED ALWAYS AS IDENTITY UNIQUE, currency char(3) NOT NULL,
 status invoice_status NOT NULL DEFAULT 'draft', issued_at timestamptz,
 issued_by uuid REFERENCES app_users(id), created_at timestamptz NOT NULL DEFAULT now(),
 created_by uuid NOT NULL REFERENCES app_users(id), voided_at timestamptz, void_reason text
);
CREATE TABLE invoice_lines (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), invoice_id uuid NOT NULL REFERENCES invoices(id),
 service_code text, description text NOT NULL, quantity numeric(12,2) NOT NULL CHECK(quantity>0),
 unit_amount_minor bigint NOT NULL CHECK(unit_amount_minor>=0)
);
CREATE TABLE payments (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), invoice_id uuid NOT NULL REFERENCES invoices(id),
 amount_minor bigint NOT NULL CHECK(amount_minor>0), currency char(3) NOT NULL,
 method text NOT NULL, receipt_number text UNIQUE, status text NOT NULL DEFAULT 'received',
 received_at timestamptz NOT NULL DEFAULT now(), received_by uuid NOT NULL REFERENCES app_users(id),
 reversed_at timestamptz, reversed_by uuid REFERENCES app_users(id), reversal_reason text
);
CREATE TABLE patient_documents (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), patient_id uuid NOT NULL REFERENCES patients(id),
 encounter_id uuid REFERENCES encounters(id), document_type text NOT NULL, storage_key text NOT NULL UNIQUE,
 original_filename text, mime_type text, checksum_sha256 text, uploaded_by uuid NOT NULL REFERENCES app_users(id),
 uploaded_at timestamptz NOT NULL DEFAULT now(), supersedes_id uuid REFERENCES patient_documents(id)
);
CREATE TABLE audit_events (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), actor_id uuid REFERENCES app_users(id),
 patient_id uuid REFERENCES patients(id), encounter_id uuid REFERENCES encounters(id), action text NOT NULL,
 entity_type text NOT NULL, entity_id uuid, occurred_at timestamptz NOT NULL DEFAULT now(),
 request_id text, reason text, details jsonb NOT NULL DEFAULT '{}'::jsonb
);
CREATE INDEX patient_audit_history ON audit_events(patient_id,occurred_at DESC);
COMMIT;

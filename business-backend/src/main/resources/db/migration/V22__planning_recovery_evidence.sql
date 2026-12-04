ALTER TABLE trip_tasks ADD COLUMN recovery_json JSONB NOT NULL DEFAULT '{}'::jsonb;
ALTER TABLE user_feedback ADD COLUMN planning_evidence JSONB NOT NULL DEFAULT '{}'::jsonb;

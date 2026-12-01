-- Initial relational schema sketch. Apply only after choosing the production DB.
CREATE TABLE users (
  id TEXT PRIMARY KEY,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  settings JSONB NOT NULL DEFAULT '{}'::jsonb
);

CREATE TABLE concepts (
  id TEXT PRIMARY KEY,
  subject_id TEXT NOT NULL,
  title TEXT NOT NULL,
  level TEXT,
  source_id TEXT,
  review_status TEXT NOT NULL DEFAULT 'draft'
    CHECK (review_status IN ('draft', 'reviewed', 'stale'))
);

CREATE TABLE concept_edges (
  concept_id TEXT NOT NULL REFERENCES concepts(id),
  prerequisite_id TEXT NOT NULL REFERENCES concepts(id),
  weight DOUBLE PRECISION NOT NULL DEFAULT 1.0 CHECK (weight >= 0 AND weight <= 1),
  PRIMARY KEY (concept_id, prerequisite_id),
  CHECK (concept_id <> prerequisite_id)
);

CREATE TABLE questions (
  id TEXT PRIMARY KEY,
  subject_id TEXT NOT NULL,
  prompt TEXT NOT NULL,
  question_type TEXT NOT NULL DEFAULT 'single_choice',
  options JSONB NOT NULL DEFAULT '[]'::jsonb,
  answer_key JSONB,
  explanation TEXT,
  source_id TEXT,
  reviewed_at TIMESTAMPTZ,
  irt_a DOUBLE PRECISION,
  irt_b DOUBLE PRECISION,
  irt_calibration_version TEXT
);

CREATE TABLE question_concepts (
  question_id TEXT NOT NULL REFERENCES questions(id) ON DELETE CASCADE,
  concept_id TEXT NOT NULL REFERENCES concepts(id),
  weight DOUBLE PRECISION NOT NULL DEFAULT 1.0 CHECK (weight >= 0 AND weight <= 1),
  PRIMARY KEY (question_id, concept_id)
);

CREATE TABLE attempts (
  id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  question_id TEXT NOT NULL REFERENCES questions(id),
  concept_id TEXT NOT NULL REFERENCES concepts(id),
  submitted_answer JSONB,
  is_correct BOOLEAN NOT NULL,
  response_seconds INTEGER CHECK (response_seconds >= 0),
  hint_count INTEGER NOT NULL DEFAULT 0 CHECK (hint_count >= 0),
  error_type TEXT,
  classifier_confidence DOUBLE PRECISION CHECK (classifier_confidence BETWEEN 0 AND 1),
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX attempts_user_time_idx ON attempts(user_id, created_at DESC);
CREATE INDEX attempts_concept_idx ON attempts(user_id, concept_id, created_at DESC);

CREATE TABLE mastery_states (
  user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  concept_id TEXT NOT NULL REFERENCES concepts(id),
  p_known DOUBLE PRECISION NOT NULL CHECK (p_known BETWEEN 0 AND 1),
  model_version TEXT NOT NULL,
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  PRIMARY KEY (user_id, concept_id)
);

CREATE TABLE content_sources (
  id TEXT PRIMARY KEY,
  title TEXT NOT NULL,
  url_or_path TEXT,
  year TEXT,
  rights_note TEXT,
  verified_by TEXT,
  verified_at TIMESTAMPTZ
);

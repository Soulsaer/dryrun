CREATE TABLE IF NOT EXISTS lesson (
 id uuid PRIMARY KEY, title text NOT NULL, pages jsonb NOT NULL, confirmed boolean DEFAULT false
);
CREATE TABLE IF NOT EXISTS lesson_version (
 id uuid PRIMARY KEY, lesson_id uuid REFERENCES lesson, pages jsonb NOT NULL
);
CREATE TABLE IF NOT EXISTS chunk (
 id text PRIMARY KEY, version_id uuid REFERENCES lesson_version, body jsonb NOT NULL
);
CREATE TABLE IF NOT EXISTS quiz (
 id uuid PRIMARY KEY, version_id uuid REFERENCES lesson_version, previous uuid REFERENCES quiz
);
CREATE TABLE IF NOT EXISTS question (
 quiz_id uuid REFERENCES quiz, position int, prompt text NOT NULL, key text NOT NULL,
 PRIMARY KEY (quiz_id, position)
);
CREATE TABLE IF NOT EXISTS persona (
 name text PRIMARY KEY, instructions text NOT NULL, depth int NOT NULL
);
CREATE TABLE IF NOT EXISTS test_run (
 id uuid PRIMARY KEY, quiz_id uuid REFERENCES quiz, config jsonb, total int NOT NULL,
 status text NOT NULL DEFAULT 'running', started timestamptz DEFAULT now(), finished timestamptz,
 error text
);
CREATE TABLE IF NOT EXISTS answer (
 run_id uuid REFERENCES test_run, position int, persona text REFERENCES persona, attempt int,
 result jsonb NOT NULL, PRIMARY KEY(run_id,position,persona,attempt)
);
CREATE TABLE IF NOT EXISTS llm_call (
 run_id uuid REFERENCES test_run, purpose text, latency_ms int, input_tokens int, output_tokens int,
 cost_usd numeric
);
CREATE TABLE IF NOT EXISTS finding (
 run_id uuid REFERENCES test_run, position int, body jsonb, PRIMARY KEY(run_id,position)
);

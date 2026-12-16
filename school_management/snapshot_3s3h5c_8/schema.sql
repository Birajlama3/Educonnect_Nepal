
PRAGMA foreign_keys = ON;
PRAGMA user_version = 1;
CREATE TABLE users (
 user_id INTEGER PRIMARY KEY,
 username TEXT NOT NULL UNIQUE COLLATE NOCASE,
 role TEXT NOT NULL CHECK(role IN ('admin','teacher','student')),
 password_hash TEXT NOT NULL CHECK(length(password_hash)>0),
 active INTEGER NOT NULL DEFAULT 0 CHECK(active IN (0,1)),
 UNIQUE(user_id,role)
);
CREATE TABLE batches (
 batch_year INTEGER PRIMARY KEY CHECK(batch_year BETWEEN 1900 AND 2200),
 curriculum TEXT NOT NULL, cohort TEXT NOT NULL CHECK(cohort IN ('history','current'))
);
CREATE TABLE students (
 student_id TEXT PRIMARY KEY NOT NULL, batch_year INTEGER NOT NULL REFERENCES batches,
 user_id INTEGER UNIQUE, user_role TEXT NOT NULL DEFAULT 'student' CHECK(user_role='student'),
 FOREIGN KEY(user_id,user_role) REFERENCES users(user_id,role)
);
CREATE TABLE subjects (
 subject_code TEXT PRIMARY KEY NOT NULL, subject_name TEXT NOT NULL,
 semester INTEGER NOT NULL CHECK(semester BETWEEN 1 AND 8),
 credits REAL CHECK(credits>0), UNIQUE(subject_code,semester)
);
CREATE TABLE teacher_subjects (
 teacher_id INTEGER NOT NULL, teacher_role TEXT NOT NULL DEFAULT 'teacher' CHECK(teacher_role='teacher'),
 batch_year INTEGER NOT NULL REFERENCES batches, subject_code TEXT NOT NULL REFERENCES subjects,
 PRIMARY KEY(teacher_id,batch_year,subject_code),
 FOREIGN KEY(teacher_id,teacher_role) REFERENCES users(user_id,role)
);
CREATE TABLE marks (
 student_id TEXT NOT NULL REFERENCES students, subject_code TEXT NOT NULL REFERENCES subjects,
 attempt TEXT NOT NULL CHECK(attempt IN ('Regular','Back')),
 attempt_no INTEGER NOT NULL DEFAULT 1 CHECK(attempt_no>=1 AND (attempt='Back' OR attempt_no=1)),
 pre_marks REAL, pre_full REAL NOT NULL CHECK(pre_full>0), pre_status TEXT NOT NULL,
 final_marks REAL, final_full REAL NOT NULL CHECK(final_full>0), final_status TEXT NOT NULL,
 attendance_pct REAL CHECK(attendance_pct BETWEEN 0 AND 100),
 assignment_out_of_10 REAL CHECK(assignment_out_of_10 BETWEEN 0 AND 10),
 practical_out_of_20 REAL CHECK(practical_out_of_20 BETWEEN 0 AND 20),
 PRIMARY KEY(student_id,subject_code,attempt,attempt_no),
 CHECK((pre_status='Present' AND pre_marks IS NOT NULL AND pre_marks BETWEEN 0 AND pre_full)
    OR (pre_status IN ('Absent','Pending') AND pre_marks IS NULL)),
 CHECK((final_status='Present' AND final_marks IS NOT NULL AND final_marks BETWEEN 0 AND final_full)
    OR (final_status IN ('Absent','Pending') AND final_marks IS NULL))
);
CREATE INDEX marks_by_subject ON marks(subject_code,student_id);
CREATE TABLE model_runs (
 run_id INTEGER PRIMARY KEY, imported_utc TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 algorithm TEXT NOT NULL, source_kind TEXT NOT NULL, history_sha256 TEXT NOT NULL,
 current_sha256 TEXT NOT NULL, model_json TEXT NOT NULL, test_mae_pp REAL CHECK(test_mae_pp>=0)
);
CREATE TABLE predictions (
 run_id INTEGER NOT NULL REFERENCES model_runs, student_id TEXT NOT NULL REFERENCES students,
 subject_code TEXT NOT NULL, semester INTEGER NOT NULL DEFAULT 8 CHECK(semester=8),
 pre_pct REAL NOT NULL CHECK(pre_pct BETWEEN 0 AND 100),
 final_pct REAL NOT NULL CHECK(final_pct BETWEEN 0 AND 100),
 PRIMARY KEY(run_id,student_id,subject_code),
 FOREIGN KEY(subject_code,semester) REFERENCES subjects(subject_code,semester)
);
CREATE VIEW student_predictions AS
 SELECT s.batch_year, p.student_id, p.subject_code, b.subject_name, p.pre_pct, p.final_pct, p.run_id
 FROM predictions p JOIN students s USING(student_id) JOIN subjects b USING(subject_code);

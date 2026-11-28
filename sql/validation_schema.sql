CREATE SCHEMA nir_validation_university;

CREATE TABLE nir_validation_university.students (
    student_id INTEGER GENERATED ALWAYS AS IDENTITY
        PRIMARY KEY,

    full_name VARCHAR(100) NOT NULL,

    email VARCHAR(150) UNIQUE,

    group_name VARCHAR(20) NOT NULL
);


CREATE TABLE nir_validation_university.courses (
    course_id INTEGER GENERATED ALWAYS AS IDENTITY
        PRIMARY KEY,

    course_name VARCHAR(100) NOT NULL,

    hours INTEGER NOT NULL,

    CONSTRAINT chk_course_hours
        CHECK (hours > 0)
);


CREATE TABLE nir_validation_university.enrollments (
    enrollment_id INTEGER GENERATED ALWAYS AS IDENTITY
        PRIMARY KEY,

    student_id INTEGER NOT NULL,

    course_id INTEGER NOT NULL,

    grade INTEGER,

    CONSTRAINT fk_enrollment_student
        FOREIGN KEY (student_id)
        REFERENCES nir_validation_university.students(
            student_id
        ),

    CONSTRAINT fk_enrollment_course
        FOREIGN KEY (course_id)
        REFERENCES nir_validation_university.courses(
            course_id
        ),

    CONSTRAINT chk_grade
        CHECK (grade BETWEEN 2 AND 5)
);


INSERT INTO nir_validation_university.students
    (full_name, email, group_name)
SELECT
    'Student ' || number,
    'student' || number || '@example.com',
    'Group ' || ((number - 1) % 3 + 1)
FROM generate_series(1, 30) AS number;


INSERT INTO nir_validation_university.courses
    (course_name, hours)
VALUES
    ('Databases', 72),
    ('Programming', 108),
    ('Mathematics', 90),
    ('Computer Networks', 72),
    ('Machine Learning', 108);


INSERT INTO nir_validation_university.enrollments
    (student_id, course_id, grade)
SELECT
    student_id,
    course_id,
    2 + ((student_id + course_id) % 4)
FROM nir_validation_university.students
CROSS JOIN nir_validation_university.courses;


CREATE INDEX idx_enrollments_student
ON nir_validation_university.enrollments(student_id);


CREATE INDEX idx_enrollments_course
ON nir_validation_university.enrollments(course_id);


CREATE VIEW nir_validation_university.student_results AS
SELECT
    s.student_id,
    s.full_name,
    s.group_name,
    c.course_name,
    e.grade
FROM nir_validation_university.students AS s
JOIN nir_validation_university.enrollments AS e
    ON s.student_id = e.student_id
JOIN nir_validation_university.courses AS c
    ON c.course_id = e.course_id;


CREATE VIEW nir_validation_university.student_summary AS
SELECT
    student_id,
    full_name,
    COUNT(*) AS course_count,
    AVG(grade) AS average_grade
FROM nir_validation_university.student_results
GROUP BY student_id, full_name;
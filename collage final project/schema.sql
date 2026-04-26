-- Ensure you are using the correct database
USE quiz_app;

-- Drop tables if they already exist to ensure a clean slate
-- Order matters: Drop tables with foreign keys first
DROP TABLE IF EXISTS quiz_attempts;
DROP TABLE IF EXISTS questions;
DROP TABLE IF EXISTS quizzes;
DROP TABLE IF EXISTS users;
DROP TABLE IF EXISTS admins;

-- Table for Administrators
-- Stores admin login credentials. Passwords should always be stored as hashes, not plain text.
CREATE TABLE admins (
    admin_id INT PRIMARY KEY AUTO_INCREMENT,
    email VARCHAR(255) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL, -- Stores the hashed password
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- Insert a dummy admin for testing login
-- Email: admin@test.com
-- Password: password123 (hashed using bcrypt)
-- You can generate a new hash using werkzeug.security.generate_password_hash('password123')
INSERT INTO admins (email, password_hash)
VALUES ('admin@gmail.com', '42f749ade7f9e195bf475f37a44cafcb');

-- Table for Users
-- Stores user registration details. Passwords should always be stored as hashes.
CREATE TABLE users (
    user_id INT PRIMARY KEY AUTO_INCREMENT,
    username VARCHAR(100) NOT NULL,
    email VARCHAR(255) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL, -- Stores the hashed password
    registration_date DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- Table for Quizzes
-- Stores general information about each quiz created by an admin.
-- Added time_limit_per_question column
CREATE TABLE quizzes (
    quiz_id INT PRIMARY KEY AUTO_INCREMENT,
    admin_id INT NOT NULL,
    quiz_name VARCHAR(255) NOT NULL,
    description TEXT,
    time_limit_per_question INT DEFAULT 60, -- New: Time limit in seconds per question
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (admin_id) REFERENCES admins(admin_id) ON DELETE CASCADE
);

-- Table for Questions
-- Stores individual questions, their options, correct answer, hint, and associated video filename.
CREATE TABLE questions (
    question_id INT PRIMARY KEY AUTO_INCREMENT,
    quiz_id INT NOT NULL,
    question_text TEXT NOT NULL,
    option_a VARCHAR(255) NOT NULL,
    option_b VARCHAR(255) NOT NULL,
    option_c VARCHAR(255) NOT NULL,
    option_d VARCHAR(255) NOT NULL,
    correct_option CHAR(1) NOT NULL CHECK (correct_option IN ('A', 'B', 'C', 'D')),
    hint TEXT,
    video_filename VARCHAR(255), -- Stores the filename of an associated video (e.g., 'intro_video.mp4')
    FOREIGN KEY (quiz_id) REFERENCES quizzes(quiz_id) ON DELETE CASCADE
);

-- Table for Quiz Attempts
-- Records each time a user attempts a quiz, storing their score, attempt date,
-- and the number of hints and 50/50 lifelines used in that specific attempt.
CREATE TABLE quiz_attempts (
    attempt_id INT PRIMARY KEY AUTO_INCREMENT,
    user_id INT NOT NULL,
    quiz_id INT NOT NULL,
    score DECIMAL(5,2) NOT NULL, -- Changed to DECIMAL to store fractional scores (e.g., 0.75, 0.50)
    hints_used INT DEFAULT 0,    -- New: Number of hints used in this attempt
    fifty_fifty_used INT DEFAULT 0, -- New: Number of 50/50 lifelines used in this attempt
    attempt_date DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
    FOREIGN KEY (quiz_id) REFERENCES quizzes(quiz_id) ON DELETE CASCADE
);


-- Table for User Feedback
CREATE TABLE feedback (
    feedback_id INT PRIMARY KEY AUTO_INCREMENT,
    user_id INT, -- Optional: Link to a user if they are logged in
    name VARCHAR(255),
    email VARCHAR(255),
    role VARCHAR(50),
    overall_experience VARCHAR(50),
    ease_of_use VARCHAR(50),
    content_relevance VARCHAR(50),
    platform_smoothness VARCHAR(50),
    most_useful_features JSON, -- Store as JSON for multiple selections
    features_to_add TEXT,
    ui_design_rating VARCHAR(50),
    accessibility VARCHAR(50),
    recommend_platform VARCHAR(50),
    submitted_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE SET NULL -- If user is deleted, set user_id to NULL
);
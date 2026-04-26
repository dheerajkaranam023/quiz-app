from flask import Flask, render_template, request, redirect, url_for, flash, session, send_from_directory, jsonify
from flask_mysqldb import MySQL
import hashlib # For MD5 hashing
from functools import wraps
import os
from werkzeug.utils import secure_filename
import json
import random
from datetime import datetime


app = Flask(__name__)

# --- Database Configuration ---
app.config['MYSQL_HOST'] = 'localhost'
app.config['MYSQL_USER'] = 'root'
app.config['MYSQL_PASSWORD'] = ''
app.config['MYSQL_DB'] = 'quiz_app'
app.config['MYSQL_CURSORCLASS'] = 'DictCursor'

# Secret key for session management
app.config['SECRET_KEY'] = 'your_very_strong_and_unique_secret_key' # CHANGE THIS!

# --- File Upload Configuration ---
BASE_DIR = os.path.abspath(os.path.dirname(__file__))
UPLOAD_FOLDER = os.path.join(BASE_DIR, 'uploads')

if not os.path.exists(UPLOAD_FOLDER):
    try:
        os.makedirs(UPLOAD_FOLDER)
        print(f"Created upload directory: {UPLOAD_FOLDER}")
    except OSError as e:
        print(f"Error creating upload directory {UPLOAD_FOLDER}: {e}")

ALLOWED_EXTENSIONS = {'mp4', 'avi', 'mov', 'mkv', 'webm', 'ogg'}

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
mysql = MySQL(app)

def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# --- MD5 Hashing Helper Function ---
def md5_hash(text):
    return hashlib.md5(text.encode('utf-8')).hexdigest()

# --- Decorators for access control ---
def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'admin_id' not in session:
            flash('Admin access required. Please log in.', 'danger')
            return redirect(url_for('admin_login'))
        return f(*args, **kwargs)
    return decorated_function

def user_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('User access required. Please log in.', 'danger')
            return redirect(url_for('user_login'))
        return f(*args, **kwargs)
    return decorated_function

# --- Main and Welcome Routes ---
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/welcome')
def welcome():
    return render_template('base.html')

# --- Authentication Routes ---
@app.route('/admin_login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        email = request.form['email']
        password_candidate = request.form['password']
        cur = mysql.connection.cursor()
        result = cur.execute("SELECT * FROM admins WHERE email = %s", [email])
        if result > 0:
            admin = cur.fetchone()
            if md5_hash(password_candidate) == admin['password_hash']:
                session['admin_id'] = admin['admin_id']
                session['admin_email'] = admin['email']
                flash('Login successful!', 'success')
                return redirect(url_for('admin_dashboard'))
            else:
                flash('Invalid password.', 'danger')
        else:
            flash('Admin email not found.', 'danger')
        cur.close()
    return render_template('admin_login.html')

@app.route('/user_register', methods=['GET', 'POST'])
def user_register():
    if request.method == 'POST':
        username = request.form['username']
        email = request.form['email']
        password = request.form['password']
        confirm_password = request.form['confirm_password']

        if password != confirm_password:
            flash('Passwords do not match.', 'danger')
            return render_template('user_register.html')

        password_hash = md5_hash(password)
        
        try:
            cur = mysql.connection.cursor()
            cur.execute("INSERT INTO users (username, email, password_hash) VALUES (%s, %s, %s)",
                        (username, email, password_hash))
            mysql.connection.commit()
            cur.close()
            flash('Registration successful! Please login.', 'success')
            return redirect(url_for('user_login'))
        except Exception as e:
            if '1062' in str(e) and 'email' in str(e).lower():
                flash('Email address already registered.', 'danger')
            else:
                flash(f'An error occurred: {str(e)}', 'danger')
            return render_template('user_register.html')

    return render_template('user_register.html')

@app.route('/user_login', methods=['GET', 'POST'])
def user_login():
    if request.method == 'POST':
        email = request.form['email']
        password_candidate = request.form['password']
        cur = mysql.connection.cursor()
        result = cur.execute("SELECT * FROM users WHERE email = %s", [email])
        if result > 0:
            user = cur.fetchone()
            if md5_hash(password_candidate) == user['password_hash']:
                session['user_id'] = user['user_id']
                session['username'] = user['username']
                flash('Login successful!', 'success')
                return redirect(url_for('user_dashboard'))
            else:
                flash('Invalid password.', 'danger')
        else:
            flash('User email not found.', 'danger')
        cur.close()
    return render_template('user_login.html')

@app.route('/logout')
def logout():
    session.pop('admin_id', None)
    session.pop('admin_email', None)
    session.pop('user_id', None)
    session.pop('username', None)
    flash('You have been logged out.', 'success')
    return redirect(url_for('index'))

# --- Admin Dashboard Routes ---
@app.route('/admindashboard')
@admin_required
def admin_dashboard():
    admin_id = session['admin_id']
    cur = mysql.connection.cursor()
    cur.execute("""
        SELECT q.quiz_id, q.quiz_name, q.description, q.created_at, q.time_limit_per_question, COUNT(qa.attempt_id) as attempt_count
        FROM quizzes q
        LEFT JOIN quiz_attempts qa ON q.quiz_id = qa.quiz_id
        WHERE q.admin_id = %s
        GROUP BY q.quiz_id, q.quiz_name, q.description, q.created_at, q.time_limit_per_question
        ORDER BY q.created_at DESC
    """, (admin_id,))
    quizzes = cur.fetchall()
    cur.close()
    return render_template('admindashboard.html', quizzes=quizzes)

@app.route('/create_quiz', methods=['GET', 'POST'])
@admin_required
def create_quiz():
    if request.method == 'POST':
        quiz_name = request.form['quiz_name']
        description = request.form.get('description', '')
        time_limit_per_question = request.form.get('time_limit_per_question', type=int)
        admin_id = session['admin_id']
        
        if time_limit_per_question is None or time_limit_per_question <= 0:
            flash('Time limit per question must be a positive number.', 'danger')
            return render_template('create_quiz.html')

        cur = mysql.connection.cursor()
        cur.execute("INSERT INTO quizzes (admin_id, quiz_name, description, time_limit_per_question) VALUES (%s, %s, %s, %s)",
                    (admin_id, quiz_name, description, time_limit_per_question))
        mysql.connection.commit()
        cur.close()
        flash('Quiz created successfully!', 'success')
        return redirect(url_for('admin_dashboard'))
    return render_template('create_quiz.html')

@app.route('/add_question/<int:quiz_id>', methods=['GET', 'POST'])
@admin_required
def add_question(quiz_id):
    cur = mysql.connection.cursor()
    cur.execute("SELECT * FROM quizzes WHERE quiz_id = %s AND admin_id = %s", (quiz_id, session['admin_id']))
    quiz = cur.fetchone()
    if not quiz:
        flash('Quiz not found or you do not have permission to edit it.', 'danger')
        return redirect(url_for('admin_dashboard'))

    if request.method == 'POST':
        question_text = request.form['question_text']
        option_a = request.form['option_a']
        option_b = request.form['option_b']
        option_c = request.form['option_c']
        option_d = request.form['option_d']
        correct_option = request.form['correct_option']
        hint = request.form.get('hint', '')
        
        video_filename = None

        if 'video_file' in request.files:
            video_file = request.files['video_file']
            if video_file.filename != '' and allowed_file(video_file.filename):
                filename = secure_filename(video_file.filename)
                os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
                video_file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
                video_filename = filename
            elif video_file.filename != '' and not allowed_file(video_file.filename):
                flash('Invalid video file type. Please upload a supported video format (e.g., .mp4).', 'warning')
                cur.execute("SELECT * FROM questions WHERE quiz_id = %s ORDER BY question_id DESC", (quiz_id,))
                questions = cur.fetchall()
                cur.close()
                return render_template('add_question.html', quiz=quiz, questions=questions)


        cur.execute("""
            INSERT INTO questions (quiz_id, question_text, option_a, option_b, option_c, option_d, correct_option, hint, video_filename)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        """, (quiz_id, question_text, option_a, option_b, option_c, option_d, correct_option, hint, video_filename))
        mysql.connection.commit()
        flash('Question added successfully!', 'success')
        return redirect(url_for('add_question', quiz_id=quiz_id))

    cur.execute("SELECT * FROM questions WHERE quiz_id = %s ORDER BY question_id DESC", (quiz_id,))
    questions = cur.fetchall()
    cur.close()
    return render_template('add_question.html', quiz=quiz, questions=questions)

@app.route('/leaderboard/<int:quiz_id>')
@admin_required
def leaderboard(quiz_id):
    cur = mysql.connection.cursor()
    cur.execute("SELECT quiz_name FROM quizzes WHERE quiz_id = %s", (quiz_id,))
    quiz_data = cur.fetchone()
    if not quiz_data:
        flash('Quiz not found.', 'danger')
        cur.close()
        return redirect(url_for('admin_dashboard'))

    quiz_name = quiz_data['quiz_name']

    cur.execute("""
        SELECT u.username, u.email, qa.score, qa.attempt_date, qa.hints_used, qa.fifty_fifty_used
        FROM quiz_attempts qa
        JOIN users u ON qa.user_id = u.user_id
        WHERE qa.quiz_id = %s
        ORDER BY qa.score DESC, qa.attempt_date ASC
    """, (quiz_id,))
    leaderboard_data = cur.fetchall()
    cur.close()
    return render_template('leaderboard.html', leaderboard_data=leaderboard_data, quiz={'quiz_name': quiz_name})


@app.route('/view_quiz_attempts/<int:quiz_id>')
@admin_required
def view_quiz_attempts(quiz_id):
    cur = mysql.connection.cursor()
    cur.execute("SELECT quiz_name FROM quizzes WHERE quiz_id = %s AND admin_id = %s", (quiz_id, session['admin_id']))
    quiz = cur.fetchone()
    if not quiz:
        flash('Quiz not found or access denied.', 'danger')
        return redirect(url_for('admin_dashboard'))

    cur.execute("""
        SELECT qa.attempt_id, u.username, u.email, qa.score, qa.attempt_date
        FROM quiz_attempts qa
        JOIN users u ON qa.user_id = u.user_id
        WHERE qa.quiz_id = %s
        ORDER BY qa.attempt_date DESC
    """, (quiz_id,))
    attempts = cur.fetchall()
    cur.close()
    return render_template('view_quiz_attempts.html', attempts=attempts, quiz=quiz)

# Route to serve uploaded files
@app.route('/uploads/<filename>')
def uploaded_file(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)

# --- User Dashboard Route ---
@app.route('/user_dashboard')
@user_required
def user_dashboard():
    user_id = session['user_id']
    cur = mysql.connection.cursor()
    cur.execute("""
        SELECT 
            q.quiz_id, 
            q.quiz_name, 
            q.description, 
            a.email AS admin_email,
            (SELECT COUNT(*) FROM quiz_attempts qa WHERE qa.quiz_id = q.quiz_id AND qa.user_id = %s) AS user_attempts
        FROM quizzes q
        JOIN admins a ON q.admin_id = a.admin_id
        ORDER BY q.created_at DESC
    """, (user_id,))
    quizzes = cur.fetchall()
    cur.close()
    return render_template('user_dashboard.html', quizzes=quizzes)


# --- Attempt Quiz Route (Comprehensive Logic) ---
@app.route('/attempt_quiz/<int:quiz_id>', methods=['GET', 'POST'])
@user_required
def attempt_quiz(quiz_id):
    user_id = session['user_id']
    cur = mysql.connection.cursor()

    # --- Check for existing attempt before anything else ---
    cur.execute("SELECT COUNT(*) FROM quiz_attempts WHERE quiz_id = %s AND user_id = %s", (quiz_id, user_id))
    attempt_count = cur.fetchone()['COUNT(*)']
    if attempt_count > 0:
        flash('You have already completed this quiz.', 'warning')
        cur.close()
        return redirect(url_for('user_dashboard'))
    # --- End of check ---

    # Get quiz details, including the new time_limit_per_question
    cur.execute("SELECT * FROM quizzes WHERE quiz_id = %s", (quiz_id,))
    quiz = cur.fetchone()
    if not quiz:
        flash('Quiz not found.', 'danger')
        cur.close()
        return redirect(url_for('user_dashboard'))

    # Get all questions for this quiz, ordered by question_id
    cur.execute("SELECT * FROM questions WHERE quiz_id = %s ORDER BY question_id ASC", (quiz_id,))
    all_questions = cur.fetchall()
    total_questions = len(all_questions)

    if total_questions == 0:
        flash(f'No questions found for "{quiz.quiz_name}". Please try another quiz.', 'info')
        cur.close()
        return redirect(url_for('user_dashboard'))

    if request.method == 'POST':
        # Retrieve hidden fields from the form
        current_question_index = int(request.form.get('current_question_index', 0))
        score = float(request.form.get('score', 0.0))
        hints_used_current_attempt = int(request.form.get('hints_used_current_attempt', 0))
        fifty_fifty_used_current_attempt = int(request.form.get('fifty_fifty_used_current_attempt', 0))
        answered_questions = json.loads(request.form.get('answered_questions', '[]'))

        current_question = all_questions[current_question_index]
        user_answer = request.form.get('answer')

        hint_used_on_this_question = request.form.get('hint_used_on_this_q') == 'true'
        fifty_fifty_used_on_this_question = request.form.get('fifty_fifty_used_on_this_q') == 'true'

        question_score = 0.0
        if user_answer: 
            if user_answer == current_question['correct_option']:
                question_score = 1.0
                if hint_used_on_this_question:
                    question_score -= 0.25
                if fifty_fifty_used_on_this_question:
                    question_score -= 0.25
                if question_score < 0:
                    question_score = 0.0
            
            score += question_score

            if hint_used_on_this_question:
                hints_used_current_attempt += 1
            if fifty_fifty_used_on_this_question:
                fifty_fifty_used_current_attempt += 1
            
            answered_questions.append({
                'question_id': current_question['question_id'],
                'user_answer': user_answer,
                'correct_answer': current_question['correct_option'],
                'is_correct': (user_answer == current_question['correct_option']),
                'score_for_this_question': question_score
            })
            
        current_question_index += 1

        if current_question_index >= total_questions:
            try:
                cur.execute("""
                    INSERT INTO quiz_attempts (user_id, quiz_id, score, hints_used, fifty_fifty_used, attempt_date)
                    VALUES (%s, %s, %s, %s, %s, %s)
                """, (user_id, quiz_id, score, hints_used_current_attempt, fifty_fifty_used_current_attempt, datetime.now()))
                mysql.connection.commit()
                flash('Quiz completed successfully!', 'success')
            except Exception as e:
                mysql.connection.rollback()
                flash(f'Error saving quiz results: {str(e)}', 'danger')
            finally:
                cur.close()
            
            # MODIFIED: Removed score and total_questions from URL, as they are fetched from DB in quiz_results route
            return redirect(url_for('quiz_results', quiz_id=quiz_id))
        else:
            next_question = all_questions[current_question_index]
            cur.close()
            return render_template('attempt_quiz.html',
                                   quiz=quiz,
                                   question=next_question,
                                   current_question_index=current_question_index,
                                   current_question_number=current_question_index + 1,
                                   total_questions=total_questions,
                                   score=score,
                                   hints_used_current_attempt=hints_used_current_attempt,
                                   fifty_fifty_used_current_attempt=fifty_fifty_used_current_attempt,
                                   answered_questions=json.dumps(answered_questions),
                                   hint_shown=False,
                                   options_50_50_removed=False,
                                   time_limit_per_question=quiz['time_limit_per_question']
                                   )

    else:
        first_question = all_questions[0]
        cur.close()
        return render_template('attempt_quiz.html',
                               quiz=quiz,
                               question=first_question,
                               current_question_index=0,
                               current_question_number=1,
                               total_questions=total_questions,
                               score=0.0,
                               hints_used_current_attempt=0,
                               fifty_fifty_used_current_attempt=0,
                               answered_questions=json.dumps([]),
                               hint_shown=False,
                               options_50_50_removed=False,
                               time_limit_per_question=quiz['time_limit_per_question']
                               )

# --- AJAX Endpoint for 50/50 ---
@app.route('/get_50_50_options/<int:question_id>')
@user_required
def get_50_50_options(question_id):
    cur = mysql.connection.cursor()
    cur.execute("SELECT correct_option, option_a, option_b, option_c, option_d FROM questions WHERE question_id = %s", (question_id,))
    question = cur.fetchone()
    cur.close()

    if not question:
        return jsonify({'error': 'Question not found'}), 404

    correct_option_char = question['correct_option']
    
    options = ['A', 'B', 'C', 'D']
    incorrect_options = [opt for opt in options if opt != correct_option_char]
    
    if len(incorrect_options) >= 2:
        options_to_remove = random.sample(incorrect_options, 2)
    else:
        options_to_remove = []

    return jsonify({'options_to_remove': options_to_remove})


# --- Quiz Results Route ---
@app.route('/quiz_results/<int:quiz_id>')
@user_required
def quiz_results(quiz_id):
    user_id = session['user_id'] # Get user_id from session
    cur = mysql.connection.cursor()

    # Fetch quiz name
    cur.execute("SELECT quiz_name FROM quizzes WHERE quiz_id = %s", (quiz_id,))
    quiz_data = cur.fetchone()
    if not quiz_data:
        flash('Quiz not found.', 'danger')
        cur.close()
        return redirect(url_for('user_dashboard'))
    quiz_name = quiz_data['quiz_name']

    # Fetch the user's most recent attempt for this quiz
    cur.execute("""
        SELECT score, hints_used, fifty_fifty_used
        FROM quiz_attempts
        WHERE user_id = %s AND quiz_id = %s
        ORDER BY attempt_date DESC
        LIMIT 1
    """, (user_id, quiz_id))
    attempt_data = cur.fetchone()
    cur.close()

    if not attempt_data:
        flash('No attempt found for this quiz.', 'warning')
        return redirect(url_for('user_dashboard'))

    # Fetch total questions for the quiz
    cur = mysql.connection.cursor()
    cur.execute("SELECT COUNT(*) as total_q FROM questions WHERE quiz_id = %s", (quiz_id,))
    total_questions_data = cur.fetchone()
    cur.close()
    total_questions = total_questions_data['total_q'] if total_questions_data else 0

    return render_template('quiz_results.html',
                           quiz_name=quiz_name,
                           score=attempt_data['score'],
                           total_questions=total_questions,
                           hints_used=attempt_data['hints_used'],
                           fifty_fifty_used=attempt_data['fifty_fifty_used']
                          )

@app.route('/edit_question/<int:question_id>', methods=['GET', 'POST'])
@admin_required
def edit_question(question_id):
    cur = mysql.connection.cursor()
    cur.execute("SELECT q.*, qu.quiz_name FROM questions q JOIN quizzes qu ON q.quiz_id = qu.quiz_id WHERE q.question_id = %s", (question_id,))
    question = cur.fetchone()

    if not question:
        flash('Question not found.', 'danger')
        cur.close()
        return redirect(url_for('admin_dashboard'))

    cur.execute("SELECT admin_id FROM quizzes WHERE quiz_id = %s", (question['quiz_id'],))
    quiz_admin_id = cur.fetchone()['admin_id']
    if quiz_admin_id != session['admin_id']:
        flash('You do not have permission to edit this question.', 'danger')
        cur.close()
        return redirect(url_for('admin_dashboard'))

    if request.method == 'POST':
        question_text = request.form['question_text']
        option_a = request.form['option_a']
        option_b = request.form['option_b']
        option_c = request.form['option_c']
        option_d = request.form['option_d']
        correct_option = request.form['correct_option']
        hint = request.form.get('hint', '')

        video_filename = question['video_filename']
        if 'video_file' in request.files:
            video_file = request.files['video_file']
            if video_file.filename != '' and allowed_file(video_file.filename):
                if video_filename and os.path.exists(os.path.join(app.config['UPLOAD_FOLDER'], video_filename)):
                    os.remove(os.path.join(app.config['UPLOAD_FOLDER'], video_filename))
                
                filename = secure_filename(video_file.filename)
                video_file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
                video_filename = filename
            elif video_file.filename != '' and not allowed_file(video_file.filename):
                flash('Invalid video file type. Please upload a supported video format (e.g., .mp4).', 'warning')
                cur.close()
                return render_template('edit_question.html', question=question)

        remove_video = request.form.get('remove_video')
        if remove_video == 'on':
            if video_filename and os.path.exists(os.path.join(app.config['UPLOAD_FOLDER'], video_filename)):
                os.remove(os.path.join(app.config['UPLOAD_FOLDER'], video_filename))
            video_filename = None

        cur.execute("""
            UPDATE questions
            SET question_text = %s, option_a = %s, option_b = %s, option_c = %s, option_d = %s,
                correct_option = %s, hint = %s, video_filename = %s
            WHERE question_id = %s
        """, (question_text, option_a, option_b, option_c, option_d,
              correct_option, hint, video_filename, question_id))
        mysql.connection.commit()
        cur.close()
        flash('Question updated successfully!', 'success')
        return redirect(url_for('add_question', quiz_id=question['quiz_id']))

    cur.close()
    return render_template('edit_question.html', question=question)

@app.route('/delete_question/<int:question_id>', methods=['GET'])
@admin_required
def delete_question(question_id):
    cur = mysql.connection.cursor()
    cur.execute("SELECT quiz_id, video_filename FROM questions WHERE question_id = %s", (question_id,))
    question = cur.fetchone()

    if not question:
        flash('Question not found.', 'danger')
        cur.close()
        return redirect(url_for('admin_dashboard'))

    quiz_id = question['quiz_id']

    cur.execute("SELECT admin_id FROM quizzes WHERE quiz_id = %s", (quiz_id,))
    quiz_admin_id = cur.fetchone()['admin_id']
    if quiz_admin_id != session['admin_id']:
        flash('You do not have permission to delete this question.', 'danger')
        cur.close()
        return redirect(url_for('admin_dashboard'))

    try:
        if question['video_filename'] and os.path.exists(os.path.join(app.config['UPLOAD_FOLDER'], question['video_filename'])):
            os.remove(os.path.join(app.config['UPLOAD_FOLDER'], question['video_filename']))

        cur.execute("DELETE FROM questions WHERE question_id = %s", (question_id,))
        mysql.connection.commit()
        flash('Question deleted successfully!', 'success')
    except Exception as e:
        flash(f'Error deleting question: {str(e)}', 'danger')
    finally:
        cur.close()

    return redirect(url_for('add_question', quiz_id=quiz_id))

# --- Help Desk Route ---
@app.route('/help')
def help_desk():
    return render_template('help_desk.html')



# --- Feedback Form Routes ---
@app.route('/feedback', methods=['GET', 'POST'])
def feedback_form():
    if request.method == 'POST':
        # Basic Information (Optional)
        name = request.form.get('name')
        email = request.form.get('email')
        role = request.form.get('role')

        # Platform Experience
        overall_experience = request.form.get('overall_experience')
        ease_of_use = request.form.get('ease_of_use')
        content_relevance = request.form.get('content_relevance')
        platform_smoothness = request.form.get('platform_smoothness')

        # Features and Functionality
        # For multiple checkboxes, request.form.getlist() is used
        most_useful_features = request.form.getlist('most_useful_features')
        features_to_add = request.form.get('features_to_add')

        # Design and Accessibility
        ui_design_rating = request.form.get('ui_design_rating')
        accessibility = request.form.get('accessibility')

        # Overall Satisfaction
        recommend_platform = request.form.get('recommend_platform')

        user_id = session.get('user_id') # Get user_id if logged in

        cur = mysql.connection.cursor()
        try:
            cur.execute("""
                INSERT INTO feedback (
                    user_id, name, email, role, overall_experience, ease_of_use,
                    content_relevance, platform_smoothness, most_useful_features,
                    features_to_add, ui_design_rating, accessibility, recommend_platform
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """, (
                user_id, name, email, role, overall_experience, ease_of_use,
                content_relevance, platform_smoothness, json.dumps(most_useful_features), # Convert list to JSON string
                features_to_add, ui_design_rating, accessibility, recommend_platform
            ))
            mysql.connection.commit()
            flash('Thank you for your feedback!', 'success')
            return redirect(url_for('index')) # Redirect to home or a thank you page
        except Exception as e:
            mysql.connection.rollback()
            flash(f'An error occurred while submitting feedback: {str(e)}', 'danger')
            # You might want to re-render the form with existing data in case of an error
            return redirect(url_for('feedback_form'))
        finally:
            cur.close()

    # GET request: Display the form
    return render_template('feedback_form.html')


# --- Admin View Feedback Route ---
@app.route('/admin_feedback')
@admin_required
def admin_feedback():
    cur = mysql.connection.cursor()
    try:
        cur.execute("""
            SELECT 
                f.feedback_id, 
                u.username, 
                f.name, 
                f.email, 
                f.role, 
                f.overall_experience, 
                f.ease_of_use, 
                f.content_relevance, 
                f.platform_smoothness, 
                f.most_useful_features, 
                f.features_to_add, 
                f.ui_design_rating, 
                f.accessibility, 
                f.recommend_platform, 
                f.submitted_at
            FROM feedback f
            LEFT JOIN users u ON f.user_id = u.user_id -- Join to get username if linked
            ORDER BY f.submitted_at DESC
        """)
        feedback_entries = cur.fetchall()
    except Exception as e:
        flash(f'Error fetching feedback: {str(e)}', 'danger')
        feedback_entries = [] # Ensure it's an empty list on error
    finally:
        cur.close()
    
    return render_template('admin_feedback.html', feedback_entries=feedback_entries)

# Optional: Route to delete individual feedback entries (good for managing data)
@app.route('/delete_feedback/<int:feedback_id>', methods=['POST'])
@admin_required
def delete_feedback(feedback_id):
    cur = mysql.connection.cursor()
    try:
        cur.execute("DELETE FROM feedback WHERE feedback_id = %s", (feedback_id,))
        mysql.connection.commit()
        flash('Feedback entry deleted successfully!', 'success')
    except Exception as e:
        flash(f'Error deleting feedback: {str(e)}', 'danger')
        mysql.connection.rollback()
    finally:
        cur.close()
    return redirect(url_for('admin_feedback'))


@app.template_filter('from_json')
def from_json_filter(value):
    if value: # Check if value is not None or empty string
        return json.loads(value)
    return [] # Return an empty list if value is None or empty

# --- Main execution point ---
if __name__ == '__main__':
    if not os.path.exists(UPLOAD_FOLDER):
        os.makedirs(UPLOAD_FOLDER)
    app.run(debug=True)

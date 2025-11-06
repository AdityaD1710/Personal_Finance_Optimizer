# app.py – Flask + MySQL (PyMySQL) + Flask-Login - FIXED VERSION
from flask import Flask, render_template, request, jsonify, redirect, url_for, flash
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from optimize_logic import optimize_budget, knapsack_optimization
from datetime import datetime
import pymysql.cursors
import json
import os

app = Flask(__name__)
app.secret_key = os.getenv('SECRET_KEY', 'dev-secret-change-in-prod-2024')

# MySQL connection configuration
DB_CONFIG = {
    'host': os.getenv('MYSQL_HOST', 'localhost'),
    'port': int(os.getenv('MYSQL_PORT', 3306)),
    'user': os.getenv('MYSQL_USER', 'root'),
    'password': os.getenv('MYSQL_PASSWORD', '1010'),
    'database': os.getenv('MYSQL_DB', 'finance_optimizer'),
    'charset': 'utf8mb4',
    'cursorclass': pymysql.cursors.DictCursor,
    'autocommit': True
}

def get_db():
    """Return a new database connection."""
    return pymysql.connect(**DB_CONFIG)

# Flask-Login setup
login_manager = LoginManager(app)
login_manager.login_view = 'login'
login_manager.login_message = 'Please log in to access this page.'
login_manager.login_message_category = 'info'

class User(UserMixin):
    def __init__(self, id, name, email, monthly_goal=0, dream_name='', dream_target=0, dream_saved=0):
        self.id = id
        self.name = name
        self.email = email
        self.monthly_goal = float(monthly_goal or 0)
        self.dream_name = dream_name or ''
        self.dream_target = float(dream_target or 0)
        self.dream_saved = float(dream_saved or 0)

@login_manager.user_loader
def load_user(user_id):
    row = fetch_one(
        "SELECT id, name, email, monthly_goal, dream_name, dream_target, dream_saved FROM users WHERE id = %s",
        (user_id,)
    )
    if row:
        return User(
            row['id'], row['name'], row['email'],
            row['monthly_goal'], row['dream_name'], 
            row['dream_target'], row['dream_saved']
        )
    return None

# Database helper functions
def fetch_one(sql, params=None):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params or ())
            return cur.fetchone()

def fetch_all(sql, params=None):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params or ())
            return cur.fetchall()

def execute(sql, params=None):
    with get_db() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params or ())
            conn.commit()
            return cur.lastrowid

# Database initialization
@app.route('/init-db')
def init_db():
    """Create all tables with proper schema."""
    with get_db() as conn:
        with conn.cursor() as cur:
            # Users table
            cur.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    name VARCHAR(100) NOT NULL,
                    email VARCHAR(120) UNIQUE NOT NULL,
                    password_hash VARCHAR(255) NOT NULL,
                    monthly_goal DECIMAL(10,2) DEFAULT 0,
                    dream_name VARCHAR(100) DEFAULT '',
                    dream_target DECIMAL(12,2) DEFAULT 0,
                    dream_saved DECIMAL(12,2) DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
            """)
            
            # Expenses table
            cur.execute("""
                CREATE TABLE IF NOT EXISTS expenses (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    user_id INT NOT NULL,
                    amount DECIMAL(10,2) NOT NULL,
                    expense_date DATE NOT NULL,
                    description TEXT,
                    category VARCHAR(50) NOT NULL,
                    mandatory BOOLEAN DEFAULT FALSE,
                    utility TINYINT NOT NULL CHECK (utility BETWEEN 1 AND 10),
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
                    INDEX idx_user_date (user_id, expense_date)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
            """)
            
            # Badges table
            cur.execute("""
                CREATE TABLE IF NOT EXISTS badges (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    user_id INT NOT NULL,
                    name VARCHAR(50) NOT NULL,
                    earned_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE KEY unique_user_badge (user_id, name),
                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
            """)
            
            # Optimization history table
            cur.execute("""
                CREATE TABLE IF NOT EXISTS optimization_history (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    user_id INT NOT NULL,
                    budget DECIMAL(12,2) NOT NULL,
                    optimized_json TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
                    INDEX idx_user_created (user_id, created_at)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
            """)
            
    return """
    <html>
    <head><title>Database Initialized</title></head>
    <body style="font-family: Arial; padding: 40px; text-align: center;">
        <h1 style="color: #10b981;">✓ Database Initialized Successfully!</h1>
        <p>All tables have been created.</p>
        <a href="/login" style="background: #2563eb; color: white; padding: 12px 24px; 
           text-decoration: none; border-radius: 6px; display: inline-block; margin-top: 20px;">
           Go to Login
        </a>
    </body>
    </html>
    """

# Authentication routes
@app.route('/')
def home():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))

    if request.method == 'POST':
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')
        
        if not email or not password:
            flash('Please provide both email and password', 'danger')
            return render_template('login.html')
        
        row = fetch_one("SELECT * FROM users WHERE email = %s", (email,))
        
        if row and check_password_hash(row['password_hash'], password):
            user = User(
                row['id'], row['name'], row['email'],
                row['monthly_goal'], row['dream_name'], 
                row['dream_target'], row['dream_saved']
            )
            login_user(user, remember=True)
            flash(f'Welcome back, {user.name}!', 'success')
            return redirect(url_for('dashboard'))
        
        flash('Invalid email or password', 'danger')
    
    return render_template('login.html')

@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))

    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')
        confirm = request.form.get('confirm_password', '')

        # Validation
        if not all([name, email, password, confirm]):
            flash('All fields are required', 'danger')
            return render_template('signup.html')

        if password != confirm:
            flash('Passwords do not match', 'danger')
            return render_template('signup.html')
        
        if len(password) < 6:
            flash('Password must be at least 6 characters', 'danger')
            return render_template('signup.html')

        # Check if email exists
        if fetch_one("SELECT id FROM users WHERE email = %s", (email,)):
            flash('Email already registered', 'danger')
            return render_template('signup.html')

        # Create user
        hashed = generate_password_hash(password)
        execute(
            "INSERT INTO users (name, email, password_hash) VALUES (%s, %s, %s)",
            (name, email, hashed)
        )
        
        row = fetch_one(
            "SELECT id, name, email, monthly_goal, dream_name, dream_target, dream_saved FROM users WHERE email = %s",
            (email,)
        )
        
        user = User(
            row['id'], row['name'], row['email'],
            row['monthly_goal'], row['dream_name'], 
            row['dream_target'], row['dream_saved']
        )
        login_user(user)
        flash(f'Account created successfully! Welcome, {name}!', 'success')
        return redirect(url_for('dashboard'))

    return render_template('signup.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('You have been logged out', 'info')
    return redirect(url_for('login'))

# Main application routes
@app.route('/dashboard')
@login_required
def dashboard():
    return render_template('index.html')

@app.route('/profile')
@login_required
def profile():
    histories = fetch_all(
        "SELECT * FROM optimization_history WHERE user_id = %s ORDER BY created_at DESC LIMIT 20",
        (current_user.id,)
    )
    
    # Parse JSON for each history
    for hist in histories:
        try:
            hist['optimized_json'] = json.loads(hist['optimized_json'])
        except:
            hist['optimized_json'] = {}
    
    return render_template('profile.html', histories=histories)

# API Endpoints
@app.route('/api/expenses', methods=['GET', 'POST'])
@login_required
def api_expenses():
    if request.method == 'POST':
        data = request.get_json()
        
        # Validation
        required_fields = ['amount', 'expense_date', 'category', 'utility']
        if not all(field in data for field in required_fields):
            return jsonify(error='Missing required fields'), 400
        
        try:
            amount = float(data['amount'])
            utility = int(data['utility'])
            
            if amount <= 0:
                return jsonify(error='Amount must be positive'), 400
            
            if not (1 <= utility <= 10):
                return jsonify(error='Utility must be between 1 and 10'), 400
            
            execute("""
                INSERT INTO expenses
                (user_id, amount, expense_date, description, category, mandatory, utility)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
            """, (
                current_user.id,
                amount,
                data['expense_date'],
                data.get('description', ''),
                data['category'],
                bool(data.get('mandatory', False)),
                utility
            ))
            
            return jsonify(success=True, message='Expense added successfully')
            
        except ValueError as e:
            return jsonify(error=f'Invalid data format: {str(e)}'), 400
        except Exception as e:
            return jsonify(error=str(e)), 500

    # GET request - fetch all expenses
    rows = fetch_all(
        "SELECT * FROM expenses WHERE user_id = %s ORDER BY expense_date DESC",
        (current_user.id,)
    )
    
    return jsonify([{
        'id': r['id'],
        'category': r['category'],
        'amount': float(r['amount']),
        'utility': r['utility'],
        'expense_date': r['expense_date'].isoformat() if r['expense_date'] else None,
        'description': r['description'] or '',
        'mandatory': bool(r['mandatory'])
    } for r in rows])

# NEW: Delete expense endpoint
@app.route('/api/expenses/<int:expense_id>', methods=['DELETE'])
@login_required
def delete_expense(expense_id):
    try:
        # Check if expense belongs to current user
        expense = fetch_one(
            "SELECT id FROM expenses WHERE id = %s AND user_id = %s",
            (expense_id, current_user.id)
        )
        
        if not expense:
            return jsonify(error='Expense not found or unauthorized'), 404
        
        execute("DELETE FROM expenses WHERE id = %s", (expense_id,))
        return jsonify(success=True, message='Expense deleted successfully')
    
    except Exception as e:
        return jsonify(error=str(e)), 500

@app.route('/api/user/goal', methods=['GET', 'POST'])
@login_required
def update_user_goal():
    if request.method == 'GET':
        # Return current user's goals
        return jsonify({
            'monthly_goal': current_user.monthly_goal,
            'dream_name': current_user.dream_name,
            'dream_target': current_user.dream_target,
            'dream_saved': current_user.dream_saved
        })
    
    # POST request - update goals
    data = request.get_json()
    updates = []
    params = []

    if 'monthly_goal' in data:
        try:
            val = float(data['monthly_goal'])
            if val < 0:
                return jsonify(error='Monthly goal cannot be negative'), 400
            updates.append("monthly_goal = %s")
            params.append(val)
        except ValueError:
            return jsonify(error='Invalid monthly goal value'), 400

    if 'dream_name' in data:
        updates.append("dream_name = %s")
        params.append(data['dream_name'])

    if 'dream_target' in data:
        try:
            val = float(data['dream_target'])
            if val < 0:
                return jsonify(error='Dream target cannot be negative'), 400
            updates.append("dream_target = %s")
            params.append(val)
        except ValueError:
            return jsonify(error='Invalid dream target value'), 400

    if 'dream_saved' in data:
        try:
            val = float(data['dream_saved'])
            if val < 0:
                return jsonify(error='Dream saved cannot be negative'), 400
            updates.append("dream_saved = %s")
            params.append(val)
        except ValueError:
            return jsonify(error='Invalid dream saved value'), 400

    if updates:
        params.append(current_user.id)
        execute(f"UPDATE users SET {', '.join(updates)} WHERE id = %s", params)
        
        # Reload user to update current_user object
        row = fetch_one(
            "SELECT id, name, email, monthly_goal, dream_name, dream_target, dream_saved FROM users WHERE id = %s",
            (current_user.id,)
        )
        if row:
            current_user.monthly_goal = float(row['monthly_goal'] or 0)
            current_user.dream_name = row['dream_name'] or ''
            current_user.dream_target = float(row['dream_target'] or 0)
            current_user.dream_saved = float(row['dream_saved'] or 0)
        
        return jsonify(success=True, message='Goals updated successfully')
    
    return jsonify(error="No data provided"), 400

@app.route('/api/badges', methods=['GET', 'POST'])
@login_required
def api_badges():
    if request.method == 'POST':
        data = request.get_json()
        name = data.get('name', '').strip()
        
        if not name:
            return jsonify(error='Badge name required'), 400
        
        try:
            execute(
                "INSERT IGNORE INTO badges (user_id, name) VALUES (%s, %s)",
                (current_user.id, name)
            )
            return jsonify(success=True, message=f'Badge "{name}" awarded!')
        except Exception as e:
            return jsonify(error=str(e)), 500

    # GET request - fetch all badges
    rows = fetch_all(
        "SELECT name, earned_at FROM badges WHERE user_id = %s ORDER BY earned_at DESC",
        (current_user.id,)
    )
    return jsonify([{
        'name': r['name'],
        'earned_at': r['earned_at'].isoformat() if r['earned_at'] else None
    } for r in rows])

@app.route('/optimize', methods=['POST'])
@login_required
def optimize():
    try:
        payload = request.get_json()
        budget = float(payload.get('budget', 0))
        
        if budget <= 0:
            return jsonify(error='Budget must be greater than 0'), 400

        raw_expenses = payload.get('expenses', [])
        expenses = []
        
        for e in raw_expenses:
            try:
                cost = float(e.get('cost', 0))
                utility = int(e.get('utility', 0))
                category = e.get('category', '').strip()
                mandatory = e.get('mandatory', False)
                
                if cost > 0 and 1 <= utility <= 10 and category:
                    expenses.append({
                        'name': f"{category.title()}",
                        'category': category,
                        'cost': cost,
                        'utility': utility,
                        'description': e.get('description', ''),
                        'mandatory': mandatory  # Preserve mandatory flag
                    })
            except (ValueError, TypeError):
                continue

        if not expenses:
            return jsonify(error='No valid expenses provided'), 400

        # Get user's goal information
        goal_target = current_user.dream_target
        goal_saved = current_user.dream_saved  # Track already saved amount
        goal_monthly = 0
        
        # Calculate monthly contribution if dream goal exists
        if goal_target > 0 and goal_saved < goal_target:
            remaining = goal_target - goal_saved
            # Suggest 10% of budget or remaining amount, whichever is smaller
            goal_monthly = min(budget * 0.1, remaining)

        # Run enhanced optimization algorithm
        use_advanced = payload.get('use_advanced', True)
        result = optimize_budget(
            budget=budget,
            expenses=expenses,
            goal_target=goal_target,
            goal_monthly=goal_monthly,
            goal_saved=goal_saved,  # Pass the already saved amount
            use_advanced=use_advanced
        )

        # Check for errors in optimization
        if 'error' in result:
            return jsonify(error=result['error']), 400

        # Save optimization history
        execute("""
            INSERT INTO optimization_history (user_id, budget, optimized_json)
            VALUES (%s, %s, %s)
        """, (current_user.id, budget, json.dumps(result)))

        # Award badges if new
        if 'badges' in result:
            for badge_name in result['badges']:
                if not fetch_one(
                    "SELECT id FROM badges WHERE user_id = %s AND name = %s",
                    (current_user.id, badge_name)
                ):
                    try:
                        execute(
                            "INSERT INTO badges (user_id, name) VALUES (%s, %s)",
                            (current_user.id, badge_name)
                        )
                    except:
                        pass  # Ignore duplicate badge errors

        return jsonify(result)

    except Exception as e:
        print(f"Optimization error: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify(error=f'Optimization failed: {str(e)}'), 500

# Error handlers
@app.errorhandler(404)
def not_found(e):
    return render_template('404.html'), 404 if os.path.exists('templates/404.html') else ("Page not found", 404)

@app.errorhandler(500)
def server_error(e):
    return render_template('500.html'), 500 if os.path.exists('templates/500.html') else ("Server error", 500)

if __name__ == '__main__':
    print("=" * 60)
    print("Personal Finance Optimizer - Starting Server")
    print("=" * 60)
    print("\n📋 Setup Instructions:")
    print("1. Visit http://127.0.0.1:5000/init-db to create tables")
    print("2. Then go to http://127.0.0.1:5000/signup to register")
    print("3. Start optimizing your finances!\n")
    print("=" * 60)
    app.run(debug=True, port=5000, host='127.0.0.1')
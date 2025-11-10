import os
import pandas as pd
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
import random

# --- 1. APP & CONFIGURATION ---

# Initialize the Flask application
app = Flask(__name__)

# Get the absolute path of the directory where this script is located
basedir = os.path.abspath(os.path.dirname(__file__))

# Set a secret key for session management. This is crucial for security.
# In a real application, this should be a long, random string and kept secret.
app.config['SECRET_KEY'] = 'a-very-secret-key-that-you-should-change'

# Define the full path for our CSV user file
CSV_FILE = os.path.join(basedir, 'users.csv')


# --- 2. FLASK-LOGIN SETUP ---

# Initialize the LoginManager to handle user sessions
login_manager = LoginManager()
login_manager.init_app(app)

# If a user tries to access a protected page without being logged in,
# redirect them to the 'login' view (our login page).
login_manager.login_view = 'login'


# --- 3. USER MODEL (compatible with Flask-Login) ---

class User(UserMixin):
    """A user class that represents a user from our CSV file."""
    def __init__(self, id, username, password_hash):
        self.id = id
        self.username = username
        self.password_hash = password_hash

    def check_password(self, password):
        """Verify the provided password against the stored hash."""
        return check_password_hash(self.password_hash, password)


# --- 4. CSV HELPER FUNCTIONS ---

def read_users_df():
    """
    Reads the users.csv file into a pandas DataFrame.
    If the file doesn't exist or is empty, it creates it with the correct headers.
    """
    if not os.path.exists(CSV_FILE) or os.path.getsize(CSV_FILE) == 0:
        # If file doesn't exist or is empty, create a new DataFrame with headers
        df = pd.DataFrame(columns=['id', 'username', 'password_hash'])
        # Save the new DataFrame with headers to the CSV file
        df.to_csv(CSV_FILE, index=False)
        return df
    # If the file exists and is not empty, read it
    return pd.read_csv(CSV_FILE)

def write_users_df(df):
    """Writes a DataFrame back to the users.csv file, overwriting it."""
    df.to_csv(CSV_FILE, index=False)


# --- 5. FLASK-LOGIN USER LOADER ---

@login_manager.user_loader
def load_user(user_id):
    """
    This function is required by Flask-Login. It loads a user from the CSV file
    given their ID, which is stored in the session cookie.
    """
    df = read_users_df()
    # Find the user by their ID. Ensure user_id is an integer for comparison.
    user_data = df[df['id'] == int(user_id)]
    if not user_data.empty:
        user_row = user_data.iloc[0]
        # Create and return a User object
        return User(id=user_row['id'], username=user_row['username'], password_hash=user_row['password_hash'])
    return None


# --- 6. AUTHENTICATION ROUTES (Login, Signup, Logout) ---

@app.route('/login', methods=['GET', 'POST'])
def login():
    """Handles the login process."""
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        df = read_users_df()
        user_data = df[df['username'] == username]
        
        # Check if a user with that username exists
        if not user_data.empty:
            user_row = user_data.iloc[0]
            # Create a temporary User object to use its methods
            user = User(id=user_row['id'], username=user_row['username'], password_hash=user_row['password_hash'])
            
            # Check if the password is correct
            if user.check_password(password):
                login_user(user) # This creates the user session
                return redirect(url_for('index'))
        
        # If username or password was incorrect, show an error message
        flash('Invalid username or password. Please try again.', 'error')

    return render_template('templates\login.html')

@app.route('/signup', methods=['GET', 'POST'])
def signup():
    """Handles the new user registration process."""
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        df = read_users_df()
        
        # Check if username already exists
        if not df[df['username'] == username].empty:
            flash('Username already exists. Please choose another one.', 'error')
            return redirect(url_for('signup'))
        
        # Determine the next available user ID
        new_id = (df['id'].max() + 1) if not df.empty else 1
            
        # Hash the password for security
        hashed_password = generate_password_hash(password)
        
        # Create a new user record as a DataFrame
        new_user_df = pd.DataFrame([{
            'id': new_id,
            'username': username,
            'password_hash': hashed_password
        }])
        
        # Append the new user to the existing DataFrame and save to CSV
        df = pd.concat([df, new_user_df], ignore_index=True)
        write_users_df(df)
        
        flash('Account created successfully! You can now log in.', 'success')
        return redirect(url_for('login'))
        
    return render_template('signup.html')

@app.route('/logout')
@login_required  # Ensures only logged-in users can access this route
def logout():
    """Logs the current user out."""
    logout_user() # This clears the user session
    return render_template('logout.html')


# --- 7. PAGE RENDERING ROUTES (protected by login) ---

@app.route('/')
@login_required # Protects this route, will redirect to login if not authenticated
def index():
    """Renders the main dashboard page."""
    # Pass the current user's username to the template
    return render_template('index.html', username=current_user.username)

@app.route('/officerdashboard')
@login_required # Protects this route
def officerdashboard():
    """Renders the officer-specific dashboard page."""
    return render_template('officerdashboard.html', username=current_user.username)


# --- 8. API ENDPOINTS (to serve data to the frontend) ---

@app.route('/api/crime_data')
@login_required # Protects this API endpoint
def get_crime_data():
    """This API endpoint serves randomly generated crime data to the frontend map."""
    crime_types = ['theft', 'burglary', 'assault', 'fraud', 'vandalism']
    chennai_areas = [
        {"lat": 13.0827, "lng": 80.2707, "name": "Chennai Central"},
        {"lat": 13.0850, "lng": 80.2100, "name": "Anna Nagar"},
        {"lat": 13.0400, "lng": 80.2300, "name": "T. Nagar"},
        {"lat": 13.0050, "lng": 80.2550, "name": "Adyar"},
        {"lat": 13.0600, "lng": 80.2400, "name": "Egmore"}
    ]
    crimes = []
    for _ in range(30): # Increased to 30 for more data points
        area = random.choice(chennai_areas)
        lat_offset = (random.random() * 0.02) - 0.01
        lng_offset = (random.random() * 0.02) - 0.01
        severity = random.choice(['high', 'medium', 'low'])
        
        crimes.append({
            "lat": area["lat"] + lat_offset,
            "lng": area["lng"] + lng_offset,
            "type": random.choice(crime_types),
            "severity": severity,
            "title": f"{area['name']} {severity} priority incident",
            "time": random.randint(0, 23)
        })
    return jsonify(crimes)


# --- 9. MAIN EXECUTION ---

if __name__ == '__main__':
    # The debug=True flag enables the interactive debugger and auto-reloads the server on code changes.
    # Do not use debug=True in a production environment.
    app.run(debug=True)
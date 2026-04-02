from flask import Flask, render_template, request, redirect, url_for, jsonify
import os
import psycopg2
from psycopg2.extras import RealDictCursor
import random
from datetime import datetime


app = Flask(__name__)

# Database connection
def get_db_connection():
    database_url = os.environ.get('DATABASE_URL')
    if not database_url:
        return None
    return psycopg2.connect(database_url)

# Initialize database
def init_db():
    conn = get_db_connection()
    if conn:
        cur = conn.cursor()
        
        # Table for completed acts
        cur.execute('''
            CREATE TABLE IF NOT EXISTS completed_acts (
                id SERIAL PRIMARY KEY,
                act_text TEXT NOT NULL,
                completed_date DATE DEFAULT CURRENT_DATE,
                notes TEXT,
                impact_rating INTEGER CHECK (impact_rating >= 1 AND impact_rating <= 5)
            )
        ''')
        
        # Table for custom acts added by user
        cur.execute('''
            CREATE TABLE IF NOT EXISTS custom_acts (
                id SERIAL PRIMARY KEY,
                act_text TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        conn.commit()
        cur.close()
        conn.close()

# Pre-loaded kindness acts
KINDNESS_ACTS = [
    "Smile at 5 strangers today",
    "Write a thank you note to someone who helped you",
    "Pay for the person behind you in line",
    "Leave a positive review for a local business",
    "Donate clothes you no longer wear",
    "Send an encouraging text to a friend",
    "Hold the door open for someone",
    "Compliment a coworker or classmate",
    "Help someone carry heavy items",
    "Leave a kind note on someone's desk",
    "Call a family member just to say I love you",
    "Pick up litter in your neighborhood",
    "Offer your seat to someone",
    "Share your lunch with someone",
    "Water a neighbor's plants",
    "Send a handwritten letter to a grandparent",
    "Tip extra generously",
    "Volunteer an hour of your time",
    "Forgive someone who wronged you",
    "Listen to someone who needs to talk"
]

@app.route('/')
def home():
    # Get random act
    random_act = random.choice(KINDNESS_ACTS)
    
    # Get custom acts
    conn = get_db_connection()
    custom_acts_list = []
    if conn:
        cur = conn.cursor(cursor_factory=RealDictCursor)
        cur.execute('SELECT act_text FROM custom_acts ORDER BY created_at DESC LIMIT 5')
        custom_acts_list = cur.fetchall()
        cur.close()
        conn.close()
    
    # Get stats
    stats = get_stats()
    
    return render_template('index.html', 
                         random_act=random_act, 
                         custom_acts=custom_acts_list,
                         stats=stats)

@app.route('/generate')
def generate():
    """Generate a new random act"""
    random_act = random.choice(KINDNESS_ACTS)
    return jsonify({'act': random_act})

@app.route('/complete', methods=['POST'])
def complete():
    """Mark an act as completed"""
    act_text = request.form.get('act_text')
    notes = request.form.get('notes', '')
    impact_rating = request.form.get('impact_rating', 3)
    
    conn = get_db_connection()
    if conn:
        cur = conn.cursor()
        cur.execute('''
            INSERT INTO completed_acts (act_text, notes, impact_rating)
            VALUES (%s, %s, %s)
        ''', (act_text, notes, impact_rating))
        conn.commit()
        cur.close()
        conn.close()
    
    return redirect(url_for('history'))

@app.route('/history')
def history():
    """View all completed acts"""
    conn = get_db_connection()
    acts = []
    if conn:
        cur = conn.cursor(cursor_factory=RealDictCursor)
        cur.execute('''
            SELECT * FROM completed_acts 
            ORDER BY completed_date DESC
        ''')
        acts = cur.fetchall()
        cur.close()
        conn.close()
    
    return render_template('history.html', acts=acts)

@app.route('/add-custom', methods=['POST'])
def add_custom():
    """Add a custom kindness act"""
    act_text = request.form.get('custom_act')
    
    if act_text:
        conn = get_db_connection()
        if conn:
            cur = conn.cursor()
            cur.execute('INSERT INTO custom_acts (act_text) VALUES (%s)', (act_text,))
            conn.commit()
            cur.close()
            conn.close()
    
    return redirect(url_for('home'))

@app.route('/delete/<int:id>')
def delete(id):
    """Delete a completed act from history"""
    conn = get_db_connection()
    if conn:
        cur = conn.cursor()
        cur.execute('DELETE FROM completed_acts WHERE id = %s', (id,))
        conn.commit()
        cur.close()
        conn.close()
    
    return redirect(url_for('history'))

@app.route('/stats')
def stats():
    """Get statistics"""
    stats_data = get_stats()
    return jsonify(stats_data)

def get_stats():
    """Calculate statistics"""
    conn = get_db_connection()
    stats = {
        'total_acts': 0,
        'avg_impact': 0,
        'streak': 0,
        'this_week': 0
    }
    
    if conn:
        cur = conn.cursor(cursor_factory=RealDictCursor)
        
        # Total acts completed
        cur.execute('SELECT COUNT(*) as count FROM completed_acts')
        stats['total_acts'] = cur.fetchone()['count']
        
        # Average impact rating
        cur.execute('SELECT AVG(impact_rating) as avg FROM completed_acts')
        avg_result = cur.fetchone()['avg']
        stats['avg_impact'] = round(avg_result, 1) if avg_result else 0
        
        # Acts this week
        cur.execute('''
            SELECT COUNT(*) as count FROM completed_acts 
            WHERE completed_date >= CURRENT_DATE - INTERVAL '7 days'
        ''')
        stats['this_week'] = cur.fetchone()['count']
        
        cur.close()
        conn.close()
    
    return stats

@app.route('/health')
def health():
    """Health check endpoint for monitoring"""
    try:
        conn = get_db_connection()
        if conn:
            conn.close()
            return jsonify({"status": "healthy", "database": "connected"})
        return jsonify({"status": "unhealthy", "database": "not connected"}), 500
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

if __name__ == '__main__':
    init_db()
    app.run(host='0.0.0.0', port=int(os.environ.get('PORT', 5000)), debug=False)
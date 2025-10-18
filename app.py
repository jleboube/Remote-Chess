"""
Standalone Remote Chess Game
A minimal Flask application for playing chess with friends remotely
"""

from flask import Flask, render_template, request, jsonify, session, redirect, url_for
from authlib.integrations.flask_client import OAuth
from werkzeug.middleware.proxy_fix import ProxyFix
import secrets
import time
import os
import sqlite3
from datetime import datetime

app = Flask(__name__)
app.config['SECRET_KEY'] = secrets.token_hex(32)
app.config['BASE_URL'] = os.environ.get('BASE_URL', '')

# Configure Flask to work behind reverse proxy (Cloudflare Tunnel, nginx, etc.)
# This makes Flask aware of X-Forwarded-* headers so it generates HTTPS URLs
app.wsgi_app = ProxyFix(app.wsgi_app, x_proto=1, x_host=1)

# Google OAuth Configuration (Optional)
GOOGLE_CLIENT_ID = os.environ.get('GOOGLE_CLIENT_ID')
GOOGLE_CLIENT_SECRET = os.environ.get('GOOGLE_CLIENT_SECRET')
OAUTH_ENABLED = bool(GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET)

if OAUTH_ENABLED:
    oauth = OAuth(app)
    google = oauth.register(
        name='google',
        client_id=GOOGLE_CLIENT_ID,
        client_secret=GOOGLE_CLIENT_SECRET,
        server_metadata_url='https://accounts.google.com/.well-known/openid-configuration',
        client_kwargs={'scope': 'openid email profile'}
    )
    print("[CHESS] Google OAuth enabled")
else:
    print("[CHESS] Google OAuth disabled (no credentials configured)")

# In-memory game storage
remote_chess_games = {}

# Database initialization
DATA_DIR = '/app/data'
DB_PATH = os.path.join(DATA_DIR, 'chess_stats.db')
DB_AVAILABLE = False

def init_db():
    """Initialize SQLite database for user stats"""
    global DB_AVAILABLE

    if not OAUTH_ENABLED:
        return  # Skip database initialization if OAuth is not enabled

    try:
        # Create data directory if it doesn't exist
        os.makedirs(DATA_DIR, exist_ok=True)

        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS users (
                google_id TEXT PRIMARY KEY,
                email TEXT,
                name TEXT,
                picture TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                last_login TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS game_stats (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                google_id TEXT,
                result TEXT,
                color TEXT,
                game_id TEXT,
                moves_count INTEGER,
                played_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (google_id) REFERENCES users(google_id)
            )
        ''')
        conn.commit()
        conn.close()
        DB_AVAILABLE = True
        print(f"[CHESS] Database initialized successfully at {DB_PATH}")
    except Exception as e:
        DB_AVAILABLE = False
        print(f"[CHESS] Warning: Could not initialize database: {e}")
        print("[CHESS] Stats tracking will be disabled")

# Initialize database on startup
init_db()


def get_or_create_user(google_id, email, name, picture):
    """Get or create user in database"""
    if not DB_AVAILABLE:
        return  # Skip if database is not available

    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()

        cursor.execute('SELECT * FROM users WHERE google_id = ?', (google_id,))
        user = cursor.fetchone()

        if not user:
            cursor.execute('''
                INSERT INTO users (google_id, email, name, picture)
                VALUES (?, ?, ?, ?)
            ''', (google_id, email, name, picture))
            conn.commit()
        else:
            cursor.execute('''
                UPDATE users SET last_login = CURRENT_TIMESTAMP
                WHERE google_id = ?
            ''', (google_id,))
            conn.commit()

        conn.close()
    except Exception as e:
        print(f"[CHESS] Error in get_or_create_user: {e}")


def record_game_result(google_id, result, color, game_id, moves_count):
    """Record a game result for a user"""
    if not google_id or not DB_AVAILABLE:
        return

    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO game_stats (google_id, result, color, game_id, moves_count)
            VALUES (?, ?, ?, ?, ?)
        ''', (google_id, result, color, game_id, moves_count))
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"[CHESS] Error in record_game_result: {e}")


def get_user_stats(google_id):
    """Get stats for a user"""
    if not DB_AVAILABLE:
        # Return empty stats if database is not available
        return {
            'total_games': 0,
            'wins': 0,
            'losses': 0,
            'draws': 0,
            'recent_games': []
        }

    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()

        cursor.execute('''
            SELECT result, COUNT(*) FROM game_stats
            WHERE google_id = ?
            GROUP BY result
        ''', (google_id,))
        results = cursor.fetchall()

        cursor.execute('''
            SELECT COUNT(*) FROM game_stats WHERE google_id = ?
        ''', (google_id,))
        total_games = cursor.fetchone()[0]

        cursor.execute('''
            SELECT result, color, moves_count, played_at
            FROM game_stats
            WHERE google_id = ?
            ORDER BY played_at DESC
            LIMIT 10
        ''', (google_id,))
        recent_games = cursor.fetchall()

        conn.close()

        stats = {result: count for result, count in results}
        return {
            'total_games': total_games,
            'wins': stats.get('win', 0),
            'losses': stats.get('loss', 0),
            'draws': stats.get('draw', 0),
            'recent_games': recent_games
        }
    except Exception as e:
        print(f"[CHESS] Error in get_user_stats: {e}")
        return {
            'total_games': 0,
            'wins': 0,
            'losses': 0,
            'draws': 0,
            'recent_games': []
        }


def cleanup_old_games():
    """Remove games older than 1 week (7 days)"""
    cutoff_time = time.time() - (7 * 24 * 60 * 60)  # 1 week in seconds
    games_to_remove = [gid for gid, game in remote_chess_games.items()
                       if game['last_activity'] < cutoff_time]
    for gid in games_to_remove:
        del remote_chess_games[gid]
    if games_to_remove:
        print(f"[CHESS] Cleaned up {len(games_to_remove)} old game(s)")


@app.route('/')
def index():
    """Serve the main chess interface"""
    base_url = app.config.get('BASE_URL', '')
    user = session.get('user')
    return render_template('index.html', base_url=base_url, user=user, oauth_enabled=OAUTH_ENABLED)


@app.route('/stats')
def stats_page():
    """Show user statistics (requires login)"""
    if not OAUTH_ENABLED:
        return "OAuth not configured", 404

    user = session.get('user')
    if not user:
        return redirect(url_for('index'))

    stats = get_user_stats(user['id'])
    return render_template('stats.html', user=user, stats=stats)


@app.route('/login')
def login():
    """Initiate Google OAuth login"""
    if not OAUTH_ENABLED:
        return jsonify({'error': 'OAuth not configured'}), 400

    redirect_uri = url_for('authorize', _external=True)
    return google.authorize_redirect(redirect_uri)


@app.route('/authorize')
def authorize():
    """Handle Google OAuth callback"""
    if not OAUTH_ENABLED:
        return redirect(url_for('index'))

    token = google.authorize_access_token()
    user_info = token.get('userinfo')

    if user_info:
        google_id = user_info['sub']
        email = user_info['email']
        name = user_info.get('name', email)
        picture = user_info.get('picture', '')

        # Store user in database
        get_or_create_user(google_id, email, name, picture)

        # Store in session
        session['user'] = {
            'id': google_id,
            'email': email,
            'name': name,
            'picture': picture
        }

        print(f"[CHESS] User logged in: {email}")

    return redirect(url_for('index'))


@app.route('/logout')
def logout():
    """Log out user"""
    session.pop('user', None)
    return redirect(url_for('index'))


@app.route('/api/chess/create', methods=['POST'])
def create_remote_chess_game():
    """Create a new remote chess game"""
    cleanup_old_games()

    data = request.json
    player_token = data.get('player_token')
    google_id = session.get('user', {}).get('id')

    game_id = secrets.token_urlsafe(16)

    remote_chess_games[game_id] = {
        'fen': 'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1',
        'white_player': player_token,
        'black_player': None,
        'white_google_id': google_id,  # Track authenticated users
        'black_google_id': None,
        'current_turn': 'w',
        'last_activity': time.time(),
        'moves': [],
        'game_over': False,
        'result': None
    }

    print(f"[CHESS] Created game {game_id}, creator (WHITE): {player_token[:12]}...")

    return jsonify({
        'success': True,
        'game_id': game_id,
        'player_color': 'white'
    })


@app.route('/api/chess/game/<game_id>', methods=['GET'])
def get_chess_game(game_id):
    """Get current game state"""
    cleanup_old_games()

    if game_id not in remote_chess_games:
        return jsonify({'success': False, 'error': 'Game not found'}), 404

    game = remote_chess_games[game_id]
    player_token = request.args.get('player_token')
    google_id = session.get('user', {}).get('id')

    # Determine player color
    if game['white_player'] == player_token:
        player_color = 'white'
    else:
        # Second player joins as black
        if game['black_player'] is None:
            game['black_player'] = player_token
            game['black_google_id'] = google_id
            print(f"[CHESS] Player 2 (BLACK) joined game {game_id}: {player_token[:12]}...")
        player_color = 'black'

    game['last_activity'] = time.time()

    return jsonify({
        'success': True,
        'fen': game['fen'],
        'current_turn': game['current_turn'],
        'moves': game['moves'],
        'player_color': player_color,
        'players_connected': game['white_player'] is not None and game['black_player'] is not None,
        'game_over': game['game_over'],
        'result': game['result']
    })


@app.route('/api/chess/game/<game_id>/move', methods=['POST'])
def submit_chess_move(game_id):
    """Submit a move to a remote game"""
    cleanup_old_games()

    if game_id not in remote_chess_games:
        return jsonify({'success': False, 'error': 'Game not found'}), 404

    game = remote_chess_games[game_id]
    data = request.json
    player_token = data.get('player_token')

    # Verify player is in the game
    player_color = None
    player_google_id = None

    if game['white_player'] == player_token:
        player_color = 'w'
        player_google_id = game.get('white_google_id')
    elif game['black_player'] == player_token:
        player_color = 'b'
        player_google_id = game.get('black_google_id')
    else:
        return jsonify({'success': False, 'error': 'You are not a player in this game'}), 403

    # Verify it's the player's turn
    if game['current_turn'] != player_color:
        return jsonify({'success': False, 'error': 'Not your turn'}), 400

    # Update game state
    game['fen'] = data.get('fen')
    game['current_turn'] = data.get('turn')
    game['moves'].append(data.get('move'))
    game['last_activity'] = time.time()

    if data.get('game_over'):
        game['game_over'] = True
        game['result'] = data.get('result')

        # Record stats for authenticated users
        if OAUTH_ENABLED and game['game_over']:
            result_text = game['result'].lower()
            moves_count = len(game['moves'])

            # Determine results for each player
            white_result = 'draw'
            black_result = 'draw'

            if 'white wins' in result_text or 'black' in result_text and 'checkmate' in result_text:
                white_result = 'win'
                black_result = 'loss'
            elif 'black wins' in result_text or 'white' in result_text and 'checkmate' in result_text:
                white_result = 'loss'
                black_result = 'win'

            # Record for white player
            if game.get('white_google_id'):
                record_game_result(
                    game['white_google_id'],
                    white_result,
                    'white',
                    game_id,
                    moves_count
                )

            # Record for black player
            if game.get('black_google_id'):
                record_game_result(
                    game['black_google_id'],
                    black_result,
                    'black',
                    game_id,
                    moves_count
                )

    print(f"[CHESS] Move submitted for game {game_id}: {data.get('move')}")

    return jsonify({'success': True})


if __name__ == '__main__':
    print("Starting standalone chess server on http://localhost:5000")
    app.run(debug=True, host='0.0.0.0', port=5000)

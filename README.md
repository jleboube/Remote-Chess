# Remote Chess Game

A standalone, lightweight web-based chess application that allows you to play chess with friends remotely. No login required, just share a link!

## Features

- **Remote Multiplayer**: Share a link with a friend to play together from anywhere
- **AI Opponent**: Practice against the computer with 5 difficulty levels
- **Local 2-Player**: Play on the same device taking turns
- **Custom Piece Themes**: Choose from 5 built-in themes (Classic, Bold, Emoji, Medieval, Minimalist)
- **Optional Google OAuth**: Track your wins/losses/draws with optional authentication
- **User Statistics**: View your game history and performance (requires OAuth)
- **Cloudflare Tunnel Ready**: Auto-detects domain or can be configured for custom domains
- **Vibrant Triadic Color Scheme**: Eye-catching cyan, magenta, and lime color palette
- **Clean Interface**: Beautiful, responsive design that works on all devices
- **No Database Required**: All game state stored in memory (stats use SQLite when OAuth enabled)
- **Auto-Cleanup**: Games automatically removed after 1 week (7 days) of inactivity

## Quick Start

### Using Docker Compose (Recommended)

1. Make sure Docker and Docker Compose are installed on your system

2. Clone or navigate to this directory:
   ```bash
   cd Chess_Game_Only
   ```

3. Build and start the container:
   ```bash
   # Without OAuth (default):
   docker compose up -d

   # With OAuth (requires .env file with Google credentials):
   docker compose -f docker-compose.oauth.yml up -d
   ```

4. Open your browser and go to:
   ```
   http://localhost:5000
   ```

5. To stop the application:
   ```bash
   docker compose down
   # or if using OAuth:
   docker compose -f docker-compose.oauth.yml down
   ```

### Using Docker Directly

```bash
# Build the image
docker build -t remote-chess .

# Run the container
docker run -d -p 5000:5000 --name remote-chess remote-chess

# Stop the container
docker stop remote-chess
docker rm remote-chess
```

### Running Locally (Without Docker)

1. Install Python 3.12 or higher

2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

3. Run the application:
   ```bash
   python app.py
   ```

4. Open your browser and go to `http://localhost:5000`

## How to Play

### Remote Multiplayer

1. Select "2 Player Remote" mode
2. Click "Start New Remote Game"
3. Copy the generated URL and share it with your opponent
4. You will play as White, your opponent as Black
5. Make your move by clicking a piece, then clicking the destination square
6. Click "Complete My Move" to submit your move
7. Wait for your opponent to make their move

### AI Opponent

1. Select "vs Computer" mode
2. Choose your difficulty level (Beginner to Expert)
3. Click "White" or "Black" to choose your color
4. Make your moves - the computer will respond automatically

### Local 2-Player

1. Select "2 Player Local" mode
2. Click "White" or "Black" to start
3. Take turns making moves on the same device

## Optional: Google Authentication & Stats

By default, the chess game works without any authentication. However, you can optionally enable Google OAuth to track user statistics and game history.

### Benefits of Enabling OAuth

- Track wins, losses, and draws across all your games
- View detailed game history with move counts and dates
- See your profile information
- Stats persist across sessions

### Setting Up Google OAuth

1. **Create Google OAuth Credentials**:
   - Go to [Google Cloud Console](https://console.cloud.google.com/apis/credentials)
   - Create a new project or select an existing one
   - Enable the Google+ API
   - Create OAuth 2.0 credentials (Web application)
   - Add authorized redirect URIs:
     - `http://localhost:5000/authorize` (for local testing)
     - `https://your-domain.com/authorize` (for production)

2. **Configure Environment Variables**:
   ```bash
   # Copy the example file
   cp .env.example .env

   # Edit .env and add your Google credentials
   nano .env  # or use your preferred editor
   ```

   Add your credentials to the `.env` file:
   ```
   GOOGLE_CLIENT_ID=your-client-id-here.apps.googleusercontent.com
   GOOGLE_CLIENT_SECRET=your-client-secret-here
   ```

3. **Start with OAuth-enabled Docker Compose**:
   ```bash
   # Use the OAuth-enabled docker-compose file
   docker compose -f docker-compose.oauth.yml up -d
   ```

   **Note**: `docker-compose.oauth.yml` already includes the `.env` file loading and database persistence. No manual editing needed!

4. **Test the Login**:
   - Visit your chess application
   - You should now see a "Login with Google" button in the header
   - After logging in, you'll see "My Stats" link to view your game history

**Important**: If you don't configure OAuth credentials, the application will run normally without authentication. All users can still play chess - they just won't have stats tracking.

## Deployment

### Deploy to Remote Server

1. Copy the entire `Chess_Game_Only` folder to your remote server

2. SSH into your server and navigate to the directory

3. Run with Docker Compose:
   ```bash
   docker compose up -d
   ```

4. If using a firewall, open port 5000:
   ```bash
   sudo ufw allow 5000
   ```

5. Access the game at `http://your-server-ip:5000`

### Behind a Reverse Proxy

If you want to serve the application on a custom domain with HTTPS, you can use nginx or similar:

```nginx
server {
    listen 80;
    server_name chess.yourdomain.com;

    location / {
        proxy_pass http://localhost:5000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }
}
```

## Technical Details

- **Backend**: Flask (Python) with minimal dependencies
- **Frontend**: Vanilla JavaScript using chess.js library
- **Chess Logic**: chess.js handles all move validation and game rules
- **Storage**: In-memory dictionary for game state (no database required)
- **Stats Storage**: SQLite database for user statistics (only when OAuth enabled)
- **Authentication**: Optional Google OAuth 2.0 with authlib
- **Polling**: Game state updates every 2 seconds for remote games
- **Cleanup**: Automatic removal of games older than 1 week (7 days)

## Architecture

```
Chess_Game_Only/
├── app.py                       # Flask backend with game logic and OAuth
├── requirements.txt             # Python dependencies (Flask, authlib, etc.)
├── Dockerfile                   # Container definition
├── docker-compose.yml           # Basic Docker Compose (no OAuth)
├── docker-compose.oauth.yml     # OAuth-enabled Docker Compose
├── .env.example                 # Environment variables template
├── data/                        # Data directory (created automatically)
│   └── chess_stats.db          # SQLite database (when OAuth enabled)
├── static/
│   └── style.css                # Complete CSS styling
└── templates/
    ├── index.html               # Main game interface
    └── stats.html               # User statistics page (OAuth only)
```

## Customization

### Change Port

Edit `docker-compose.yml`:
```yaml
ports:
  - "8080:5000"  # Change 8080 to your desired port
```

### Configure Custom Domain (Cloudflare Tunnel)

The app auto-detects the domain from the browser. If you need to force a specific domain for share URLs:

1. Create a `.env` file (copy from `.env.example`)
2. Set the BASE_URL variable:
```bash
BASE_URL=https://chess.yourdomain.com
```
3. Add to `docker-compose.yml`:
```yaml
env_file:
  - .env
```

### Modify Game Cleanup Time

Edit `app.py` line 22 to change the 24-hour cleanup period:
```python
cutoff_time = time.time() - (12 * 60 * 60)  # 12 hours instead of 24
```

### Customize Colors

Edit `static/style.css` to change the color scheme:
```css
:root {
    --primary-color: #09c6ec;  /* Cyan */
    --secondary-pink: #ec09c6;  /* Magenta */
    --secondary-lime: #c6ec09;  /* Lime */
}
```

### Add Custom Piece Themes

Edit `templates/index.html` in the `pieceThemes` object (around line 170):

```javascript
const pieceThemes = {
    // ... existing themes ...
    dragon: {
        'K': '🐉', 'Q': '🔥', 'R': '🏔️', 'B': '💎', 'N': '🦎', 'P': '🥚',
        'k': '🐲', 'q': '⚡', 'r': '🌋', 'b': '💠', 'n': '🐊', 'p': '🪨'
    }
};
```

Then add the option to the select dropdown:
```html
<select id="pieceTheme">
    <!-- ... existing options ... -->
    <option value="dragon">Dragon</option>
</select>
```

For **image-based themes** (Nintendo, custom art, etc.), you would need to:
1. Add 12 PNG/SVG files to `static/pieces/themename/` (6 white + 6 black)
2. Modify the `updateBoard()` function to use `<img>` tags instead of text
3. Example structure:
   ```
   static/pieces/nintendo/
   ├── white_king.png
   ├── white_queen.png
   ... etc
   ├── black_king.png
   ├── black_queen.png
   ... etc
   ```

## Troubleshooting

**Port already in use:**
```bash
# Change the port in docker-compose.yml or stop the conflicting service
sudo lsof -i :5000
```

**Can't connect from other devices:**
- Make sure port 5000 is open in your firewall
- Check that the container is running: `docker ps`
- Verify you're using the correct IP address

**Games not persisting:**
- This is expected - games are stored in memory only
- Restarting the container will clear all active games
- Games older than 1 week (7 days) are automatically removed

## License

MIT License - Free to use and modify for any purpose.

## Credits

- Chess logic powered by [chess.js](https://github.com/jhlywa/chess.js)
- Icons by [Font Awesome](https://fontawesome.com)
- Extracted from the [HomeHub](https://github.com/surajverma/homehub) project

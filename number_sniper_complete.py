"""
Number Sniper - Class 12 Python Project (Fixed single file)
- Simple Tkinter game
- Saves scores to MySQL (if mysql-connector is installed) and to a local file
- Includes a Setup Database button that attempts to create DB + table
- Edited to avoid SQL syntax issues and to handle missing mysql.connector gracefully

Setup:
1) Install mysql connector (optional, for DB):
   pip install mysql-connector-python

2) Edit DB_CONFIG below with your MySQL credentials if you want DB saving.

3) Run:
   python number_sniper_complete_fixed.py
"""

import tkinter as tk
from tkinter import messagebox, simpledialog
import random
from datetime import datetime

# Try to import mysql.connector, handle gracefully if not available
try:
    import mysql.connector
    MYSQL_AVAILABLE = True
except ImportError:
    MYSQL_AVAILABLE = False
    mysql = None
    print("Warning: mysql.connector not available. Database features will be disabled.")
    print("Install with: pip install mysql-connector-python")

# ------------------ XAMPP MySQL Configuration ------------------
DB_CONFIG = {
    "host": "localhost",
    "user": "root",         # XAMPP default username
    "password": "",         # XAMPP default password (usually empty)
    "database": "number_sniper"
}
# ---------------------------------------------------------------

# ---------------- DATABASE FUNCTIONS ----------------

def setup_database():
    """
    Create database and leaderboard table if possible.
    Returns True on success, False on failure (or if mysql not installed).
    """
    if not MYSQL_AVAILABLE:
        print("MySQL connector not available. Cannot setup database.")
        return False

    try:
        # Connect without database first
        conn = mysql.connector.connect(
            host=DB_CONFIG["host"],
            user=DB_CONFIG["user"],
            password=DB_CONFIG["password"],
        )
        cur = conn.cursor()
        # Create database if not exists and switch to it
        cur.execute("CREATE DATABASE IF NOT EXISTS number_sniper")
        cur.execute("USE number_sniper")
        # Create table if not exists
        cur.execute("""
            CREATE TABLE IF NOT EXISTS leaderboard (
                id INT AUTO_INCREMENT PRIMARY KEY,
                name VARCHAR(100) NOT NULL,
                score INT NOT NULL,
                date_time DATETIME NOT NULL
            )
        """)
        # Creating indexes: MySQL doesn't support CREATE INDEX IF NOT EXISTS in all versions.
        # We'll try to create them; if they already exist, ignore the error.
        try:
            cur.execute("CREATE INDEX idx_score ON leaderboard(score)")
        except Exception:
            pass
        try:
            cur.execute("CREATE INDEX idx_date_time ON leaderboard(date_time)")
        except Exception:
            pass

        conn.commit()
        cur.close()
        conn.close()
        print("Database setup completed successfully!")
        return True
    except Exception as e:
        print("Database setup error:", e)
        return False


def save_to_database(name, score):
    """Save a single score row to the database. Returns True on success."""
    if not MYSQL_AVAILABLE:
        # mysql not installed
        return False
    try:
        conn = mysql.connector.connect(
            host=DB_CONFIG["host"],
            user=DB_CONFIG["user"],
            password=DB_CONFIG["password"],
            database=DB_CONFIG["database"]
        )
        cur = conn.cursor()
        cur.execute("INSERT INTO leaderboard (name, score, date_time) VALUES (%s, %s, %s)",
                    (name, score, datetime.now()))
        conn.commit()
        cur.close()
        conn.close()
        return True
    except Exception as e:
        print("Database Error:", e)
        return False


def get_leaderboard_from_database():
    """Return top 5 (name, score) from DB or empty list if not available."""
    if not MYSQL_AVAILABLE:
        return []
    try:
        conn = mysql.connector.connect(
            host=DB_CONFIG["host"],
            user=DB_CONFIG["user"],
            password=DB_CONFIG["password"],
            database=DB_CONFIG["database"]
        )
        cur = conn.cursor()
        cur.execute("SELECT name, score FROM leaderboard ORDER BY score DESC LIMIT 5")
        results = cur.fetchall()
        cur.close()
        conn.close()
        return results
    except Exception as e:
        print("Database Error:", e)
        return []


# ---------------- FILE HANDLING ----------------

def save_to_file(name, score, fname="leaderboard.txt"):
    """Append score line to a local text file."""
    try:
        with open(fname, "a", encoding="utf-8") as f:
            f.write(f"{name} - {score} - {datetime.now()}\n")
        return True
    except Exception as e:
        print("File Error:", e)
        return False


def get_leaderboard_from_file(fname="leaderboard.txt"):
    """Read file and return top 5 (name, score)."""
    try:
        with open(fname, "r", encoding="utf-8") as f:
            lines = [ln.strip() for ln in f if ln.strip()]
    except FileNotFoundError:
        return []

    scores = []
    for line in lines:
        parts = line.split(" - ")
        if len(parts) >= 2:
            # parts[1] should be the score (string). Protect from bad lines.
            try:
                score = int(parts[1])
                name = parts[0]
                scores.append((name, score))
            except ValueError:
                # skip bad line
                continue
    scores.sort(key=lambda x: x[1], reverse=True)
    return scores[:5]


# ---------------- MAIN GAME ----------------

class NumberSniper:
    def __init__(self, root):
        self.root = root
        self.root.title("Number Sniper - Class 12 Project")
        self.root.geometry("620x520")
        self.score = 0
        self.time_left = 30
        self.target = 0
        self.player_name = ""
        self.buttons = []
        self.game_running = False
        self.shuffle_timer = 4  # Countdown for number shuffling

        # Title
        tk.Label(root, text="🎯 NUMBER SNIPER 🎯", font=("Arial", 20, "bold"), fg="blue").pack(pady=8)
        tk.Label(root, text="Instructions:\nClick the number matching the target before numbers change!\nNumbers change every 4 seconds\nEach number can only be clicked once\nCorrect: +10 | Wrong: -5",
                 font=("Arial", 10)).pack(pady=2)

        # Info Labels
        self.target_label = tk.Label(root, text="Target: -", font=("Arial", 14))
        self.target_label.pack()
        self.score_label = tk.Label(root, text="Score: 0", font=("Arial", 14))
        self.score_label.pack()
        self.time_label = tk.Label(root, text="Time Left: 30", font=("Arial", 14))
        self.time_label.pack(pady=4)
        
        # SQL Connection Status
        self.sql_status_label = tk.Label(root, text="SQL Status: Checking...", font=("Arial", 12), fg="orange")
        self.sql_status_label.pack(pady=2)
        self.check_sql_connection()
        
        # Score change indicator
        self.score_change_label = tk.Label(root, text="", font=("Arial", 12, "bold"), fg="blue")
        self.score_change_label.pack(pady=1)
        
        # Shuffle countdown
        self.shuffle_label = tk.Label(root, text="", font=("Arial", 12), fg="purple")
        self.shuffle_label.pack(pady=1)

        # Canvas for buttons
        # Use a frame with fixed size for placing buttons
        self.board = tk.Frame(root, width=520, height=320, bg="white", relief=tk.SUNKEN, bd=1)
        self.board.pack(pady=8)
        self.board.pack_propagate(False)  # keep fixed size
        
        # Add initial message to the board
        self.board_message = tk.Label(self.board, text="Click 'Start Game' to begin!\nNumbers will appear here", 
                                     font=("Arial", 16), fg="gray", bg="white")
        self.board_message.place(relx=0.5, rely=0.5, anchor=tk.CENTER)

        # Control Buttons
        ctrl_frame = tk.Frame(root)
        ctrl_frame.pack(pady=6, fill=tk.X)

        self.start_btn = tk.Button(ctrl_frame, text="Start Game", font=("Arial", 12), command=self.start_game)
        self.start_btn.pack(side=tk.LEFT, padx=12)

        self.setup_btn = tk.Button(ctrl_frame, text="Setup Database", font=("Arial", 12), command=self.setup_db)
        self.setup_btn.pack(side=tk.LEFT, padx=12)

        self.leaderboard_btn = tk.Button(ctrl_frame, text="View Leaderboard", font=("Arial", 12),
                                         command=self.show_leaderboard)
        self.leaderboard_btn.pack(side=tk.LEFT, padx=12)

        self.refresh_sql_btn = tk.Button(ctrl_frame, text="Refresh SQL", font=("Arial", 12),
                                         command=self.check_sql_connection)
        self.refresh_sql_btn.pack(side=tk.LEFT, padx=12)

        self.exit_btn = tk.Button(ctrl_frame, text="Exit", font=("Arial", 12), command=root.destroy)
        self.exit_btn.pack(side=tk.RIGHT, padx=12)

    def check_sql_connection(self):
        """Check SQL connection and update status label"""
        if not MYSQL_AVAILABLE:
            self.sql_status_label.config(text="SQL Status: ❌ MySQL connector not installed", fg="red")
            return False
        
        try:
            conn = mysql.connector.connect(
                host=DB_CONFIG["host"],
                user=DB_CONFIG["user"],
                password=DB_CONFIG["password"]
            )
            conn.close()
            self.sql_status_label.config(text="SQL Status: ✅ Connected to MySQL", fg="green")
            return True
        except Exception as e:
            self.sql_status_label.config(text=f"SQL Status: ❌ Connection failed ({str(e)[:30]}...)", fg="red")
            return False

    def setup_db(self):
        """User pressed Setup Database"""
        if not MYSQL_AVAILABLE:
            messagebox.showerror("MySQL Missing",
                                 "mysql-connector not installed.\nRun:\n  pip install mysql-connector-python\n"
                                 "Game will still work with local file leaderboard.")
            return
        ok = setup_database()
        if ok:
            messagebox.showinfo("Success", "Database setup completed successfully!")
        else:
            messagebox.showerror("Failed", "Database setup failed. Check console for details.")
        
        # Refresh connection status after setup attempt
        self.check_sql_connection()

    def start_game(self):
        """Start new game"""
        if self.game_running:
            return
        name = simpledialog.askstring("Player Name", "Enter your name:")
        if not name:
            return
        self.player_name = name.strip()
        self.game_running = True
        self.score = 0
        self.time_left = 30
        self.shuffle_timer = 4
        self.score_change_label.config(text="")  # Clear score change indicator
        self.shuffle_label.config(text="")  # Clear shuffle countdown
        self.update_labels()
        self.spawn_new_target()
        self.run_timer()

    def spawn_new_target(self):
        """Clear old buttons and create new random buttons (one of them may match the target)."""
        # destroy old buttons
        for b in self.buttons:
            b.destroy()
        self.buttons.clear()
        
        # Hide the initial message
        self.board_message.place_forget()

        # choose a target 1..9
        self.target = random.randint(1, 9)
        self.target_label.config(text=f"Target: {self.target}")

        # create 6 buttons with random numbers 1..9
        for i in range(6):
            num = random.randint(1, 9)
            btn = tk.Button(self.board, text=str(num), width=6, height=2,
                            font=("Arial", 12, "bold"),
                            state='normal',  # Ensure button is enabled
                            relief='raised',  # Normal button appearance
                            command=lambda n=num: self.check_number(n))
            # random placement inside the board frame:
            x = random.randint(10, 440)
            y = random.randint(10, 240)
            btn.place(x=x, y=y)
            self.buttons.append(btn)

        # Start shuffle countdown
        self.shuffle_timer = 4
        self.run_shuffle_countdown()
        
        # if game still running, schedule next spawn in 4 seconds (4000 ms)
        if self.game_running:
            self.root.after(4000, self.spawn_new_target)

    def check_number(self, num):
        """Handle button click"""
        if not self.game_running:
            return
        
        # Find the clicked button
        clicked_button = None
        for btn in self.buttons:
            if btn['text'] == str(num):
                clicked_button = btn
                break
        
        # If button not found or already disabled, ignore click
        if not clicked_button or clicked_button['state'] == 'disabled':
            return
        
        # Disable the clicked button immediately to prevent multiple clicks
        clicked_button.config(state='disabled', relief='sunken')
        
        if num == self.target:
            self.score += 10
            self.score_change_label.config(text="+10 CORRECT!", fg="green")
            clicked_button.config(bg="green", fg="white")
        else:
            self.score = max(0, self.score - 5)
            self.score_change_label.config(text="-5 WRONG!", fg="red")
            clicked_button.config(bg="red", fg="white")
        
        # Clear score change indicator after 1 second
        def clear_score_change():
            try:
                if hasattr(self, 'score_change_label') and self.score_change_label.winfo_exists():
                    self.score_change_label.config(text="")
            except:
                pass  # Widget was destroyed, ignore error
        self.root.after(1000, clear_score_change)
        
        self.update_labels()

    def run_shuffle_countdown(self):
        """Run shuffle countdown timer"""
        if not self.game_running:
            return
        
        if self.shuffle_timer > 0:
            self.shuffle_label.config(text=f"Numbers change in: {self.shuffle_timer}s", fg="purple")
            self.shuffle_timer -= 1
            self.root.after(1000, self.run_shuffle_countdown)
        else:
            self.shuffle_label.config(text="", fg="purple")

    def run_timer(self):
        """Countdown timer"""
        if self.time_left <= 0:
            self.end_game()
            return
        self.time_label.config(text=f"Time Left: {self.time_left}")
        self.time_left -= 1
        # call again after 1 second
        self.root.after(1000, self.run_timer)

    def end_game(self):
        """Stop game and save scores"""
        self.game_running = False
        
        # Clear all buttons safely
        for b in self.buttons:
            try:
                b.destroy()
            except:
                pass  # Button already destroyed
        self.buttons.clear()
        
        # Clear score change indicator and shuffle countdown
        try:
            self.score_change_label.config(text="")
            self.shuffle_label.config(text="")
        except:
            pass  # Widgets already destroyed
        
        # Show the message again
        try:
            self.board_message.place(relx=0.5, rely=0.5, anchor=tk.CENTER)
        except:
            pass  # Widget already destroyed

        db_success = save_to_database(self.player_name, self.score) if MYSQL_AVAILABLE else False
        file_success = save_to_file(self.player_name, self.score)

        messagebox.showinfo("Game Over",
                            f"Game Over!\nName: {self.player_name}\nScore: {self.score}\n\n"
                            f"Saved to Database: {'Yes' if db_success else 'No'}\n"
                            f"Saved to File: {'Yes' if file_success else 'No'}")

    def update_labels(self):
        self.score_label.config(text=f"Score: {self.score}")
        self.target_label.config(text=f"Target: {self.target}")

    def show_leaderboard(self):
        """Compose leaderboard message from DB and file"""
        db_scores = get_leaderboard_from_database() if MYSQL_AVAILABLE else []
        file_scores = get_leaderboard_from_file()

        parts = ["🏆 LEADERBOARD 🏆\n"]
        if db_scores:
            parts.append("📊 Database:\n")
            for i, (name, score) in enumerate(db_scores, 1):
                parts.append(f"{i}. {name} - {score}\n")
            parts.append("\n")
        if file_scores:
            parts.append("📁 File:\n")
            for i, (name, score) in enumerate(file_scores, 1):
                parts.append(f"{i}. {name} - {score}\n")
        if not db_scores and not file_scores:
            parts.append("No scores yet. Play a game to add scores!")

        messagebox.showinfo("Leaderboard", "".join(parts))


# ---------------- MAIN ----------------

if __name__ == "__main__":
    print("🎯 Number Sniper - Class 12 Project (fixed)")
    root = tk.Tk()
    app = NumberSniper(root)
    root.mainloop()
    print("Game closed. Thanks for playing!")

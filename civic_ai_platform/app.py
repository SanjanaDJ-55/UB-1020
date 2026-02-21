from flask import Flask, render_template, request, session, jsonify, redirect, send_from_directory
import sqlite3
import datetime
import requests
import json
import re
import os
import threading
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.secret_key = "supersecretkey_change_this"

DB = "complaints.db"
UPLOAD_FOLDER = "uploads"
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER

# ---------------- DATABASE ----------------

def init_db():
    conn = sqlite3.connect(DB)
    c = conn.cursor()

    c.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        gmail TEXT UNIQUE,
        password TEXT,
        role TEXT
    )
    """)

    c.execute("""
    CREATE TABLE IF NOT EXISTS complaints (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        gmail TEXT,
        description TEXT,
        category TEXT,
        priority TEXT,
        department TEXT,
        status TEXT DEFAULT 'Pending',
        created_at TEXT
    )
    """)

    # Add new columns if they don't exist yet
    try:
        c.execute("ALTER TABLE complaints ADD COLUMN location TEXT")
    except sqlite3.OperationalError:
        pass
    try:
        c.execute("ALTER TABLE complaints ADD COLUMN image_path TEXT")
    except sqlite3.OperationalError:
        pass
    try:
        c.execute("ALTER TABLE complaints ADD COLUMN image_analysis TEXT")
    except sqlite3.OperationalError:
        pass
    try:
        c.execute("ALTER TABLE complaints ADD COLUMN lat REAL")
    except sqlite3.OperationalError:
        pass
    try:
        c.execute("ALTER TABLE complaints ADD COLUMN lng REAL")
    except sqlite3.OperationalError:
        pass
    try:
        c.execute("ALTER TABLE users ADD COLUMN credits INTEGER DEFAULT 0")
    except sqlite3.OperationalError:
        pass

    conn.commit()
    conn.close()

init_db()

# ---------------- EMAIL VALIDATION ----------------

def is_valid_gmail(email):
    pattern = r'^[a-zA-Z0-9._%+-]+@gmail\.com$'
    return re.match(pattern, email)

# ---------------- LOCAL AI MODELS ----------------

try:
    from models import get_model_client
    # Initialize model client (Llama3:8b for text, LLaVA:7b for images)
    model_client = get_model_client()
    MODELS_AVAILABLE = True
except Exception as e:
    print(f"Warning: Could not initialize local models: {e}")
    print("App will continue but AI features may not work.")
    print("Make sure Ollama is running and models are installed.")
    model_client = None
    MODELS_AVAILABLE = False

def classify(description, image_path=None):
    """
    Classify a civic complaint using local Llama3:8b model.
    If image_path is provided, also uses LLaVA:7b for image analysis.
    
    Args:
        description: Text description of the complaint
        image_path: Optional path to uploaded image
        
    Returns:
        Dictionary with 'category', 'priority', and optionally 'image_analysis'
    """
    if not MODELS_AVAILABLE or model_client is None:
        # Fallback to keyword-based classification
        category = detect_category(description, None)
        return {"category": category, "priority": "Low"}
    
    try:
        if image_path:
            # Use both text and image analysis
            result = model_client.analyze_complaint_with_image(description, image_path)
            return {
                "category": result.get("category", "other"),
                "priority": result.get("priority", "Low"),
                "image_analysis": result.get("image_analysis", "")
            }
        else:
            # Use only text classification
            return model_client.classify_complaint(description)
    except Exception as e:
        print(f"Error in model classification: {e}")
        # Fallback to keyword-based classification
        category = detect_category(description, None)
        return {"category": category, "priority": "Low"}

def department_map(category):
    mapping = {
        "pothole": "Road Maintenance",
        "garbage": "Sanitation",
        "water leakage": "Water Supply",
        "drainage": "Urban Infrastructure",
        "traffic": "Traffic Control",
        "other": "General Department"
    }
    return mapping.get(category.lower(), "General Department")


def detect_category(description, ai_category):
    """
    Use simple keyword rules plus the AI-suggested category
    so that common complaints don't all show up as 'other'.
    """
    text = f"{(description or '').lower()} {(ai_category or '').lower()}"

    if "pothole" in text or "road" in text or "street" in text:
        return "pothole"
    if "garbage" in text or "trash" in text or "waste" in text or "dump" in text:
        return "garbage"
    if "water" in text and ("leak" in text or "leakage" in text or "pipe" in text or "supply" in text):
        return "water leakage"
    if "sewage" in text or "drain" in text or "drainage" in text:
        return "drainage"
    if "traffic" in text or "signal" in text or "congestion" in text or "jam" in text:
        return "traffic"

    if ai_category:
        return ai_category.lower()
    return "other"

# ---------------- ROUTES ----------------

@app.route("/uploads/<path:filename>")
def serve_upload(filename):
    """Serve uploaded complaint images"""
    return send_from_directory(app.config["UPLOAD_FOLDER"], filename, as_attachment=False)

@app.route("/api/chat", methods=["POST"])
def api_chat():
    """AI Assistant chatbot - uses Llama3:8b for intelligent responses"""
    if "gmail" not in session:
        return jsonify({"reply": "Please log in to use the AI Assistant."}), 401
    
    data = request.json
    message = (data.get("message") or "").strip()
    if not message:
        return jsonify({"reply": "Please type a message."}), 400
    
    m = message.lower().strip()
    # Fast fallback for common questions - instant response (no AI delay)
    if "who" in m and ("are" in m or "you" in m):
        return jsonify({"reply": "I am the AI Assistant for the Civic Intelligence Platform. I help citizens report and track civic complaints like potholes, garbage, water issues, drainage, and traffic."})
    if ("file" in m or "submit" in m) and ("complaint" in m or "report" in m):
        return jsonify({"reply": "Go to <b>Raise Complaint</b> in the navigation. Fill in location, optionally attach an image, and describe your issue. AI auto-classifies category and priority."})
    if "categor" in m or "report" in m or "types" in m:
        return jsonify({"reply": "Categories: <b>Pothole</b>, <b>Garbage</b>, <b>Water leakage</b>, <b>Drainage</b>, <b>Traffic</b>. The system auto-detects from your description."})
    if "priorit" in m:
        return jsonify({"reply": "Priority (Low/Medium/High) is auto-assigned by AI. If 5+ similar complaints exist, priority may be raised to High."})
    if "track" in m or "status" in m or "my complaint" in m:
        return jsonify({"reply": "Check <b>My Complaints</b> to see your submissions with status (Pending/Resolved) and priority."})
    # Admin-specific fast replies
    if session.get("role") == "admin" and ("resolve" in m or "complaint" in m or "admin" in m or ("how" in m and "work" in m)):
        if "resolve" in m:
            return jsonify({"reply": "In <b>All Complaints</b>, filter by status, then click <b>Resolve</b> on any complaint card to mark it resolved."})
        if "admin" in m or "work" in m:
            return jsonify({"reply": "Admin dashboard: <b>By Department</b>, <b>Issue Clusters</b>, <b>Unique Users</b>, <b>All Complaints</b>."})
    
    # For other questions, use AI (slower)
    if MODELS_AVAILABLE and model_client:
        try:
            reply = model_client.chat_assistant(message)
            if reply and "trouble" not in reply.lower() and "offline" not in reply.lower() and "couldn't process" not in reply.lower():
                return jsonify({"reply": reply})
        except Exception as e:
            print(f"Chat error: {e}")
    
    # Fallback when AI unavailable or returns error
    return jsonify({"reply": "For filing complaints, go to <b>Raise Complaint</b>. For tracking, use <b>My Complaints</b>. Ask about categories, priority, or how to get started."})

@app.route("/")
def home():
    return render_template("index.html")

# -------- REGISTER --------

@app.route("/register", methods=["POST"])
def register():
    data = request.json
    gmail = data.get("gmail")
    password = data.get("password")
    role = data.get("role")

    if not is_valid_gmail(gmail):
        return jsonify({"msg": "Only valid Gmail addresses allowed"}), 400

    hashed = generate_password_hash(password, method="pbkdf2:sha256")

    try:
        conn = sqlite3.connect(DB)
        c = conn.cursor()
        c.execute("INSERT INTO users (gmail,password,role) VALUES (?,?,?)",
                  (gmail, hashed, role))
        conn.commit()
        conn.close()
        return jsonify({"msg": "Registered"})
    except sqlite3.IntegrityError:
        return jsonify({"msg": "Gmail already exists"}), 400

# -------- LOGIN --------

@app.route("/login", methods=["POST"])
def login():
    data = request.json
    gmail = data.get("gmail")
    password = data.get("password")

    conn = sqlite3.connect(DB)
    c = conn.cursor()
    c.execute("SELECT * FROM users WHERE gmail=?", (gmail,))
    user = c.fetchone()
    conn.close()

    if user and check_password_hash(user[2], password):
        session["gmail"] = user[1]
        session["role"] = user[3]
        return jsonify({"role": user[3]})

    return jsonify({"msg": "Invalid credentials"}), 401

# -------- USER CREDITS --------

@app.route("/api/credits")
def user_credits():
    """Return the logged-in user's credits for genuine complaints."""
    if "gmail" not in session:
        return jsonify({"credits": 0}), 200
    conn = sqlite3.connect(DB)
    c = conn.cursor()
    credits = 0
    try:
        c.execute("SELECT credits FROM users WHERE gmail = ?", (session["gmail"],))
        row = c.fetchone()
        if row is not None and len(row) > 0:
            val = row[0]
            credits = int(val) if val is not None else 0
    except sqlite3.OperationalError:
        pass
    conn.close()
    return jsonify({"credits": credits})

# -------- SUBMIT COMPLAINT --------

@app.route("/submit", methods=["POST"])
def submit():
    if "gmail" not in session:
        return jsonify({"msg": "Unauthorized"}), 401

    description = request.form.get("description", "")
    location = request.form.get("location", "")
    lat = request.form.get("lat")
    lng = request.form.get("lng")
    try:
        lat = float(lat) if lat else None
    except (TypeError, ValueError):
        lat = None
    try:
        lng = float(lng) if lng else None
    except (TypeError, ValueError):
        lng = None

    # Optional image upload
    image_path = None
    image_file = request.files.get("image")
    if image_file and image_file.filename:
        os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
        filename = secure_filename(image_file.filename)
        save_path = os.path.join(app.config["UPLOAD_FOLDER"], filename)
        image_file.save(save_path)
        image_path = save_path

    # Classify using text + LLaVA image analysis when image is uploaded
    result = classify(description or "", image_path)
    category = detect_category(description, result.get("category"))
    department = department_map(category)
    
    # Store image analysis if available
    image_analysis = result.get("image_analysis", "")

    conn = sqlite3.connect(DB)
    c = conn.cursor()

    # Check for duplicate complaints from same user using AI
    # Get all complaints from this user with same category
    c.execute("""
        SELECT id, description, category, created_at FROM complaints 
        WHERE gmail = ? AND category = ?
        ORDER BY created_at DESC
    """, (session["gmail"], category))
    same_category_complaints = c.fetchall()
    
    duplicates_to_delete = []
    
    if same_category_complaints:
        desc_lower = description.lower().strip()
        
        # Use text similarity only for speed (AI duplicate check removed - was slow)
        for old_id, old_desc, old_cat, old_date in same_category_complaints:
                old_desc_lower = old_desc.lower().strip()
                
                # Exact match
                if desc_lower == old_desc_lower:
                    duplicates_to_delete.append(old_id)
                    continue
                
                # Text similarity check
                desc_words = set(desc_lower.split())
                old_words = set(old_desc_lower.split())
                if len(desc_words) > 0 and len(old_words) > 0:
                    overlap = len(desc_words & old_words) / max(len(desc_words), len(old_words))
                    if overlap > 0.75:  # 75% similarity threshold
                        duplicates_to_delete.append(old_id)
    
    # Delete duplicate complaints (keep only the newest one - which will be the one we're about to insert)
    deleted_count = 0
    if duplicates_to_delete:
        placeholders = ','.join(['?'] * len(duplicates_to_delete))
        c.execute(f"""
            DELETE FROM complaints 
            WHERE id IN ({placeholders})
        """, duplicates_to_delete)
        deleted_count = c.rowcount
        conn.commit()
        print(f"Deleted {deleted_count} duplicate complaint(s) for user {session['gmail']} in category {category}")

    c.execute("SELECT COUNT(*) FROM complaints WHERE category=?",
              (category,))
    count = c.fetchone()[0]

    priority = result.get("priority", "Low")
    if count >= 5 and priority != "High":
        priority = "High"

    # Insert the new complaint (include image_analysis, lat, lng)
    c.execute("""
    INSERT INTO complaints
    (gmail, description, category, priority, department, location, image_path, image_analysis, lat, lng, created_at)
    VALUES (?,?,?,?,?,?,?,?,?,?,?)
    """, (
        session["gmail"],
        description,
        category,
        priority,
        department,
        location,
        image_path,
        image_analysis if image_analysis else None,
        lat, lng,
        datetime.datetime.utcnow().isoformat()
    ))
    complaint_id = c.lastrowid
    conn.commit()
    conn.close()

    # Background: AI genuineness check and credit award
    def _check_genuineness_and_credit():
        try:
            if MODELS_AVAILABLE and model_client:
                is_genuine = model_client.check_genuineness(
                    description, has_image=bool(image_path), has_location=bool(lat and lng)
                )
                if is_genuine:
                    conn2 = sqlite3.connect(DB)
                    cur = conn2.cursor()
                    cur.execute(
                        "UPDATE users SET credits = COALESCE(credits, 0) + 1 WHERE gmail = ?",
                        (session["gmail"],)
                    )
                    conn2.commit()
                    conn2.close()
        except Exception as e:
            print(f"Genuineness check error: {e}")

    threading.Thread(target=_check_genuineness_and_credit, daemon=True).start()

    category_display = f"{category.title()} - {department}"
    response_data = {
        "category": category.title(),
        "category_display": category_display,
        "priority": priority
    }
    
    # Include image analysis if available
    if image_analysis:
        response_data["image_analysis"] = image_analysis
    
    # Inform about deleted duplicates
    if deleted_count > 0:
        response_data["duplicates_deleted"] = deleted_count
        response_data["message"] = f"Complaint submitted successfully. {deleted_count} duplicate complaint(s) were automatically removed."
    
    return jsonify(response_data)

# -------- MY COMPLAINTS --------

@app.route("/my_complaints")
def my_complaints():
    if "gmail" not in session:
        return jsonify([])

    conn = sqlite3.connect(DB)
    c = conn.cursor()
    c.execute("SELECT description, status, priority, category, department, gmail, image_path FROM complaints WHERE gmail=?",
              (session["gmail"],))
    rows = c.fetchall()
    conn.close()

    # Format response with username
    complaints = []
    for row in rows:
        complaints.append({
            "description": row[0],
            "status": row[1],
            "priority": row[2],
            "category": row[3],
            "department": row[4],
            "gmail": row[5],
            "image_path": row[6] if len(row) > 6 else None
        })
    
    return jsonify(complaints)

# -------- ANALYTICS --------

@app.route("/analytics")
def analytics():
    conn = sqlite3.connect(DB)
    c = conn.cursor()

    c.execute("SELECT COUNT(*) FROM complaints")
    total = c.fetchone()[0]

    c.execute("SELECT COUNT(*) FROM complaints WHERE status='Pending'")
    pending = c.fetchone()[0]

    c.execute("SELECT COUNT(*) FROM complaints WHERE status IN ('Approved', 'Resolved')")
    resolved = c.fetchone()[0]

    conn.close()

    return jsonify({
        "total": total,
        "pending": pending,
        "resolved": resolved,
        "approved": resolved  # backward compat for charts
    })

# -------- ADMIN: ALL COMPLAINTS --------

@app.route("/admin/complaints")
def admin_complaints():
    if "gmail" not in session or session.get("role") != "admin":
        return jsonify({"msg": "Unauthorized"}), 401

    priority = request.args.get("priority", "")
    status = request.args.get("status", "")

    conn = sqlite3.connect(DB)
    c = conn.cursor()

    query = """
        SELECT id, gmail, description, category, department, priority, status, location, image_path, image_analysis, created_at
        FROM complaints
        WHERE 1=1
    """
    params = []

    if priority:
        query += " AND priority = ?"
        params.append(priority)
    if status:
        query += " AND status = ?"
        params.append(status)

    query += " ORDER BY CASE priority WHEN 'High' THEN 1 WHEN 'Medium' THEN 2 ELSE 3 END, department, created_at DESC"

    c.execute(query, params)
    rows = c.fetchall()
    conn.close()

    complaints = []
    for r in rows:
        # Handle both old (9 cols) and new (11 cols) schema
        if len(r) >= 11:
            complaints.append({
                "id": r[0], "gmail": r[1], "description": r[2], "category": r[3],
                "department": r[4], "priority": r[5], "status": r[6], "location": r[7],
                "image_path": r[8], "image_analysis": r[9], "created_at": r[10]
            })
        else:
            complaints.append({
                "id": r[0], "gmail": r[1], "description": r[2], "category": r[3],
                "department": r[4], "priority": r[5], "status": r[6], "location": r[7],
                "image_path": None, "image_analysis": None, "created_at": r[8]
            })

    return jsonify(complaints)

# -------- ADMIN: DASHBOARD (by dept, by user, issue clusters) --------

@app.route("/admin/dashboard")
def admin_dashboard():
    """Admin dashboard: departments, issue clusters (importance), unique users"""
    if "gmail" not in session or session.get("role") != "admin":
        return jsonify({"msg": "Unauthorized"}), 401
    
    conn = sqlite3.connect(DB)
    c = conn.cursor()
    
    # By department
    c.execute("""
        SELECT department, COUNT(*) as cnt, 
               SUM(CASE WHEN status='Pending' THEN 1 ELSE 0 END) as pending,
               SUM(CASE WHEN status IN ('Resolved','Approved') THEN 1 ELSE 0 END) as resolved
        FROM complaints
        GROUP BY department
        ORDER BY cnt DESC
    """)
    departments = [{"department": r[0], "count": r[1], "pending": r[2], "resolved": r[3]} for r in c.fetchall()]
    
    # Issue clusters: same location + category (multiple people complaining)
    c.execute("""
        SELECT location, category, department, COUNT(*) as cnt,
               GROUP_CONCAT(DISTINCT gmail) as complainers,
               GROUP_CONCAT(id) as ids,
               MIN(created_at) as first_at,
               MAX(created_at) as last_at
        FROM complaints
        WHERE location IS NOT NULL AND location != ''
        GROUP BY LOWER(TRIM(location)), LOWER(category), department
        HAVING cnt > 1
        ORDER BY cnt DESC
    """)
    issue_clusters = []
    for r in c.fetchall():
        cnt = r[3]
        priority = "High" if cnt >= 5 else ("Medium" if cnt >= 3 else "Low")
        importance_pct = min(100, cnt * 20)  # 1=20%, 2=40%, 3=60%, 4=80%, 5+=100%
        issue_clusters.append({
            "location": r[0], "category": r[1], "department": r[2], "complaint_count": cnt,
            "complainers": (r[4] or "").split(","), "ids": (r[5] or "").split(","),
            "first_at": r[6], "last_at": r[7], "priority": priority,
            "importance_percent": importance_pct
        })
    
    # Unique users with their complaints
    c.execute("""
        SELECT gmail, COUNT(*) as complaint_count,
               GROUP_CONCAT(id) as ids,
               GROUP_CONCAT(description) as descriptions,
               GROUP_CONCAT(category) as categories,
               GROUP_CONCAT(status) as statuses
        FROM complaints
        GROUP BY gmail
        ORDER BY complaint_count DESC
    """)
    users_with_complaints = []
    for r in c.fetchall():
        users_with_complaints.append({
            "gmail": r[0], "complaint_count": r[1],
            "ids": (r[2] or "").split(","),
            "descriptions": (r[3] or "").split(","),
            "categories": (r[4] or "").split(","),
            "statuses": (r[5] or "").split(",")
        })
    
    # Get full complaint details per user for display
    try:
        c.execute("""
            SELECT id, gmail, description, category, department, priority, status, location, image_path, image_analysis, created_at
            FROM complaints
            ORDER BY gmail, created_at DESC
        """)
    except sqlite3.OperationalError:
        c.execute("""
            SELECT id, gmail, description, category, department, priority, status, location, image_path, created_at
            FROM complaints
            ORDER BY gmail, created_at DESC
        """)
    
    all_complaints = []
    for r in c.fetchall():
        if len(r) >= 11:
            all_complaints.append({
                "id": r[0], "gmail": r[1], "description": r[2], "category": r[3],
                "department": r[4], "priority": r[5], "status": r[6], "location": r[7],
                "image_path": r[8], "image_analysis": r[9], "created_at": r[10]
            })
        else:
            all_complaints.append({
                "id": r[0], "gmail": r[1], "description": r[2], "category": r[3],
                "department": r[4], "priority": r[5], "status": r[6], "location": r[7],
                "image_path": r[8] if len(r) > 8 else None, "image_analysis": None,
                "created_at": r[9] if len(r) > 9 else r[8]
            })
    
    conn.close()
    
    return jsonify({
        "departments": departments,
        "issue_clusters": issue_clusters,
        "unique_users": users_with_complaints,
        "complaints": all_complaints
    })

# -------- ADMIN: AI IMAGE ANALYSIS --------

@app.route("/admin/analyze_image/<int:complaint_id>", methods=["POST"])
def admin_analyze_image(complaint_id):
    """On-demand AI image analysis for a complaint using LLaVA:7b"""
    if "gmail" not in session or session.get("role") != "admin":
        return jsonify({"msg": "Unauthorized"}), 401
    
    conn = sqlite3.connect(DB)
    c = conn.cursor()
    c.execute("SELECT image_path, description, category FROM complaints WHERE id = ?", (complaint_id,))
    row = c.fetchone()
    conn.close()
    
    if not row or not row[0]:
        return jsonify({"msg": "No image found for this complaint", "image_analysis": None}), 404
    
    image_path, description, category = row[0], row[1], row[2]
    # Resolve path - try multiple variants (relative to app root, cwd, or as-is)
    candidates = []
    if image_path:
        path_norm = image_path.replace("\\", os.sep)
        candidates.append(os.path.join(app.root_path, path_norm))
        candidates.append(os.path.normpath(os.path.join(app.root_path, path_norm)))
        if not os.path.isabs(path_norm):
            candidates.append(os.path.join(os.getcwd(), path_norm))
        candidates.append(image_path)
    for p in candidates:
        if p and os.path.exists(p):
            image_path = p
            break
    
    if not image_path or not os.path.exists(image_path):
        return jsonify({"msg": "Image file not found", "image_analysis": None}), 404
    
    if MODELS_AVAILABLE and model_client:
        try:
            analysis = model_client.analyze_image(image_path, 
                question=f"Analyze this civic complaint image. Describe: 1) What issue is visible? 2) Severity (Low/Medium/High)? 3) Any relevant details. Complaint context: {description or 'N/A'}, Category: {category or 'N/A'}.")
            
            # Detect error responses from analyze_image
            if analysis and (analysis.startswith("Error") or analysis.startswith("Image ") or "Ollama" in analysis or "not reachable" in analysis or "not accessible" in analysis):
                return jsonify({"msg": analysis, "image_analysis": None}), 500
            
            # Save to DB
            conn = sqlite3.connect(DB)
            c = conn.cursor()
            try:
                c.execute("UPDATE complaints SET image_analysis = ? WHERE id = ?", (analysis, complaint_id))
                conn.commit()
            except sqlite3.OperationalError:
                pass
            conn.close()
            
            return jsonify({"image_analysis": analysis, "ok": True})
        except Exception as e:
            print(f"Image analysis error: {e}")
            return jsonify({"msg": str(e), "image_analysis": None}), 500
    
    return jsonify({"msg": "AI models not available", "image_analysis": None}), 503

# -------- ADMIN: RESOLVE COMPLAINT --------

@app.route("/admin/resolve/<int:complaint_id>", methods=["POST"])
def admin_resolve(complaint_id):
    if "gmail" not in session or session.get("role") != "admin":
        return jsonify({"msg": "Unauthorized"}), 401

    conn = sqlite3.connect(DB)
    c = conn.cursor()
    c.execute("UPDATE complaints SET status = 'Resolved' WHERE id = ?", (complaint_id,))
    conn.commit()
    conn.close()

    return jsonify({"ok": True, "status": "Resolved"})

# -------- LOGOUT --------

@app.route("/logout")
def logout():
    session.clear()
    return redirect("/")

# -------- ADMIN: CLEAN DUPLICATES --------

@app.route("/admin/clean_user_duplicates", methods=["POST"])
def admin_clean_user_duplicates():
    """Clean up duplicates for a specific user - keep only first submission per category"""
    if "gmail" not in session or session.get("role") != "admin":
        return jsonify({"msg": "Unauthorized"}), 401
    
    data = request.json
    target_user = data.get("username") or data.get("gmail")
    
    if not target_user:
        return jsonify({"msg": "Username required"}), 400
    
    conn = sqlite3.connect(DB)
    c = conn.cursor()
    
    # Get all complaints from this user, ordered by category and creation date (oldest first)
    c.execute("""
        SELECT id, description, category, created_at 
        FROM complaints 
        WHERE gmail = ?
        ORDER BY category, created_at ASC
    """, (target_user,))
    all_complaints = c.fetchall()
    
    if not all_complaints:
        conn.close()
        return jsonify({"msg": f"No complaints found for user {target_user}"})
    
    # Group by category and keep only the first (oldest) one in each category
    category_first = {}  # category -> (id, description, created_at)
    duplicates_to_delete = []
    
    for complaint_id, desc, category, created_at in all_complaints:
        if category not in category_first:
            # First complaint in this category - keep it
            category_first[category] = (complaint_id, desc, created_at)
        else:
            # Duplicate in same category - mark for deletion
            duplicates_to_delete.append(complaint_id)
    
    # Delete duplicates
    deleted_count = 0
    if duplicates_to_delete:
        placeholders = ','.join(['?'] * len(duplicates_to_delete))
        c.execute(f"""
            DELETE FROM complaints 
            WHERE id IN ({placeholders})
        """, duplicates_to_delete)
        deleted_count = c.rowcount
        conn.commit()
    
    conn.close()
    
    return jsonify({
        "msg": f"Cleaned up {deleted_count} duplicate complaint(s) for user {target_user}. Kept {len(category_first)} original complaint(s).",
        "deleted_count": deleted_count,
        "kept_count": len(category_first),
        "user": target_user
    })

@app.route("/admin/clean_duplicates", methods=["POST"])
def admin_clean_duplicates():
    """Admin endpoint to manually clean up duplicate complaints"""
    if "gmail" not in session or session.get("role") != "admin":
        return jsonify({"msg": "Unauthorized"}), 401
    
    conn = sqlite3.connect(DB)
    c = conn.cursor()
    
    # Get all complaints grouped by user
    c.execute("""
        SELECT id, gmail, description, created_at 
        FROM complaints 
        ORDER BY gmail, created_at DESC
    """)
    all_complaints = c.fetchall()
    
    duplicates_to_delete = []
    user_complaints = {}
    
    # Group complaints by user
    for complaint_id, gmail, description, created_at in all_complaints:
        if gmail not in user_complaints:
            user_complaints[gmail] = []
        user_complaints[gmail].append((complaint_id, description, created_at))
    
    # Find duplicates for each user
    for gmail, complaints in user_complaints.items():
        if len(complaints) <= 1:
            continue
        
        # Compare each complaint with others from same user
        for i, (id1, desc1, date1) in enumerate(complaints):
            desc1_lower = desc1.lower().strip()
            desc1_words = set(desc1_lower.split())
            
            for j, (id2, desc2, date2) in enumerate(complaints[i+1:], start=i+1):
                desc2_lower = desc2.lower().strip()
                
                # Exact match
                if desc1_lower == desc2_lower:
                    # Keep the newer one, delete the older
                    if date1 < date2:
                        duplicates_to_delete.append(id1)
                    else:
                        duplicates_to_delete.append(id2)
                    continue
                
                # Similarity check (70% word overlap)
                desc2_words = set(desc2_lower.split())
                if len(desc1_words) > 0 and len(desc2_words) > 0:
                    overlap = len(desc1_words & desc2_words) / max(len(desc1_words), len(desc2_words))
                    if overlap > 0.7:
                        # Keep the newer one, delete the older
                        if date1 < date2:
                            duplicates_to_delete.append(id1)
                        else:
                            duplicates_to_delete.append(id2)
    
    # Remove duplicates from list (in case same ID appears multiple times)
    duplicates_to_delete = list(set(duplicates_to_delete))
    
    # Delete duplicates
    deleted_count = 0
    if duplicates_to_delete:
        placeholders = ','.join(['?'] * len(duplicates_to_delete))
        c.execute(f"""
            DELETE FROM complaints 
            WHERE id IN ({placeholders})
        """, duplicates_to_delete)
        deleted_count = c.rowcount
        conn.commit()
    
    conn.close()
    
    return jsonify({
        "msg": f"Cleaned up {deleted_count} duplicate complaint(s)",
        "deleted_count": deleted_count
    })

# ---------------- RUN SERVER ----------------

if __name__ == "__main__":
    print("\n" + "=" * 60)
    print("Starting Civic AI Platform...")
    print("=" * 60)
    print("\n✅ Flask app is starting...")
    print("✅ Open your browser and go to: http://localhost:5000")
    print("✅ Or: http://127.0.0.1:5000")
    print("\n⚠️  Make sure you're using http:// NOT file://")
    print("=" * 60 + "\n")
    app.run(debug=True, host='127.0.0.1', port=5000)
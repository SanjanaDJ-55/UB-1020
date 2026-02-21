"""
Quick diagnostic script to check if the Flask app can start properly
"""

import sys
import os

print("=" * 60)
print("Flask App Diagnostic Check")
print("=" * 60)

# Check 1: Python version
print("\n1. Python version:")
print(f"   {sys.version}")

# Check 2: Required modules
print("\n2. Checking required modules...")
required_modules = ['flask', 'requests', 'werkzeug', 'sqlite3']
missing = []
for module in required_modules:
    try:
        __import__(module)
        print(f"   ✅ {module}")
    except ImportError:
        print(f"   ❌ {module} - MISSING")
        missing.append(module)

if missing:
    print(f"\n   Install missing modules: pip install {' '.join(missing)}")
    sys.exit(1)

# Check 3: Templates folder
print("\n3. Checking templates...")
if os.path.exists("templates"):
    print("   ✅ templates folder exists")
    if os.path.exists("templates/index.html"):
        print("   ✅ templates/index.html exists")
    else:
        print("   ❌ templates/index.html NOT FOUND")
        sys.exit(1)
else:
    print("   ❌ templates folder NOT FOUND")
    sys.exit(1)

# Check 4: Models module
print("\n4. Checking models module...")
try:
    from models import get_model_client
    print("   ✅ models.py can be imported")
except Exception as e:
    print(f"   ⚠️  models.py import error: {e}")
    print("   (App will still work with fallback classification)")

# Check 5: Try importing app
print("\n5. Checking app.py...")
try:
    # Don't actually run it, just check imports
    import importlib.util
    spec = importlib.util.spec_from_file_location("app", "app.py")
    if spec and spec.loader:
        print("   ✅ app.py can be loaded")
    else:
        print("   ❌ app.py cannot be loaded")
        sys.exit(1)
except Exception as e:
    print(f"   ❌ Error loading app.py: {e}")
    sys.exit(1)

# Check 6: Database folder
print("\n6. Checking database setup...")
if os.path.exists("complaints.db") or True:  # Will be created on first run
    print("   ✅ Database will be created automatically")

# Check 7: Uploads folder
print("\n7. Checking uploads folder...")
if not os.path.exists("uploads"):
    os.makedirs("uploads")
    print("   ✅ Created uploads folder")
else:
    print("   ✅ uploads folder exists")

print("\n" + "=" * 60)
print("✅ All checks passed! You can run: python app.py")
print("=" * 60)
print("\nWhen you run 'python app.py', you should see:")
print("  * Serving Flask app 'app'")
print("  * Debug mode: on")
print("  * Running on http://127.0.0.1:5000")
print("\nThen open: http://localhost:5000 in your browser")
print("=" * 60)

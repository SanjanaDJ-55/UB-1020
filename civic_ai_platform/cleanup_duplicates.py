"""
Cleanup script to remove duplicate complaints for a specific user
Keeps only the FIRST submission per category, deletes all duplicates
"""

import sqlite3
import sys

DB = "complaints.db"

def clean_user_duplicates(username):
    """Clean up duplicates for a specific user - keep only first submission per category"""
    
    conn = sqlite3.connect(DB)
    c = conn.cursor()
    
    # Get all complaints from this user, ordered by category and creation date
    c.execute("""
        SELECT id, description, category, created_at, gmail
        FROM complaints 
        WHERE gmail = ?
        ORDER BY category, created_at ASC
    """, (username,))
    all_complaints = c.fetchall()
    
    if not all_complaints:
        print(f"No complaints found for user: {username}")
        conn.close()
        return
    
    print(f"\nFound {len(all_complaints)} complaint(s) for user: {username}")
    print("=" * 60)
    
    # Group by category and keep only the first (oldest) one in each category
    category_first = {}  # category -> (id, description, created_at)
    duplicates_to_delete = []
    
    for complaint_id, desc, category, created_at, gmail in all_complaints:
        if category not in category_first:
            # First complaint in this category - keep it
            category_first[category] = (complaint_id, desc, created_at)
            print(f"\n✅ KEEPING (First in '{category}' category):")
            print(f"   ID: {complaint_id}")
            print(f"   Description: {desc[:60]}...")
            print(f"   Created: {created_at}")
        else:
            # Duplicate in same category - mark for deletion
            duplicates_to_delete.append(complaint_id)
            print(f"\n❌ DELETING (Duplicate in '{category}' category):")
            print(f"   ID: {complaint_id}")
            print(f"   Description: {desc[:60]}...")
            print(f"   Created: {created_at}")
    
    print("\n" + "=" * 60)
    print(f"Summary:")
    print(f"  Total complaints: {len(all_complaints)}")
    print(f"  Keeping (first per category): {len(category_first)}")
    print(f"  Deleting (duplicates): {len(duplicates_to_delete)}")
    print("=" * 60)
    
    if not duplicates_to_delete:
        print("\nNo duplicates found. Nothing to delete.")
        conn.close()
        return
    
    # Confirm deletion
    response = input(f"\nDelete {len(duplicates_to_delete)} duplicate complaint(s)? (yes/no): ")
    if response.lower() != 'yes':
        print("Cancelled. No complaints were deleted.")
        conn.close()
        return
    
    # Delete duplicates
    placeholders = ','.join(['?'] * len(duplicates_to_delete))
    c.execute(f"""
        DELETE FROM complaints 
        WHERE id IN ({placeholders})
    """, duplicates_to_delete)
    deleted_count = c.rowcount
    conn.commit()
    conn.close()
    
    print(f"\n✅ Successfully deleted {deleted_count} duplicate complaint(s)")
    print(f"✅ Kept {len(category_first)} original complaint(s)")

if __name__ == "__main__":
    if len(sys.argv) > 1:
        username = sys.argv[1]
    else:
        username = input("Enter username (gmail) to clean duplicates for: ").strip()
    
    if not username:
        print("Error: Username required")
        sys.exit(1)
    
    clean_user_duplicates(username)

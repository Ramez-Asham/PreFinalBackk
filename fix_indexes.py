#!/usr/bin/env python
import os
import sys
from pathlib import Path
import django

# Add the smart directory to the path (relative to this script)
BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR / 'smart'))

# Setup Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'smart.settings')
django.setup()

from mongoengine import connection
from users.models import DependentProfile

# Get the MongoDB client and collection directly
db = connection.get_db()
collection = db['dependent_profiles']

# Drop all indexes except the default _id_ index
print("Dropping old indexes...")
try:
    indexes = list(collection.list_indexes())
    for index_info in indexes:
        index_name = index_info['name']
        if index_name != '_id_':
            collection.drop_index(index_name)
            print(f"  Dropped: {index_name}")
except Exception as e:
    print(f"  Error dropping indexes: {e}")

# Now ensure new indexes are created
print("\nCreating new indexes...")
try:
    DependentProfile.ensure_indexes()
    print("  Indexes created successfully")
except Exception as e:
    print(f"  Error creating indexes: {e}")

# List all current indexes
print("\nCurrent indexes:")
try:
    for index_info in collection.list_indexes():
        print(f"  {index_info['name']}: {index_info['key']}, unique={index_info.get('unique', False)}")
except Exception as e:
    print(f"  Error listing indexes: {e}")

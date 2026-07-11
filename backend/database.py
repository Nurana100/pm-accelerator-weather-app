"""
Database setup. Uses SQLite via SQLAlchemy.

Note on Row Level Security (RLS):
This app intentionally does NOT segment data by user account / RLS.
Per spec, any user can READ, UPDATE, or DELETE any record in the table -
there is no ownership column and no per-user filtering anywhere in the
queries below. This is a deliberate design choice, not an oversight.
"""
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()

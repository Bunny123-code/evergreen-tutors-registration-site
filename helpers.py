from flask import g, request, redirect, session, url_for
from functools import wraps
import sqlite3, uuid, os
from werkzeug.security import generate_password_hash
from werkzeug.utils import secure_filename
from dotenv import load_dotenv


load_dotenv()

DATA_DIR = os.environ.get("DATA_DIR", "/app/data")

# Public demo: no login required. Only set this on the demo service.
DEMO_MODE = os.environ.get("DEMO_MODE") == "true"


def login_required(f):
    """
    Decorate routes to require login.

    https://flask.palletsprojects.com/en/latest/patterns/viewdecorators/
    """

    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not DEMO_MODE and session.get("admin_id") is None:
            return redirect(url_for("admin_login"))
        return f(*args, **kwargs)

    return decorated_function


def dict_factory(cursor, row):

    columns = [col_name[0] for col_name in cursor.description]
    return dict(zip(columns, row))


def get_db():
    
    # Connect database
    # Make sure the data directory exists (it is missing on a fresh deploy)
    os.makedirs(DATA_DIR, exist_ok=True)
    db_path = os.path.join(DATA_DIR, "students.db")
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row

    return conn


def init_db():
    db = get_db()

    # Create students table
    db.execute(""" 
        
        CREATE TABLE IF NOT EXISTS students  (
            id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT UNIQUE,
            name TEXT NOT NULL,
            father_name TEXT NOT NULL,
            cnic_number TEXT NOT NULL UNIQUE,
            address TEXT NOT NULL,
            caste TEXT NOT NULL,
            photo_filename TEXT NOT NULL UNIQUE
        )

    """)
        
    db.commit()

    # Create admins table
    db.execute(""" 
        CREATE TABLE IF NOT EXISTS admins (
            id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT UNIQUE,
            username TEXT NOT NULL UNIQUE,
            hash TEXT NOT NULL
        )
    """)

    db.commit()

    # Create tokens table 
    db.execute(""" 
        CREATE TABLE IF NOT EXISTS tokens (
            id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT UNIQUE,
            token TEXT NOT NULL UNIQUE
        )
    """)

    db.commit()

    # Create the first admin from ADMIN_USERNAME / ADMIN_PASSWORD if there are none yet
    username = os.environ.get("ADMIN_USERNAME")
    password = os.environ.get("ADMIN_PASSWORD")
    if username and password and not db.execute("SELECT 1 FROM admins LIMIT 1").fetchone():
        db.execute("INSERT INTO admins (username, hash) VALUES (?, ?)", (username, generate_password_hash(password)))
        db.commit()

    db.close()



def get_unique_filename(ext):
    return f"{uuid.uuid4().hex}.{ext.lower()}"



def extract_file_extension(filename):
    if "." in filename:
        return filename.rsplit(".", 1)[1].lower()
    
    return ""


def is_valid_filetype(header, ext):
    if ext not in {"png", "jpg", "jpeg"}:
        return False
    
    return (ext == "png" and header.startswith(b"\x89PNG\r\n\x1a\n")) or (ext in {"jpg", "jpeg"} and header.startswith(b"\xff\xd8\xff"))



def contains_only_alphabets(string):
    string_list = string.strip().split(" ")

    for s in string_list:
        if not s.strip().isalpha():
            return False

    return True



def validate_data(name, father_name, cnic_number, caste, address):

        if not name:
            return {"is_valid": False, "category": "name", "message": "Name is required"}

        if not father_name:
            return {"is_valid": False, "category": "father-name", "message": "Father name is required"}

        if not cnic_number:
            return {"is_valid": False, "message": "CNIC number is required"}


        if not caste:
            return {"is_valid": False, "category": "caste", "message": "Caste is required"}

        if not address:
            return {"is_vald": False, "category": "address", "message": "Address is required"}

        if not contains_only_alphabets(name):
            return {"is_valid": False, "category": "name", "message": "Invalid student name"}


        if not contains_only_alphabets(father_name):
            return {"is_valid": False, "category": "father-name", "message": "Invalid father name"}

        if len(cnic_number) != 13:
            return {"is_valid": False, "category": "cnic-number", "message": "Invalid CNIC number"}

        try:
            int(cnic_number)
        except ValueError:
            return {"is_valid": False, "category": "cnic-number", "message": "Invalid CNIC number"}


        if not contains_only_alphabets(caste):
            return {"is_valid": False, "category": "caste", "message": "Invalid caste"}

        if not contains_only_alphabets(address):
            return {"is_valid": False, "category": "address", "message": "Invalid address"}

        return {"is_valid": True, "category": None, "message": None}




def validate_photo_file(photo_file):

        if not photo_file or photo_file.filename == "":
            return {"is_valid": False, "message": "Student photo not uploaded"}


        filename = secure_filename(photo_file.filename)

        ext = extract_file_extension(filename)

        header = photo_file.read(8)
        photo_file.seek(0)   
        
        if not is_valid_filetype(header, ext):  
            return {"is_valid": False, "message": "File must be PNG, JPG, or JPEG"}      

        return {"is_valid": True, "filename": filename, "ext": ext}


def is_valid_view_token(token):
    db = get_db()
    row = db.execute(""" SELECT * FROM tokens WHERE token = ? """, (token,)).fetchone()
    db.close()
    if not row:
        return False

    return True

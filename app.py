from flask import Flask, flash, redirect, render_template, request, session, jsonify, url_for, send_from_directory, abort
from flask_session import Session
from helpers import DATA_DIR, DEMO_MODE, login_required, get_db, init_db,  get_unique_filename, validate_photo_file, validate_data, is_valid_view_token
import sqlite3, os, secrets
from werkzeug.security import check_password_hash, generate_password_hash
from datetime import timedelta
from dotenv import load_dotenv


load_dotenv()


# Configure Application
app = Flask(__name__)


# Config upload folder
app.config["MAX_CONTENT_LENGTH"] = 1 * 1024 * 1024


app.config["UPLOAD_FOLDER"] = os.path.join(DATA_DIR, "uploads")


# Configure session to use filesystem (instead of signed cookies)
app.config["SESSION_PERMANENT"] = True
app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(days=1)
app.config["SESSION_TYPE"] = "filesystem"
app.config["SESSION_FILE_DIR"] = os.path.join(os.path.dirname(os.path.abspath(__file__)), "flask_session")
app.config["SECRET_KEY"] = os.environ.get("SECRET_SESSION_KEY")

Session(app)


@app.before_request
def demo_auto_login():
    """On the demo, every visitor is signed in, so all admin controls show"""
    if DEMO_MODE:
        session["admin_id"] = "demo"


@app.after_request
def after_request(response):
    """Ensure responses aren't cached"""
    response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    response.headers["Expires"] = 0
    response.headers["Pragma"] = "no-cache"
    return response


# Create tables 
init_db()


@app.errorhandler(413)
def file_too_large(e):
    return jsonify({"redirect": False, "error": {"category": "photo", "message": "File is too large!"}}), 413


@app.route("/photos/<filename>")
@login_required
def get_uploaded_photo(filename):
    return send_from_directory(app.config["UPLOAD_FOLDER"], filename)




# Handle view feature
@app.route("/view/<token>")
def view(token):
    if not is_valid_view_token(token):
        abort(404)

    db = get_db()
    students = db.execute(""" SELECT * FROM students """).fetchall()
    db.close()

    return render_template("index.html", students=students, token=token)


@app.route("/view/<token>/photos/<filename>")
def view_photo(token, filename):
    if not is_valid_view_token(token):
        abort(404)

    return send_from_directory(app.config["UPLOAD_FOLDER"], filename)



@app.route("/validate-photo", methods=["POST"])
@login_required
def validate_photo():
    photo_file = request.files.get("photo")
    result = validate_photo_file(photo_file)

    if not result["is_valid"]:
        return jsonify({"ok": False, "message": result["message"]}), 400

    return jsonify({"ok": True})



@app.route("/")
@login_required
def index():
    db = get_db()
    students = db.execute(""" SELECT * FROM students """).fetchall()
    db.close()
    return render_template("index.html", students=students)



@app.route("/add", methods=["GET", "POST"])
@login_required
def add():

    if request.method == "POST":

        photo_file = request.files.get("photo")
        name = request.form.get("student-name").strip()
        father_name = request.form.get("father-name").strip()
        cnic_number = request.form.get("cnic-number").strip()
        caste = request.form.get("caste").strip()
        address = request.form.get("address").strip()        


        # Validate photo upload
        photo_validation = validate_photo_file(photo_file)
        if not photo_validation["is_valid"]:
            return jsonify({"redirect": False, "error": {"category": "photo", "message": photo_validation["message"]}}), 400


        # Validate student data
        data_validation = validate_data(name, father_name, cnic_number, caste, address)
        if not data_validation["is_valid"]:
            return jsonify({"redirect": False, "error": {"category": data_validation["category"], "message": data_validation["message"]}}), 400


        db = get_db()
        student = db.execute(""" SELECT * FROM STUDENTS WHERE cnic_number = ? """, (cnic_number,)).fetchall()
        db.close()


        # Check if student already exists
        if student:
            flash("This student is already registered!", "failure")
            return jsonify({"redirect": url_for("add")}), 400        


        # Create the folder if not exists
        os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

        # Save the file in uploads folder
        unique_filename = get_unique_filename(photo_validation["ext"])
        photo_file.save(os.path.join(app.config["UPLOAD_FOLDER"], unique_filename))

        db = get_db()
        db.execute(""" INSERT INTO students (name, father_name, cnic_number, caste, address, photo_filename) VALUES (?, ?, ?, ?, ?, ?) """, (name, father_name, cnic_number, caste, address, unique_filename))
        db.commit()
        db.close()

        flash("Student registered successfully!", "success")
        return jsonify({"redirect": url_for("index")}), 200

    else:
        return render_template("add.html")




@app.route("/delete", methods=["GET", "POST"])
@login_required
def delete():

    if request.method == "POST":
        student_id = request.form.get("delete-student-id")


        db = get_db()

        photo_filename = db.execute(""" SELECT photo_filename FROM students WHERE id = ?""", (student_id,)).fetchone()[0]  
        db.execute(""" DELETE FROM students WHERE id = ?""", (student_id,))
        db.commit()
        db.close()

        os.remove(os.path.join(app.config["UPLOAD_FOLDER"], photo_filename))

        flash("Student deleted successfully!", "success")
        return redirect("/")
    else:
        return redirect("/")




@app.route("/edit", methods=["GET", "POST"])
@login_required
def edit():

    if request.method == "POST":
        photo_file = request.files.get("photo")
        name = request.form.get("student-name")
        father_name = request.form.get("father-name")
        cnic_number = request.form.get("cnic-number")
        caste = request.form.get("caste")
        address = request.form.get("address")
        student_id = request.form.get("edit-student-id")

        db = get_db()        

        if photo_file and photo_file.filename:
            # Validate photo upload 
            photo_validation = validate_photo_file(photo_file)
            if not photo_validation["is_valid"]:
                return jsonify({"redirect": False, "error": {"category": "photo", "message": photo_validation["message"]}}), 400


            # Delete old file         
            old_filename = db.execute(""" SELECT photo_filename FROM students WHERE id = ?""", (student_id,)).fetchone()[0]
            os.remove(os.path.join(app.config["UPLOAD_FOLDER"], old_filename))
            
            # Update filename in database
            db.execute(""" UPDATE students set photo_filename = ? WHERE id = ? """, (get_unique_filename(photo_validation["ext"]), student_id))
            db.commit()



        # Validate student data
        data_validation = validate_data(name, father_name, cnic_number, caste, address)
        if not data_validation["is_valid"]:
            return jsonify({"redirect": False, "error": {"category": data_validation["category"], "message": data_validation["message"]}}), 400

        db.execute(""" UPDATE students set name = ?, father_name = ?, cnic_number = ?, caste = ?, address = ? WHERE id = ?""", (name, father_name, cnic_number, caste, address, student_id))
        db.commit()
        
        db.close()


        flash("Student info updated successfully!", "success")
        return jsonify({"redirect": url_for("index")}), 200
    else: 
        return redirect("/")




@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():

    # The demo has no login, so go straight to the dashboard
    if DEMO_MODE:
        return redirect(url_for("index"))

    # Forget any admin_id 
    session.clear()

    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")

        if not username:
            return jsonify({"redirect": False, "error": {"category": "username", "message": "Username not provided"}}), 400 

        if not password:
            return jsonify({"redirect": False, "error": {"category": "password", "message": "Password not provided"}}), 400 


        admin = False

        db = get_db()
        row = db.execute(""" SELECT * FROM admins WHERE username = ?""", (username, )).fetchone()
        db.close()

        if not row:
            return jsonify({"redirect": False, "error": {"category": "username", "message": "Invalid username"}}), 400

        if not check_password_hash(row["hash"], password):
            return jsonify({"redirect": False, "error": {"category": "password", "message": "Invalid password"}}), 400

        # Rememer which user has logged in
        session["admin_id"] = row["id"]


        return jsonify({"redirect": url_for("index")}), 200

    else:
        return render_template("admin/login.html")




@app.route("/logout")
def logout():
    """Log user out"""

    # Forget any admin_id
    session.clear()

    # Redirect user to login form
    return redirect(url_for("admin_login"))



@app.route("/generate-link", methods=["GET", "POST"])
@login_required
def generate_link():
    db = get_db()  
    
    if request.method == "POST":

        token = secrets.token_urlsafe(32)
        
 
        db.execute(""" INSERT INTO tokens (token) VALUES (?) """, (token, ))
        db.commit()
        db.close()

        return redirect(url_for("generate_link"))
    else:
        row = db.execute(""" SELECT * FROM tokens LIMIT 1 """).fetchone()
        db.close()

        if not row:
            return render_template("generate_link.html")

        view_url = url_for("view", token=row["token"], _external=True)
        return render_template("generate_link.html", view_url=view_url)


@app.route("/revoke-link", methods=["GET", "POST"])
@login_required
def revoke_link():
    if request.method == "POST":
        db = get_db()   
        db.execute(""" DELETE FROM tokens """)
        db.commit()
        db.close()

        flash("View link revoked successfully!", "success")
        return redirect(url_for('generate_link'))
    else:
        abort(404)
    
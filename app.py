import os
from functools import wraps
from flask import Flask, request, redirect, url_for, session, flash, render_template_string
import mysql.connector
from mysql.connector import Error

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-this-before-deployment")

DB_CONFIG = {
    "host": os.environ.get("DB_HOST", ""),
    "port": int(os.environ.get("DB_PORT", "4000")),
    "user": os.environ.get("DB_USER", ""),
    "password": os.environ.get("DB_PASSWORD", ""),
    "database": os.environ.get("DB_NAME", "DigiWare"),
    "ssl_ca": "/etc/ssl/certs/ca-certificates.crt",
    "ssl_verify_cert": True,
    "ssl_verify_identity": True,
}

ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "")
RECEPTION_PASSWORD = os.environ.get("RECEPTION_PASSWORD", "")

PAGE = """
<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>DigiWare Hospital Management</title>
<style>
*{box-sizing:border-box}body{margin:0;font-family:Arial,sans-serif;background:#f3f6fb;color:#1f2937}
header{background:#123b63;color:white;padding:18px 5%;display:flex;justify-content:space-between;align-items:center}
header a{color:white;text-decoration:none;margin-left:14px}.wrap{max-width:1100px;margin:28px auto;padding:0 16px}
.card{background:white;border-radius:12px;padding:20px;margin:14px 0;box-shadow:0 2px 12px #10203012}
nav{display:flex;gap:10px;flex-wrap:wrap;margin:18px 0}nav a,.btn{background:#1769aa;color:white;padding:10px 14px;border:0;border-radius:7px;text-decoration:none;cursor:pointer}
input,select{padding:10px;border:1px solid #cbd5e1;border-radius:6px;width:100%;margin:6px 0 12px}
label{font-weight:bold;font-size:14px}button{font-size:15px}table{width:100%;border-collapse:collapse;background:white}
th,td{text-align:left;padding:10px;border-bottom:1px solid #e5e7eb;font-size:14px}th{background:#eaf1f8}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:12px}
.notice{padding:10px;background:#fff4d6;border-radius:7px;margin:10px 0}.success{background:#e1f7e9}
h1,h2{margin-top:0}.muted{color:#64748b;font-size:13px}
</style></head>
<body>
<header><strong>DigiWare | Hospital Management</strong>
{% if session.get('role') %}<span>{{ session.get('role')|title }} <a href="{{ url_for('logout') }}">Logout</a></span>{% endif %}
</header>
<div class="wrap">
{% with messages = get_flashed_messages() %}{% for m in messages %}<div class="notice">{{m}}</div>{% endfor %}{% endwith %}
{{ body|safe }}
</div></body></html>
"""

def db():
    return mysql.connector.connect(
        **DB_CONFIG,
        connection_timeout=10
    )

def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("role"):
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapper

def query(sql, params=(), fetch=True):
    conn = db()
    cur = conn.cursor(dictionary=True)
    try:
        cur.execute(sql, params)
        result = cur.fetchall() if fetch else None
        if not fetch:
            conn.commit()
        return result
    finally:
        cur.close()
        conn.close()

def page(body, **context):
    return render_template_string(PAGE, body=render_template_string(body, **context))

@app.route("/", methods=["GET"])
def home():
    if not session.get("role"):
        return redirect(url_for("login"))
    try:
        counts = {
            "Patients": query("SELECT COUNT(*) AS n FROM patients")[0]["n"],
            "Doctors": query("SELECT COUNT(*) AS n FROM doctors")[0]["n"],
            "Surgeries": query("SELECT COUNT(*) AS n FROM surgeries")[0]["n"],
            "Bills": query("SELECT COUNT(*) AS n FROM billing")[0]["n"],
        }
    except Error as e:
        return page("<div class='card'><h2>Database connection error</h2><p>{{e}}</p><p>Check your hosting environment variables and MySQL database.</p></div>", e=str(e))
    body = """
    <h1>Welcome to DigiWare</h1><p class="muted">Simple Hospital Management System — school project</p>
    <nav>
    <a href="{{url_for('patients')}}">Patients</a><a href="{{url_for('doctors')}}">Doctors</a>
    <a href="{{url_for('surgeries')}}">Surgeries</a><a href="{{url_for('bills')}}">Billing</a>
    </nav>
    <div class="grid">{% for label,n in counts.items() %}<div class="card"><h2>{{n}}</h2>{{label}}</div>{% endfor %}</div>
    """
    return page(body, counts=counts)

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        password = request.form.get("password", "")
        if ADMIN_PASSWORD and password == ADMIN_PASSWORD:
            session["role"] = "admin"
            return redirect(url_for("home"))
        if RECEPTION_PASSWORD and password == RECEPTION_PASSWORD:
            session["role"] = "reception"
            return redirect(url_for("home"))
        flash("Incorrect password. Check the login settings.")
    return page("""
    <div class="card" style="max-width:430px;margin:60px auto"><h1>DigiWare Login</h1>
    <form method="post"><label>Login password</label><input type="password" name="password" required>
    <button class="btn">Login</button></form><p class="muted">Use the Admin or Reception password set in your hosting environment.</p></div>
    """)

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

@app.route("/patients", methods=["GET", "POST"])
@login_required
def patients():
    if request.method == "POST":
        try:
            name=request.form["name"].strip()
            age=int(request.form["age"])
            gender=request.form["gender"].strip()
            contact=request.form["contact"].strip()
            diagnosis=request.form.get("diagnosis","").strip()
            last=request.form.get("last_visit") or None
            nxt=request.form.get("next_visit") or None
            if not name or not 1 <= age <= 120:
                raise ValueError("Enter a name and an age from 1 to 120.")
            query("""INSERT INTO patients(name,age,gender,contact,diagnosis,last_visit,next_visit)
                     VALUES(%s,%s,%s,%s,%s,%s,%s)""",
                  (name,age,gender,contact,diagnosis,last,nxt), fetch=False)
            flash("Patient added successfully.")
            return redirect(url_for("patients"))
        except (ValueError, Error) as e:
            flash("Could not add patient: " + str(e))
    rows=query("SELECT patient_id,name,age,gender,contact,diagnosis,last_visit,next_visit FROM patients ORDER BY patient_id")
    return page("""
    <h1>Patients</h1><nav><a href="{{url_for('home')}}">Dashboard</a></nav>
    <div class="card"><h2>Add Patient</h2><form method="post" class="grid">
    <div><label>Name</label><input name="name" maxlength="50" required></div>
    <div><label>Age</label><input name="age" type="number" min="1" max="120" required></div>
    <div><label>Gender</label><input name="gender" maxlength="10" required></div>
    <div><label>Contact</label><input name="contact" maxlength="20" required></div>
    <div><label>Diagnosis</label><input name="diagnosis" maxlength="255"></div>
    <div><label>Last visit</label><input name="last_visit" type="date"></div>
    <div><label>Next visit</label><input name="next_visit" type="date"></div>
    <div style="align-self:end"><button class="btn">Save Patient</button></div></form></div>
    <div class="card"><h2>Patient Records</h2><div style="overflow:auto"><table><tr><th>ID</th><th>Name</th><th>Age</th><th>Gender</th><th>Contact</th><th>Diagnosis</th><th>Last Visit</th><th>Next Visit</th></tr>
    {% for r in rows %}<tr>{% for k in ['patient_id','name','age','gender','contact','diagnosis','last_visit','next_visit'] %}<td>{{r[k] or ''}}</td>{% endfor %}</tr>{% else %}<tr><td colspan="8">No patient records yet.</td></tr>{% endfor %}</table></div></div>
    """, rows=rows)

@app.route("/doctors", methods=["GET", "POST"])
@login_required
def doctors():
    if request.method == "POST":
        try:
            query("INSERT INTO doctors(name,speciality,role,fees,date_of_joining) VALUES(%s,%s,%s,%s,%s)",
                  (request.form["name"].strip(),request.form["speciality"].strip(),
                   request.form["role"].strip(),int(request.form["fees"]),request.form["date_of_joining"]),fetch=False)
            flash("Doctor added successfully.")
            return redirect(url_for("doctors"))
        except (ValueError, Error) as e:
            flash("Could not add doctor: " + str(e))
    rows=query("SELECT doctor_id,name,speciality,role,fees,date_of_joining FROM doctors ORDER BY doctor_id")
    return page("""
    <h1>Doctors</h1><nav><a href="{{url_for('home')}}">Dashboard</a></nav>
    <div class="card"><h2>Add Doctor</h2><form method="post" class="grid">
    <div><label>Name</label><input name="name" maxlength="30" required></div>
    <div><label>Speciality</label><input name="speciality" maxlength="50" required></div>
    <div><label>Role</label><input name="role" maxlength="50" required></div>
    <div><label>Consultation fees</label><input name="fees" type="number" min="0" required></div>
    <div><label>Date of joining</label><input name="date_of_joining" type="date" required></div>
    <div style="align-self:end"><button class="btn">Save Doctor</button></div></form></div>
    <div class="card"><h2>Doctor Records</h2><div style="overflow:auto"><table><tr><th>ID</th><th>Name</th><th>Speciality</th><th>Role</th><th>Fees</th><th>Joining Date</th></tr>
    {% for r in rows %}<tr>{% for k in ['doctor_id','name','speciality','role','fees','date_of_joining'] %}<td>{{r[k] or ''}}</td>{% endfor %}</tr>{% else %}<tr><td colspan="6">No doctor records yet.</td></tr>{% endfor %}</table></div></div>
    """, rows=rows)

@app.route("/surgeries", methods=["GET", "POST"])
@login_required
def surgeries():
    if request.method == "POST":
        try:
            query("""INSERT INTO surgeries(patient_id,surgery_type,surgery_date,child_born,child_gender,doctor_id)
                     VALUES(%s,%s,%s,%s,%s,%s)""",
                  (int(request.form["patient_id"]),request.form["surgery_type"].strip(),
                   request.form["surgery_date"],request.form["child_born"],
                   request.form.get("child_gender","N/A").strip() or "N/A",int(request.form["doctor_id"])),fetch=False)
            flash("Surgery record added.")
            return redirect(url_for("surgeries"))
        except (ValueError, Error) as e:
            flash("Could not add surgery: " + str(e))
    patients_list=query("SELECT patient_id,name FROM patients ORDER BY name")
    doctors_list=query("SELECT doctor_id,name FROM doctors ORDER BY name")
    rows=query("""SELECT s.surgery_id,p.name AS patient,s.surgery_type,s.surgery_date,
                  s.child_born,s.child_gender,d.name AS doctor
                  FROM surgeries s LEFT JOIN patients p ON s.patient_id=p.patient_id
                  LEFT JOIN doctors d ON s.doctor_id=d.doctor_id ORDER BY s.surgery_id""")
    return page("""
    <h1>Surgeries</h1><nav><a href="{{url_for('home')}}">Dashboard</a></nav>
    <div class="card"><h2>Add Surgery</h2>
    {% if not patients_list or not doctors_list %}<p>Add at least one patient and one doctor first.</p>{% else %}
    <form method="post" class="grid"><div><label>Patient</label><select name="patient_id">{% for p in patients_list %}<option value="{{p.patient_id}}">{{p.name}} (ID {{p.patient_id}})</option>{% endfor %}</select></div>
    <div><label>Surgery type</label><input name="surgery_type" maxlength="50" required></div>
    <div><label>Surgery date</label><input name="surgery_date" type="date" required></div>
    <div><label>Doctor</label><select name="doctor_id">{% for d in doctors_list %}<option value="{{d.doctor_id}}">{{d.name}} (ID {{d.doctor_id}})</option>{% endfor %}</select></div>
    <div><label>Child born?</label><select name="child_born"><option>Yes</option><option>No</option></select></div>
    <div><label>Child gender (if applicable)</label><input name="child_gender" maxlength="10" value="N/A"></div>
    <div style="align-self:end"><button class="btn">Save Surgery</button></div></form>{% endif %}</div>
    <div class="card"><h2>Surgery Records</h2><div style="overflow:auto"><table><tr><th>ID</th><th>Patient</th><th>Type</th><th>Date</th><th>Child born</th><th>Child gender</th><th>Doctor</th></tr>
    {% for r in rows %}<tr>{% for k in ['surgery_id','patient','surgery_type','surgery_date','child_born','child_gender','doctor'] %}<td>{{r[k] or ''}}</td>{% endfor %}</tr>{% else %}<tr><td colspan="7">No surgery records yet.</td></tr>{% endfor %}</table></div></div>
    """, rows=rows, patients_list=patients_list, doctors_list=doctors_list)

@app.route("/bills", methods=["GET", "POST"])
@login_required
def bills():
    if request.method == "POST":
        try:
            patient_id=int(request.form["patient_id"])
            doctor_fees=int(request.form["doctor_fees"])
            surgery_fees=int(request.form.get("surgery_fees") or 0)
            discount=int(request.form.get("discount") or 0)
            patient=query("SELECT name FROM patients WHERE patient_id=%s",(patient_id,))
            if not patient:
                raise ValueError("Select a valid patient.")
            subtotal=doctor_fees+surgery_fees
            if min(doctor_fees,surgery_fees,discount)<0 or discount>subtotal:
                raise ValueError("Fees and discount must be valid; discount cannot exceed total fees.")
            query("""INSERT INTO billing(patient_id,patient_name,doctor_fees,surgery_fees,discount,total,status)
                     VALUES(%s,%s,%s,%s,%s,%s,'Unpaid')""",
                  (patient_id,patient[0]["name"],doctor_fees,surgery_fees,discount,subtotal-discount),fetch=False)
            flash("Bill generated successfully.")
            return redirect(url_for("bills"))
        except (ValueError, Error) as e:
            flash("Could not generate bill: " + str(e))
    patients_list=query("SELECT patient_id,name FROM patients ORDER BY name")
    rows=query("SELECT bill_id,patient_id,patient_name,doctor_fees,surgery_fees,discount,total,status FROM billing ORDER BY bill_id")
    return page("""
    <h1>Billing</h1><nav><a href="{{url_for('home')}}">Dashboard</a></nav>
    <div class="card"><h2>Generate Bill</h2>
    {% if not patients_list %}<p>Add a patient first.</p>{% else %}
    <form method="post" class="grid"><div><label>Patient</label><select name="patient_id">{% for p in patients_list %}<option value="{{p.patient_id}}">{{p.name}} (ID {{p.patient_id}})</option>{% endfor %}</select></div>
    <div><label>Doctor fees</label><input name="doctor_fees" type="number" min="0" required></div>
    <div><label>Surgery fees</label><input name="surgery_fees" type="number" min="0" value="0"></div>
    <div><label>Discount</label><input name="discount" type="number" min="0" value="0"></div>
    <div style="align-self:end"><button class="btn">Generate Bill</button></div></form>{% endif %}</div>
    <div class="card"><h2>Bill Records</h2><div style="overflow:auto"><table><tr><th>Bill ID</th><th>Patient</th><th>Doctor fees</th><th>Surgery fees</th><th>Discount</th><th>Total</th><th>Status</th></tr>
    {% for r in rows %}<tr>{% for k in ['bill_id','patient_name','doctor_fees','surgery_fees','discount','total','status'] %}<td>{{r[k] or ''}}</td>{% endfor %}</tr>{% else %}<tr><td colspan="7">No bills yet.</td></tr>{% endfor %}</table></div></div>
    """, rows=rows, patients_list=patients_list)

@app.errorhandler(Error)
def database_error(error):
    return page("<div class='card'><h2>Database connection problem</h2><p>{{message}}</p><p>Check DB_HOST, DB_USER, DB_PASSWORD and DB_NAME in your hosting settings.</p></div>", message=str(error)), 500

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=False)

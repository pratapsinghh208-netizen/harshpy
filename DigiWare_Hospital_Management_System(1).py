import csv
from datetime import date, datetime

import mysql.connector
from mysql.connector import Error


# ============================================================
# DIGIWARE - HOSPITAL MANAGEMENT SYSTEM
# Class 12 Python + MySQL project
# ============================================================

DB_CONFIG = {
    "host": "localhost",
    "user": "root",
    "password": "123456",  # Enter your MySQL password here
    "database": "DigiWare",
}

ADMIN_PASSWORD = "CHANGE_ADMIN_PASSWORD"
RECEPTION_PASSWORD = "CHANGE_RECEPTION_PASSWORD"


# -------------------- DATABASE --------------------

def connect_database():
    """Connect to MySQL and return a connection and cursor."""
    try:
        connection = mysql.connector.connect(**DB_CONFIG)
        if connection.is_connected():
            print("Database connected successfully.")
            return connection, connection.cursor()
    except Error as exc:
        print("Could not connect to MySQL:", exc)
        print("Check MySQL service, database name, username and password.")
    return None, None


con, cur = connect_database()


# -------------------- COMMON HELPERS --------------------

def require_database():
    if con is None or cur is None or not con.is_connected():
        raise RuntimeError("Database is not connected. Restart the program after fixing MySQL connection.")


def read_int(prompt, minimum=None, maximum=None):
    """Read and validate an integer."""
    value = int(input(prompt).strip())
    if minimum is not None and value < minimum:
        raise ValueError(f"Enter a number greater than or equal to {minimum}.")
    if maximum is not None and value > maximum:
        raise ValueError(f"Enter a number less than or equal to {maximum}.")
    return value


def read_text(prompt, required=True, max_length=None):
    value = input(prompt).strip()
    if required and not value:
        raise ValueError("This field cannot be empty.")
    if max_length is not None and len(value) > max_length:
        raise ValueError(f"Please enter no more than {max_length} characters.")
    return value


def read_date(prompt, required=False):
    """Accept a real calendar date in YYYY-MM-DD format."""
    value = input(prompt).strip()
    if not value:
        if required:
            raise ValueError("Date is required. Use YYYY-MM-DD.")
        return None

    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError:
        raise ValueError("Invalid date. Enter a real date in YYYY-MM-DD format, for example 2026-12-19.")


def read_yes_no(prompt):
    value = input(prompt).strip().lower()
    if value not in ("yes", "no", "y", "n"):
        raise ValueError("Please enter Yes or No.")
    return "Yes" if value in ("yes", "y") else "No"


def run_action(function):
    """Keep common input/database errors from producing a long traceback."""
    try:
        require_database()
        function()
    except ValueError as exc:
        print("Input Error:", exc)
        if con and con.is_connected():
            con.rollback()
    except Error as exc:
        if con and con.is_connected():
            con.rollback()
        if getattr(exc, "errno", None) == 1062:
            print("A record with this unique ID/value already exists.")
        elif getattr(exc, "errno", None) == 1451:
            print("This record is linked to another record and cannot be deleted.")
        else:
            print("Database Error:", exc)
    except OSError as exc:
        print("File Error:", exc)
    except RuntimeError as exc:
        print(exc)
    except Exception as exc:
        if con and con.is_connected():
            con.rollback()
        print("Unexpected Error:", exc)


def patient_exists(patient_id):
    cur.execute("SELECT patient_id FROM patients WHERE patient_id=%s", (patient_id,))
    return cur.fetchone() is not None


def doctor_exists(doctor_id):
    cur.execute("SELECT doctor_id FROM doctors WHERE doctor_id=%s", (doctor_id,))
    return cur.fetchone() is not None


def print_patient_row(row):
    print("\n--- PATIENT DETAILS ---")
    print("Patient ID :", row[0])
    print("Name       :", row[1])
    print("Age        :", row[2])
    print("Gender     :", row[3])
    print("Contact    :", row[4])
    print("Diagnosis  :", row[5])
    print("Last Visit :", row[6] if row[6] else "Not recorded")
    print("Next Visit :", row[7] if row[7] else "Not scheduled")


# -------------------- PATIENT MODULE --------------------

def add_patient():
    print("\n--- ADD PATIENT ---")
    name = read_text("Name: ", max_length=50)
    age = read_int("Age: ", 1, 120)
    gender = read_text("Gender: ", max_length=10)
    contact = read_text("Contact: ", max_length=20)
    diagnosis = read_text("Diagnosis: ", required=False, max_length=255)
    last_visit = read_date("Last Visit (YYYY-MM-DD, blank if unknown): ")
    next_visit = read_date("Next Appointment (YYYY-MM-DD, blank if not scheduled): ")

    if last_visit and next_visit and next_visit < last_visit:
        raise ValueError("Next appointment cannot be earlier than the last visit.")

    # patient_id is AUTO_INCREMENT in the supplied database schema.
    cur.execute(
        """
        INSERT INTO patients
            (name, age, gender, contact, diagnosis, last_visit, next_visit)
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        """,
        (name, age, gender, contact, diagnosis, last_visit, next_visit),
    )
    con.commit()
    print("Patient added successfully. New Patient ID:", cur.lastrowid)


def view_patient():
    print("\n1. View by Patient ID\n2. Search by Patient Name")
    choice = read_int("Choice: ", 1, 2)

    if choice == 1:
        patient_id = read_int("Enter Patient ID: ", 1)
        cur.execute(
            """
            SELECT patient_id, name, age, gender, contact, diagnosis,
                   last_visit, next_visit
            FROM patients
            WHERE patient_id=%s
            """,
            (patient_id,),
        )
    else:
        name = read_text("Enter all or part of patient name: ")
        cur.execute(
            """
            SELECT patient_id, name, age, gender, contact, diagnosis,
                   last_visit, next_visit
            FROM patients
            WHERE name LIKE %s
            ORDER BY name
            """,
            ("%" + name + "%",),
        )

    rows = cur.fetchall()
    if not rows:
        print("No matching patient found.")
        return

    for row in rows:
        print_patient_row(row)
        cur.execute(
            """
            SELECT surgery_id, surgery_type, surgery_date,
                   child_born, child_gender, doctor_id
            FROM surgeries
            WHERE patient_id=%s
            ORDER BY surgery_date, surgery_id
            """,
            (row[0],),
        )
        surgeries = cur.fetchall()
        if not surgeries:
            print("Surgeries   : No surgeries recorded")
        else:
            print("\n--- SURGERY DETAILS ---")
            for surgery in surgeries:
                print(
                    "Surgery ID:", surgery[0],
                    "| Type:", surgery[1],
                    "| Date:", surgery[2],
                    "| Child born:", surgery[3],
                    "| Child gender:", surgery[4],
                    "| Doctor ID:", surgery[5],
                )


def update_diagnosis():
    patient_id = read_int("Patient ID: ", 1)
    diagnosis = read_text("New Diagnosis: ", required=False, max_length=255)
    cur.execute(
        "UPDATE patients SET diagnosis=%s WHERE patient_id=%s",
        (diagnosis, patient_id),
    )
    if cur.rowcount == 0:
        print("Patient not found, or diagnosis was unchanged.")
    else:
        con.commit()
        print("Diagnosis updated successfully.")


def update_visit_dates():
    patient_id = read_int("Patient ID: ", 1)
    if not patient_exists(patient_id):
        print("Patient not found.")
        return

    last_visit = read_date("Last Visit (YYYY-MM-DD, blank to clear): ")
    next_visit = read_date("Next Appointment (YYYY-MM-DD, blank to clear): ")

    if last_visit and next_visit and next_visit < last_visit:
        raise ValueError("Next appointment cannot be earlier than the last visit.")

    cur.execute(
        """
        UPDATE patients
        SET last_visit=%s, next_visit=%s
        WHERE patient_id=%s
        """,
        (last_visit, next_visit, patient_id),
    )
    con.commit()
    print("Visit dates updated successfully.")


def search_patient():
    name = read_text("Patient name or part of name: ")
    cur.execute(
        """
        SELECT patient_id, name, age, gender, contact, diagnosis,
               last_visit, next_visit
        FROM patients
        WHERE name LIKE %s
        ORDER BY name
        """,
        ("%" + name + "%",),
    )
    rows = cur.fetchall()
    if not rows:
        print("No matching patients found.")
        return
    for row in rows:
        print_patient_row(row)


def schedule_appointment():
    patient_id = read_int("Patient ID: ", 1)
    if not patient_exists(patient_id):
        print("Patient not found.")
        return

    next_visit = read_date("Appointment Date (YYYY-MM-DD): ", required=True)
    cur.execute(
        "UPDATE patients SET next_visit=%s WHERE patient_id=%s",
        (next_visit, patient_id),
    )
    con.commit()
    print("Appointment scheduled successfully.")


def mark_visit():
    patient_id = read_int("Patient ID: ", 1)
    cur.execute(
        "SELECT last_visit, next_visit FROM patients WHERE patient_id=%s",
        (patient_id,),
    )
    row = cur.fetchone()
    if not row:
        print("Patient not found.")
        return

    visit_date = read_date(
        "Actual Visit Date (YYYY-MM-DD, blank for today): "
    ) or date.today()

    next_visit = read_date(
        "Next Appointment (YYYY-MM-DD, blank to keep current appointment): "
    )

    if next_visit and next_visit < visit_date:
        raise ValueError("Next appointment cannot be earlier than the actual visit date.")

    if next_visit is None:
        cur.execute(
            "UPDATE patients SET last_visit=%s WHERE patient_id=%s",
            (visit_date, patient_id),
        )
    else:
        cur.execute(
            """
            UPDATE patients SET last_visit=%s, next_visit=%s
            WHERE patient_id=%s
            """,
            (visit_date, next_visit, patient_id),
        )
    con.commit()
    print("Visit recorded successfully.")


def visit_reminder():
    cur.execute(
        """
        SELECT patient_id, name, next_visit
        FROM patients
        WHERE next_visit IS NOT NULL AND next_visit <= CURDATE()
        ORDER BY next_visit
        """
    )
    rows = cur.fetchall()
    print("\n--- DUE / OVERDUE APPOINTMENTS ---")
    if not rows:
        print("No due appointments.")
        return
    for row in rows:
        print("Patient ID:", row[0], "| Name:", row[1], "| Appointment:", row[2])


def export_patients():
    cur.execute(
        """
        SELECT patient_id, name, age, gender, contact, diagnosis,
               last_visit, next_visit, last_doctor_id
        FROM patients
        ORDER BY patient_id
        """
    )
    rows = cur.fetchall()
    if not rows:
        print("No patient data to export.")
        return

    with open("patients_report.csv", "w", newline="", encoding="utf-8-sig") as file:
        writer = csv.writer(file)
        writer.writerow([
            "Patient ID", "Name", "Age", "Gender", "Contact",
            "Diagnosis", "Last Visit", "Next Visit", "Last Doctor ID"
        ])
        writer.writerows(rows)
    print("Patient report exported to patients_report.csv")


# -------------------- DOCTOR MODULE --------------------

def add_doctor():
    print("\n--- ADD DOCTOR ---")
    name = read_text("Doctor Name: ", max_length=30)
    specialty = read_text("Speciality: ", max_length=50)
    role = read_text("Role (Physician/Surgeon): ", max_length=50)
    fees = read_int("Consultation Fees: ", 0)
    joining_date = read_date("Date of Joining (YYYY-MM-DD): ", required=True)

    # doctor_id is AUTO_INCREMENT in the supplied database schema.
    cur.execute(
        """
        INSERT INTO doctors (name, speciality, role, fees, date_of_joining)
        VALUES (%s, %s, %s, %s, %s)
        """,
        (name, specialty, role, fees, joining_date),
    )
    con.commit()
    print("Doctor added successfully. New Doctor ID:", cur.lastrowid)


def view_doctors():
    cur.execute(
        """
        SELECT doctor_id, name, speciality, role, fees, date_of_joining
        FROM doctors
        ORDER BY doctor_id
        """
    )
    rows = cur.fetchall()
    if not rows:
        print("No doctors found.")
        return
    print("\n--- DOCTOR LIST ---")
    for row in rows:
        print(
            "ID:", row[0], "| Name:", row[1], "| Speciality:", row[2],
            "| Role:", row[3], "| Fees:", row[4], "| Joined:", row[5]
        )


def delete_doctor():
    doctor_id = read_int("Doctor ID to delete: ", 1)
    if not doctor_exists(doctor_id):
        print("Doctor not found.")
        return

    cur.execute(
        "SELECT COUNT(*) FROM surgeries WHERE doctor_id=%s",
        (doctor_id,),
    )
    surgery_count = cur.fetchone()[0]
    cur.execute(
        "SELECT COUNT(*) FROM patients WHERE last_doctor_id=%s",
        (doctor_id,),
    )
    patient_count = cur.fetchone()[0]

    if surgery_count or patient_count:
        print("Cannot delete this doctor because the doctor is linked to existing records.")
        print("Linked surgeries:", surgery_count, "| Patient references:", patient_count)
        return

    cur.execute("DELETE FROM doctors WHERE doctor_id=%s", (doctor_id,))
    con.commit()
    print("Doctor deleted successfully.")


def update_doctor_fees():
    doctor_id = read_int("Doctor ID: ", 1)
    if not doctor_exists(doctor_id):
        print("Doctor not found.")
        return
    fees = read_int("New Consultation Fees: ", 0)
    cur.execute(
        "UPDATE doctors SET fees=%s WHERE doctor_id=%s",
        (fees, doctor_id),
    )
    con.commit()
    print("Doctor fees updated successfully.")


def export_doctors():
    cur.execute(
        """
        SELECT doctor_id, name, speciality, role, fees, date_of_joining
        FROM doctors ORDER BY doctor_id
        """
    )
    rows = cur.fetchall()
    if not rows:
        print("No doctors to export.")
        return
    with open("doctors_report.csv", "w", newline="", encoding="utf-8-sig") as file:
        writer = csv.writer(file)
        writer.writerow([
            "Doctor ID", "Name", "Speciality", "Role", "Fees", "Date of Joining"
        ])
        writer.writerows(rows)
    print("Doctor report exported to doctors_report.csv")


# -------------------- SURGERY MODULE --------------------

def add_surgery():
    print("\n--- ADD SURGERY ---")
    patient_id = read_int("Patient ID: ", 1)
    cur.execute("SELECT name FROM patients WHERE patient_id=%s", (patient_id,))
    patient = cur.fetchone()
    if not patient:
        print("Patient not found. Add the patient first.")
        return

    surgery_type = read_text("Surgery Type: ", max_length=50)
    surgery_date = read_date("Surgery Date (YYYY-MM-DD): ", required=True)
    doctor_id = read_int("Doctor ID: ", 1)
    if not doctor_exists(doctor_id):
        print("Doctor not found. Add the doctor first or enter a valid Doctor ID.")
        return

    child_born = read_yes_no("Was a child born? (Yes/No): ")
    child_gender = "N/A"
    if child_born == "Yes":
        child_gender = read_text("Child Gender: ", max_length=10)

    cur.execute(
        """
        INSERT INTO surgeries
            (patient_id, surgery_type, surgery_date,
             child_born, child_gender, doctor_id)
        VALUES (%s, %s, %s, %s, %s, %s)
        """,
        (patient_id, surgery_type, surgery_date, child_born, child_gender, doctor_id),
    )
    con.commit()
    print("Surgery added successfully. Surgery ID:", cur.lastrowid)


def view_surgeries():
    cur.execute(
        """
        SELECT s.surgery_id, s.patient_id, p.name, s.surgery_type,
               s.surgery_date, s.child_born, s.child_gender,
               s.doctor_id, d.name
        FROM surgeries s
        LEFT JOIN patients p ON s.patient_id=p.patient_id
        LEFT JOIN doctors d ON s.doctor_id=d.doctor_id
        ORDER BY s.surgery_date, s.surgery_id
        """
    )
    rows = cur.fetchall()
    if not rows:
        print("No surgeries recorded.")
        return
    print("\n--- SURGERY RECORDS ---")
    for row in rows:
        print(
            "Surgery ID:", row[0], "| Patient ID:", row[1],
            "| Patient:", row[2], "| Type:", row[3], "| Date:", row[4],
            "| Child Born:", row[5], "| Child Gender:", row[6],
            "| Doctor ID:", row[7], "| Doctor:", row[8]
        )


def delete_surgery():
    surgery_id = read_int("Surgery ID to delete: ", 1)
    cur.execute("SELECT surgery_id FROM surgeries WHERE surgery_id=%s", (surgery_id,))
    if not cur.fetchone():
        print("Surgery not found.")
        return
    cur.execute("DELETE FROM surgeries WHERE surgery_id=%s", (surgery_id,))
    con.commit()
    print("Surgery deleted successfully.")


def export_surgeries():
    cur.execute(
        """
        SELECT s.surgery_id, s.patient_id, p.name, s.surgery_type,
               s.surgery_date, s.child_born, s.child_gender,
               s.doctor_id, d.name
        FROM surgeries s
        LEFT JOIN patients p ON s.patient_id=p.patient_id
        LEFT JOIN doctors d ON s.doctor_id=d.doctor_id
        ORDER BY s.surgery_id
        """
    )
    rows = cur.fetchall()
    if not rows:
        print("No surgeries to export.")
        return
    with open("surgeries_report.csv", "w", newline="", encoding="utf-8-sig") as file:
        writer = csv.writer(file)
        writer.writerow([
            "Surgery ID", "Patient ID", "Patient Name", "Surgery Type",
            "Surgery Date", "Child Born", "Child Gender", "Doctor ID", "Doctor Name"
        ])
        writer.writerows(rows)
    print("Surgery report exported to surgeries_report.csv")


# -------------------- BILLING MODULE --------------------

def generate_bill():
    print("\n--- GENERATE BILL ---")
    patient_id = read_int("Patient ID: ", 1)
    cur.execute("SELECT name FROM patients WHERE patient_id=%s", (patient_id,))
    patient = cur.fetchone()
    if not patient:
        print("Patient not found.")
        return

    doctor_fees = read_int("Doctor Fees: ", 0)
    surgery_fees = read_int("Surgery Fees (enter 0 if not applicable): ", 0)
    discount = read_int("Discount: ", 0)
    subtotal = doctor_fees + surgery_fees
    if discount > subtotal:
        raise ValueError("Discount cannot be greater than the combined fees.")
    total = subtotal - discount

    cur.execute(
        """
        INSERT INTO billing
            (patient_id, patient_name, doctor_fees, surgery_fees,
             discount, total, status)
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        """,
        (patient_id, patient[0], doctor_fees, surgery_fees, discount, total, "Unpaid"),
    )
    con.commit()
    print("Bill generated successfully. Bill ID:", cur.lastrowid)
    print("Total Amount:", total)
    print("Payment Status: Unpaid")


def view_bills():
    cur.execute(
        """
        SELECT bill_id, patient_id, patient_name, doctor_fees,
               surgery_fees, discount, total, status
        FROM billing ORDER BY bill_id
        """
    )
    rows = cur.fetchall()
    if not rows:
        print("No bills found.")
        return
    print("\n--- BILL RECORDS ---")
    for bill in rows:
        print(
            "Bill ID:", bill[0], "| Patient ID:", bill[1],
            "| Patient:", bill[2], "| Doctor Fees:", bill[3],
            "| Surgery Fees:", bill[4], "| Discount:", bill[5],
            "| Total:", bill[6], "| Status:", bill[7]
        )


def update_payment_status():
    bill_id = read_int("Bill ID to mark as Paid: ", 1)
    cur.execute("SELECT status FROM billing WHERE bill_id=%s", (bill_id,))
    row = cur.fetchone()
    if not row:
        print("Bill not found.")
        return
    if str(row[0]).lower() == "paid":
        print("This bill is already marked as Paid.")
        return
    cur.execute(
        "UPDATE billing SET status=%s WHERE bill_id=%s",
        ("Paid", bill_id),
    )
    con.commit()
    print("Payment marked as Paid.")


def search_bill():
    print("\n1. Search by Patient ID\n2. Search by Patient Name")
    choice = read_int("Choice: ", 1, 2)
    if choice == 1:
        patient_id = read_int("Patient ID: ", 1)
        cur.execute(
            "SELECT bill_id, patient_id, patient_name, doctor_fees, surgery_fees, discount, total, status "
            "FROM billing WHERE patient_id=%s ORDER BY bill_id",
            (patient_id,),
        )
    else:
        name = read_text("Patient Name: ")
        cur.execute(
            "SELECT bill_id, patient_id, patient_name, doctor_fees, surgery_fees, discount, total, status "
            "FROM billing WHERE patient_name LIKE %s ORDER BY bill_id",
            ("%" + name + "%",),
        )
    rows = cur.fetchall()
    if not rows:
        print("No matching bills found.")
        return
    for bill in rows:
        print(
            "Bill ID:", bill[0], "| Patient ID:", bill[1],
            "| Patient:", bill[2], "| Doctor Fees:", bill[3],
            "| Surgery Fees:", bill[4], "| Discount:", bill[5],
            "| Total:", bill[6], "| Status:", bill[7]
        )


def export_bills():
    cur.execute(
        """
        SELECT bill_id, patient_id, patient_name, doctor_fees,
               surgery_fees, discount, total, status
        FROM billing ORDER BY bill_id
        """
    )
    rows = cur.fetchall()
    if not rows:
        print("No bills to export.")
        return
    with open("billing_report.csv", "w", newline="", encoding="utf-8-sig") as file:
        writer = csv.writer(file)
        writer.writerow([
            "Bill ID", "Patient ID", "Patient Name", "Doctor Fees",
            "Surgery Fees", "Discount", "Total", "Status"
        ])
        writer.writerows(rows)
    print("Billing report exported to billing_report.csv")


# -------------------- ADMIN MENU: 22 EXISTING OPTIONS --------------------

def admin_menu():
    visit_reminder()

    while True:
        print("""
================ ADMIN MENU ================

 1.  View / Search Patient
 2.  Add Patient
 3.  Update Diagnosis
 4.  Update Visit Dates
 5.  View Surgeries
 6.  Add Surgery
 7.  Delete Surgery
 8.  View Doctors
 9.  Add Doctor
10.  Delete Doctor
11.  Update Doctor Fees
12.  Generate Bill
13.  View Bills
14.  Search Bill
15.  Update Payment Status
16.  Schedule Appointment
17.  Mark Visit
18.  Export Patients
19.  Export Surgeries
20.  Export Doctors
21.  Export Bills
22.  Logout
============================================
""")
        try:
            choice = read_int("Choice: ", 1, 22)
        except ValueError as exc:
            print("Input Error:", exc)
            continue

        actions = {
            1: view_patient,
            2: add_patient,
            3: update_diagnosis,
            4: update_visit_dates,
            5: view_surgeries,
            6: add_surgery,
            7: delete_surgery,
            8: view_doctors,
            9: add_doctor,
            10: delete_doctor,
            11: update_doctor_fees,
            12: generate_bill,
            13: view_bills,
            14: search_bill,
            15: update_payment_status,
            16: schedule_appointment,
            17: mark_visit,
            18: export_patients,
            19: export_surgeries,
            20: export_doctors,
            21: export_bills,
        }

        if choice == 22:
            print("Admin logged out.")
            break
        run_action(actions[choice])


# -------------------- RECEPTION MENU --------------------

def reception_menu():
    visit_reminder()

    while True:
        print("""
============= RECEPTION MENU =============

 1.  View / Search Patient
 2.  Add Patient
 3.  Update Visit Dates
 4.  View Surgeries
 5.  Add Surgery
 6.  View Doctors
 7.  Generate Bill
 8.  View Bills
 9.  Search Bill
10.  Schedule Appointment
11.  Mark Visit
12.  Export Patients
13.  Export Surgeries
14.  Logout
==========================================
""")
        try:
            choice = read_int("Choice: ", 1, 14)
        except ValueError as exc:
            print("Input Error:", exc)
            continue

        actions = {
            1: view_patient,
            2: add_patient,
            3: update_visit_dates,
            4: view_surgeries,
            5: add_surgery,
            6: view_doctors,
            7: generate_bill,
            8: view_bills,
            9: search_bill,
            10: schedule_appointment,
            11: mark_visit,
            12: export_patients,
            13: export_surgeries,
        }

        if choice == 14:
            print("Reception logged out.")
            break
        run_action(actions[choice])


# -------------------- MAIN PROGRAM --------------------

def main():
    if con is None or cur is None:
        return

    print("""
=================================================
        DIGIWARE - HOSPITAL MANAGEMENT SYSTEM
              Developed by Harsh Pratap Singh
=================================================
""")
    password = input("Enter Login Password: ")

    if password == "ADMIN123":
        admin_menu()
    elif password == "harsh@42567":
        reception_menu()
    else:
        print("Access Denied. Incorrect password.")

    print("Thank you for using DigiWare Hospital Management System.")


if __name__ == "__main__":
    try:
        main()
    finally:
        if cur is not None:
            cur.close()
        if con is not None and con.is_connected():
            con.close()

DigiWare simple web version
===========================

Files:
- app.py: Flask web application
- requirements.txt: Python packages
- Procfile: command used by many Python hosting services

IMPORTANT:
1. This is a simple school-project demonstration, not a real hospital system.
2. Use sample/fake patient records only.
3. Do not put database passwords in app.py or GitHub.
4. Set these environment variables in your hosting service:
   DB_HOST       = your hosted MySQL server address
   DB_USER       = your MySQL username
   DB_PASSWORD   = your MySQL password
   DB_NAME       = DigiWare
   ADMIN_PASSWORD     = a new admin login password
   RECEPTION_PASSWORD = a new reception login password
   SECRET_KEY         = a long random secret value

The current SQL file has a database named DigiWare and the tables:
patients, doctors, surgeries, billing.

For local testing:
1. Install Python 3.
2. In the project folder run: pip install -r requirements.txt
3. Set the environment variables above.
4. Run: python app.py
5. Open: http://127.0.0.1:5000

The web app includes login, dashboard, and basic add/view pages for patients,
doctors, surgeries, and billing. It does not yet include every export,
delete, and update option from the original command-line program.

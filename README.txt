SMART INTERNSHIP & PLACEMENT TRACKING SYSTEM

Open this folder in VS Code.

1. In the VS Code terminal, create and activate your virtual environment:
   py -m venv .venv
   .venv\Scripts\Activate.ps1

2. Install packages:
   python -m pip install -r requirements.txt

3. Create the database tables. In PowerShell run:
   mysql -u root -p
   At mysql> run SOURCE C:/full/path/to/this/folder/schema.sql;
   Then run SHOW TABLES; and exit;

4. Set your MySQL password in the same PowerShell terminal:
   $env:DB_PASSWORD="YOUR_MYSQL_ROOT_PASSWORD"

5. Start the website:
   python app.py

6. Open http://127.0.0.1:5000

Demo admin:
Email: admin@careertrack.local
Password: Admin@12345

This is a local student demo. Change the demo credentials and secret key before deployment.

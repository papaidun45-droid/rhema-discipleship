RHEMA DISCIPLESHIP — WEBSITE PROJECT

WHAT IS INCLUDED
- Public homepage and interest application form.
- Application records stored in SQLite.
- Coordinator/admin login, application review, WhatsApp contact and CSV export.
- Application statuses: Pending, Contacted, Approved, Not proceeding.
- Approved applicant account creation using application ID + exact submitted phone number.
- Member login and protected members' area.
- Admin content manager for text-based Bible study resources and announcements.
- Password hashing for locally created admin/member accounts; CSRF protection on POST forms.

LOCAL RUN (Windows / VS CODE)
1. Extract this ZIP.
2. Open the rhema_next folder in VS Code.
3. Open Terminal > New Terminal.
4. Run: py -m venv .venv
5. Activate (Command Prompt): .venv\Scripts\activate
   PowerShell: .venv\Scripts\Activate.ps1
6. Run: py -m pip install -r requirements.txt
7. Run: py create_admin.py and create a unique strong password (12+ characters).
8. Run: py app.py
9. Open http://127.0.0.1:5000

IMPORTANT ROUTES
Coordinator: /admin/login
Member registration: /member/register
Member login: /member/login

MEMBER ACCESS FLOW
1. Applicant submits the interest form.
2. Coordinator reviews the application and sets it to Approved.
3. Coordinator shares the application ID with the applicant after verifying their identity.
4. Applicant registers using application ID, exact phone number, username and password (12+ characters).
5. Applicant signs in and sees published text resources and announcements.

PUBLISHING
Admin dashboard > Manage member content. Publish text-based lessons/resources and announcements. This version does NOT include file uploads, interactive/graded quizzes, progress tracking, password reset, email notifications or member-to-member messaging.

PUBLIC HOSTING — READ BEFORE DEPLOYING
This project includes render.yaml for Render. It uses a persistent disk mounted for the SQLite database. The Render Starter web service and persistent disk are paid features; check current Render pricing before proceeding. Do not switch to an ephemeral free service for real applicant data: the SQLite database may be lost on redeploy/restart.

To deploy:
1. Extract this ZIP on your computer.
2. Upload the CONTENTS of the rhema_next folder to your GitHub repository (not the ZIP file itself).
3. Keep the GitHub repository private if possible. Never upload instance/, admin.json, secret_key.txt, .venv, database files, passwords, or personal applicant data. .gitignore excludes these.
4. In Render, choose New > Blueprint and connect the GitHub repository. Render reads render.yaml.
5. When prompted for ADMIN_USERNAME and ADMIN_PASSWORD, enter a new unique admin username and a strong password (at least 16 characters). Do not send either to ChatGPT or anyone else.
6. Confirm the paid service and persistent disk cost before creating it.
7. Wait for deployment and open the Render URL. Test the public form, coordinator login, application status changes, member approval/registration, member login, content publishing, and logout.

SECURITY / PRIVACY
- Set a privacy notice explaining what information is collected, why, who can access it, and how long it is retained. Obtain appropriate consent before collecting personal data.
- Restrict admin credentials to authorised coordinators. Use unique strong passwords and HTTPS.
- The current WhatsApp link opens a prepared message; applicants must press Send. It does not automatically transmit the application to WhatsApp.
- Before accepting real applicants, test the live site and establish database backups and a process for handling/deleting personal data.

STATUS
This is a prepared development/deployment project, not a live website. It has not been deployed or verified on a public URL. Hosting account authorisation, paid hosting selection, environment variables and live testing must be completed by the account owner. No claim is made that the site is publicly accessible until the host provides a working URL and tests pass.

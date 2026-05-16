# Team Task Manager

A simple task and project tracker built with Flask, SQLAlchemy, and Bootstrap-style templates.

## What it does

This app lets teams manage projects, assign tasks, and keep track of work in one place.

- Signup and login with email and password
- Admin and member roles
- Create projects and add members
- Create tasks and assign them to team members
- Track task status and overdue items
- Store data in SQLite with SQLAlchemy

## Project layout

- `app.py` — entry point that starts the backend
- `backend/app.py` — Flask app, models, forms, and routes
- `frontend/templates/` — HTML templates for the app pages
- `frontend/static/css/style.css` — styles and layout
- `requirements.txt` — Python packages
- `Procfile` — deployment entry for Railway or similar platforms

## Run locally

1. Create and activate a virtual environment:
   ```powershell
   python -m venv venv
   .\venv\Scripts\activate
   ```
2. Install dependencies:
   ```powershell
   pip install -r requirements.txt
   ```
3. Run the app:
   ```powershell
   python app.py
   ```
4. Open your browser at:
   ```text
   http://127.0.0.1:5000
   ```

## Configuration

Optionally add a `.env` file to set a custom secret key or database URL:

```env
SECRET_KEY=replace-this-with-a-secret
DATABASE_URL=sqlite:///task_manager.db
```

If no `.env` file is found, the app uses a local SQLite database and a development secret key.

## How to use

1. Sign up for a new account.
2. Log in.
3. Create a project.
4. Add members by email.
5. Create tasks and assign them to teammates.
6. Update task status as work progresses.

## Notes

- Admin users can see every project and task.
- Members see only projects and tasks they are part of.
- The app creates the database automatically at startup if needed.

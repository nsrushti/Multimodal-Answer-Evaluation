# Multimodal Automated Examination and Rubric-Based Answer Evaluation System

## Current MVP scope
- Teacher/student registration and login
- Teacher creates exams, questions, model answers and weighted rubric criteria
- Students submit typed answers, optional mathematical expressions, and diagram image attachments
- A transparent keyword-rubric baseline calculates preliminary marks
- Simple symbolic equation equivalence checks using SymPy
- Results and feedback dashboard
- Diagram submissions and uncertain equation checks are flagged for teacher review

## Requirements
- Python 3.10+
- MySQL Server 8+
- VS Code (recommended)

## Windows setup
1. Install Python 3.10 or later and MySQL Server.
2. Create a MySQL database:
   ```sql
   CREATE DATABASE answer_evaluation CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
   ```
3. Open this project folder in VS Code.
4. Create and activate a virtual environment:
   ```powershell
   py -m venv venv
   .\venv\Scripts\Activate.ps1
   ```
   If PowerShell blocks activation, run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` in that terminal and activate again.
5. Install dependencies:
   ```powershell
   pip install -r requirements.txt
   ```
6. Copy `.env.example` to `.env`. Set your actual MySQL password in DATABASE_URL. Example:
   `mysql+pymysql://root:MyPassword@localhost:3306/answer_evaluation`
7. Run:
   ```powershell
   python app.py
   ```
8. Open http://127.0.0.1:5000
9. Register one account as Teacher and another as Student. Teacher creates an exam and shares its code with the student.

## Rubric authoring
- Each criterion has a mark value.
- Criterion keywords are alternatives separated by `|`.
- All criterion marks must add up to the question's maximum marks.
- The current baseline checks literal keyword presence. It is explainable but will miss some valid paraphrases. Do not treat it as a validated high-stakes grading model.

## Equation input
For the first version, enter expressions in SymPy-compatible syntax, for example:
- `x**2 + 2*x + 1`
- `2*x + 3`
The equation checker compares algebraic equivalence only when both expressions can be safely parsed. It is not a full handwritten-math recognition system.

## Diagram input
Students can attach PNG/JPG/WEBP diagrams. Files are stored locally and linked to the submission. Diagram answers are flagged for teacher review; automatic diagram understanding is a later development phase.

## Important security and academic limitations
- This is a development MVP, not production-ready.
- Registration currently allows a user to choose a teacher role. Restrict teacher account creation before real deployment.
- Add CSRF protection, rate limiting, secure session settings, file scanning, file size/type validation by content, audit logs, and teacher mark-override workflows before production.
- Do not use automated scores as the sole basis for consequential examination decisions until the system is validated against human-marked scripts across subjects, languages, handwriting styles, and question types.

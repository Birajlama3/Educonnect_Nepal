BIT | Semester 8 prediction prototype
Extract the entire ZIP. Open demo/dashboard.html for the prepared synthetic example.
Windows: Python 3.11 or 3.12 recommended. Run Start.bat with internet for initial dependency installation. D runs synthetic data. R uses real files. No records are sent to a server.
Manual option in a Python environment:
python -m pip install -r requirements.txt
python predict.py demo
python predict.py real

Fill real/history.csv with at least two completed batches (semesters 1-8).
Fill real/current.csv with the later students (semesters 1-7 only).
See demo for layout. Use UTF-8 comma-separated CSV. Each row is one student's subject in one semester. Use authorized, de-identified data.
batch = admission year as integer, id = stable anonymous code e.g. S021 within batch, sem = semester number, subject = unique course name in semester, pre = pre-final marks, pre_max = maximum, final = final marks, final_max = maximum. Do not enter zero for missing marks. Verify all courses are present and curricula comparable. Resolve retakes consistently before import.
Use exactly these semester 8 names or edit the four names in predict.py:
NLP
Distributed and Cloud Computing
Supply Chain Analytics
Management and Entrepreneurship

Outputs in selected folder are replaced each run: dashboard.html, predictions.csv, evaluation.csv. Only use outputs after successful runs. Keep private. Selector is not access control.
Each student is one training example. Marks are converted to percentages, then averaged per semester with equal subject weights. Features per exam: mean, last two semester mean, change from first to seventh, standard deviation. Earlier course names are not mapped to later ones. Eight separate Ridge outputs use shared standardized inputs. Fixed alpha 10. Latest completed cohort held out for evaluation against earlier target means. Refit uses all history. Small tests can be unstable. Do not assume Ridge beats the mean or use results for grading. Demo scores do not measure real accuracy.
sample.py regenerates examples and creates missing templates.

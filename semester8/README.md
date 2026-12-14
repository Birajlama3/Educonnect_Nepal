# Semester 8 in VS Code

The `semester8` directory adds a worked example to StudentPrediction. Everything here runs locally. The original demo, real files, launcher and model remain separate.

## Try it now

Open `semester8/BIT_Semester8_Demo.xlsx`. Change a yellow mark on Current, then check Estimates. The workbook updates with fixed model weights. A blank score stops the calculation. A real zero counts.

Open `semester8/sample/results/dashboard.html` in a browser to see the saved report. No server or Python installation is needed for this view.

## Update results when you save CSV files

Run these commands in a terminal opened at the StudentPrediction project root. Use your existing Python environment. On macOS you may need `python3` in place of `python`. If the packages are missing, run `python -m pip install -r requirements.txt` once.

```sh
python semester8/auto_update.py sample --open
```

Edit `semester8/sample/current.csv` or `semester8/sample/history.csv`. When you save, the script checks both files, trains and evaluates the model, then writes new reports in `semester8/sample/results/`. Refresh the browser after the terminal says Updated. Press Ctrl+C to stop. The watcher runs only while this command is active. Add `--once` for a single run. The standalone Excel workbook and CSV files are independent.

## When the college sends marks

Use one of the following pairs. Keep all data local and use anonymous student codes. Do not mix real records with the synthetic sample.

| Input folder | Columns | Command from StudentPrediction |
| --- | --- | --- |
| semester8/college | Extended format in the blank CSV files | `python semester8/auto_update.py college --open` |
| real | Original eight-column layout | `python semester8/auto_update.py real --open` |
| demo | Original synthetic example | `python semester8/auto_update.py demo --open` |

Each mode writes to a results subfolder in its input folder. A failed validation leaves earlier reports in place. Check the timestamp and terminal before relying on them. The old Start.bat retains its original behavior.

Use UTF-8 CSV. In history.csv, include two or more completed batches, with semesters 1 through 8. In current.csv, include later students and only semesters 1 through 7. Each row represents one student, semester, subject and attempt. The extended example assumes one comparable curriculum and the same set of subjects for each prior semester across students. If your college uses different electives or marking rules, review the mapping before training.

| Extended columns | Meaning |
| --- | --- |
| batch_year, student_id, semester | Numeric entry year, unique anonymous code across all batches, semester number. Use the same code throughout a student's record. |
| subject_code, subject_name | Use consistent names and codes. The sample uses NLP, DCC, SCA and PME in semester 8. Pass `--codes CODE1 CODE2 CODE3 CODE4` for different target codes. |
| pre_marks, pre_full, final_marks, final_full | First exam marks and positive maxima for each exam. These maxima can vary by subject in the CSV version. |
| attempt | Regular for the first sitting. Back for retakes, which this version excludes. |
| pre_status, final_status | Present, Absent or Pending. Leave missing marks blank. The prototype stops if a regular result is incomplete so you can review the data. |
| curriculum | Common version code for comparable courses. |
| attendance_pct, assignment_out_of_10, practical_out_of_20, credits | Optional illustrative fields. Leave blank if unavailable or recorded on a different scale. These do not enter the model. |

## Reproduce the example

The expanded sample has 63 fictional past students across 2021, 2022 and 2023. Each has five subjects per earlier semester and four in semester 8. Student 101 has 35 prior subject results. The names, codes, 40 and 60 mark scales and scores are examples. Running `python semester8/make_sample.py` generates a fresh copy under regenerated with seed 20261213. The simulation uses a student level and trend with random semester, course and exam variation. Student 101 has a fixed example history.

The two scripts use separate model settings. The original project keeps Ridge alpha 10 and sample standard deviations. The new example uses Ridge alpha 1 and population standard deviations. For each exam, the new example averages subject percentages per semester, then derives the seven-semester mean, the last two semesters' mean, the change from semester 1 to 7 and the standard deviation. The eight features are standardized on training data. The most recent past batch stays out of the first fit. The report compares absolute errors with a training-mean baseline. After evaluation the model refits on all past students and clips percentages to 0–100. The test does not establish accuracy on real students.

The extended results folder contains predictions.csv, evaluation.csv, test_results.csv, features.csv, model.json and dashboard.html. All students are included in the dashboard file. Keep reports private. No background service is installed.

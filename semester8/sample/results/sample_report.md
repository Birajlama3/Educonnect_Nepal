# BIT semester 8 | Student performance prediction

**Synthetic data experiment** • All marks and IDs in this exercise are simulated. Results describe this sample only.

## 1. Data and goal

We used 2,457 historical course records for 63 students and 105 current course records for 3 students. Each student receives a pre-final and a final estimate for each of four subjects. A course row is one observation within a student's history. The model uses one feature vector per student.

## 2. From raw marks to features

The program checks regular attempts, mark ranges, semester coverage, consistent courses and separation of historical and current students. It skipped 0 back-exam rows. Each exam percentage equals 100 × marks earned / full marks. For example, 26 out of 40 is 65%.

For each exam type, the model averages course percentages within each semester. It then calculates the seven-semester mean, the mean of semesters 6 and 7, semester 7 minus semester 1, and the population standard deviation. This gives eight inputs. Attendance, assignments, practical marks, IDs and credits are excluded from the fitted features.

## 3. Training and evaluation

The main split uses 42 students from 2019, 2020 for training and 21 students from 2021 for testing. Scaling is fitted on the training students. Semester 8 marks serve only as targets. Each comparison trains on batches earlier than its test year.

Mean absolute error (MAE) in percentage points, lower is better.

| Test year | Train | Test | Ridge | Random forest | Linear regression | Earlier batch mean |
|---|---:|---:|---:|---:|---:|---:|
| 2021 | 42 | 21 | 5.68 | 5.85 | 5.91 | 8.95 |
| 2020 | 21 | 21 | 6.29 | 7.94 | 6.39 | 13.23 |

Across 168 held-out exam estimates, Ridge had an MAE of **5.68 points** and a root mean squared error of 7.04 points. The earlier batch mean had an MAE of 8.95 points. 84 estimates were within 5 points and 32 missed by more than 10 points. A 75% estimate for an 80% result has a 5-point error. MAE is an average, so individual errors can be larger.

## 4. Current estimates

We refitted standardized Ridge regression (alpha = 1) on all 63 historical students. The following 24 estimated percentages have no observed semester 8 outcomes for validation.

| Student | Subject | Pre-final | Final |
|---|---|---:|---:|
| 101 | NLP | 76.9% | 77.4% |
| 101 | DCC | 79.7% | 80.2% |
| 101 | SCA | 78.0% | 80.3% |
| 101 | PME | 79.3% | 82.3% |
| 102 | NLP | 63.3% | 63.2% |
| 102 | DCC | 64.6% | 66.4% |
| 102 | SCA | 64.0% | 66.5% |
| 102 | PME | 65.5% | 68.2% |
| 103 | NLP | 69.8% | 74.3% |
| 103 | DCC | 74.3% | 76.0% |
| 103 | SCA | 74.4% | 76.8% |
| 103 | PME | 75.9% | 79.9% |

NLP stands for Natural Language Processing, DCC for Distributed and Cloud Computing, SCA for Supply Chain Analytics and PME for Principles of Management and Entrepreneurship in IT.

## 5. Interpretation and limits

Synthetic records can contain simpler patterns than real course results. The eight predictions per student are related. The test group is small, and model comparison uses the same cohorts. A separate, authorized later cohort would be needed to measure real-world performance. These estimates are for demonstration only and should never determine grades or academic decisions.

## Reproduction

Run the supplied sample_report.py from the project root. The results folder includes the dashboard, input features, fitted coefficients, predictions, per-exam errors, model comparisons and test outcomes. Input file SHA-256 fingerprints for this run follow.

- history.csv  `5614eba8675f7fcb20bce8cc82b72f1471b5c75a6995cbff3ebbc72f0736c436`
- current.csv  `6aaa307ad54784e3d40dfede7a344e4beffaea6173c1adcbae0194115c4c64f4`

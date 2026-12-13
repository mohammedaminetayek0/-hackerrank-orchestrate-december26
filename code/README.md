# HackerRank Orchestrate - December 2026 Solution

## Overview
This solution implements an autonomous marketing campaign allocation agent that processes 500 marketing requests across 30 client campaigns. It queries campaign briefs, case scopes, delivery reports, outcome reports, secondary reports, AB tests, and video segment metrics, ensuring all allocations respect client budgets, eligibility, and secondary metric limits.

## Setup Instructions
1. Ensure Python 3.10+ is installed.
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Ensure the dataset folder is located at the parent directory or relative root (`dataset/`).

## Running the Solution
To generate `output.csv` at the root directory:
```bash
python main.py
```

## Running the Evaluator
To run the evaluation script and generate `evaluation/evaluation.md`:
```bash
python evaluation/main.py
```

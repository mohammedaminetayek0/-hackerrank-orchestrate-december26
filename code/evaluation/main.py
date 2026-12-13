import os
import pandas as pd
import json

def run_evaluation(output_csv='output.csv', eval_md_path='code/evaluation/evaluation.md'):
    print(f"Evaluating {output_csv}...")
    if not os.path.exists(output_csv):
        print(f"Error: {output_csv} not found.")
        return

    df = pd.read_csv(output_csv)
    verdicts = []
    
    for idx, row in df.iterrows():
        case_id = str(row['case_id'])
        issues = []
        
        # Check for mandatory JSON structure
        for col in ['allocations_json', 'decision_metrics_json', 'creative_recommendations_json', 'comparisons_json', 'evidence_refs_json']:
            try:
                data = json.loads(row[col])
                if not isinstance(data, list):
                    issues.append(f"{col} is not a list")
            except Exception as e:
                issues.append(f"{col} invalid JSON: {e}")
        
        verdict = "PASS" if not issues else "FAIL"
        verdicts.append(f"### Case {case_id}\n- **Verdict**: {verdict}\n- **Reason**: {'; '.join(issues) if issues else 'Matches schema'}\n")

    os.makedirs(os.path.dirname(eval_md_path), exist_ok=True)
    with open(eval_md_path, 'w', encoding='utf-8') as f:
        f.write("# Evaluation Results\n\n")
        f.writelines(verdicts)
    print(f"Evaluation report saved to {eval_md_path}")

if __name__ == '__main__':
    run_evaluation()

#!/usr/bin/env python3

import re
from pathlib import Path
import pandas as pd
import numpy as np

# List all experiment directories to process
ROOTS = [
    "results-cl_https_storage_total",
    "results-cl_s3_storage_total",
    "results-cl_https_active_cacheOFF_total",
    "results-cl_s3_active_cacheOFF_total",
    "results-cl_https_active_cacheON_total",
    "results-cl_s3_active_cacheON_total",
    "results-ta_https_storage_total",
    "results-ta_s3_storage_total",
    "results-ta_https_active_cacheOFF_total",
    "results-ta_s3_active_cacheOFF_total",
    "results-ta_https_active_cacheON_total",
    "results-ta_s3_active_cacheON_total",
]


def get_nusers(path):
    """Extract nUsers from a directory name like 'job_123_users_16'."""
    match = re.search(r"_users_(\d+)$", path.name)
    if match:
        return int(match.group(1))
    return None


def read_summary(summary_file):
    """Read runtime_seconds from user_summary.txt."""
    df = pd.read_csv(summary_file, sep=r"\s+")
    df["runtime_seconds"] = pd.to_numeric(
        df["runtime_seconds"],
        errors="coerce",
    )
    return df


def load_experiment(root_path):
    """Load all user summary files for a single experiment directory."""
    print(f"Loading data from: {root_path}")
    rows = []

    summary_files = sorted(
        root_path.glob("job_*_users_*/user_summary.txt"),
        key=lambda p: get_nusers(p.parent) or 0,
    )

    if not summary_files:
        print(f"  WARNING: No user_summary.txt files found in {root_path}")
        return None

    for summary_file in summary_files:
        nusers = get_nusers(summary_file.parent)
        if nusers is None:
            continue

        df = read_summary(summary_file)
        df["nUsers"] = nusers
        rows.append(df)

    if not rows:
        return None

    return pd.concat(rows, ignore_index=True)


def compute_box_whisker_stats(df):
    """Compute Box & Whisker metrics for each nUsers value."""
    stats_list = []
    
    for nusers in sorted(df["nUsers"].unique()):
        runtimes = df[df["nUsers"] == nusers]["runtime_seconds"].dropna()
        if runtimes.empty:
            continue
            
        q1 = np.percentile(runtimes, 25)
        median = np.median(runtimes)
        mean_val = np.mean(runtimes)
        q3 = np.percentile(runtimes, 75)
        iqr = q3 - q1
        print ("nUsers, mean, std", nusers, mean_val, np.std(runtimes))
        
        # Standard box plot whiskers (1.5 * IQR or min/max within fence)
        lower_fence = q1 - 1.5 * iqr
        upper_fence = q3 + 1.5 * iqr
        
        whisker_low = runtimes[runtimes >= lower_fence].min()
        whisker_high = runtimes[runtimes <= upper_fence].max()
        
        stats_list.append({
            "nUsers": nusers,
            "Count": len(runtimes),
            "Min": runtimes.min(),
            "Whisker_Low": whisker_low,
            "Q1": q1,
            "Median": median,
            "Mean": mean_val,
            "Q3": q3,
            "Whisker_High": whisker_high,
            "Max": runtimes.max(),
        })
        
    return pd.DataFrame(stats_list)


def format_latex_table(stats_df, exp_name):
    """Generate LaTeX table code snippet for a single experiment."""
    sanitized_exp_name = exp_name.replace("_", r"\_")
    
    latex_code = []
    latex_code.append(r"\begin{table}[htbp]")
    latex_code.append(r"  \centering")
    latex_code.append(f"  \\caption{{Box-and-Whisker Runtime Metrics for \\texttt{{{sanitized_exp_name}}}}}")
    latex_code.append(f"  \\label{{tab:{exp_name}}}")
    latex_code.append(r"  \small")
    latex_code.append(r"  \begin{tabular}{cccccccccc}")
    latex_code.append(r"    \toprule")
    latex_code.append(r"    \textbf{nUsers} & \textbf{Count} & \textbf{Min (s)} & \textbf{Low Whisk} & \textbf{Q1 (s)} & \textbf{Median (s)} & \textbf{Mean ($*$) (s)} & \textbf{Q3 (s)} & \textbf{High Whisk} & \textbf{Max (s)}  \\")
    latex_code.append(r"    \midrule")

    for _, row in stats_df.iterrows():
        line = (
            f"    {int(row['nUsers'])} & "
            f"{int(row['Count'])} & "
            f"{row['Min']:.3f} & "
            f"{row['Whisker_Low']:.3f} & "
            f"{row['Q1']:.3f} & "
            f"{row['Median']:.3f} & "
            f"\\textbf{{{row['Mean']:.3f}}} & "
            f"{row['Q3']:.3f} & "
            f"{row['Whisker_High']:.3f} & "
            f"{row['Max']:.3f} \\\\"
        )
        latex_code.append(line)

    latex_code.append(r"    \bottomrule")
    latex_code.append(r"  \end{tabular}")
    latex_code.append(r"\end{table}")
    latex_code.append("\n")
    
    return "\n".join(latex_code)


def main():
    output_filename = Path("experiment_box_whisker_tables.tex")
    
    # Write standalone LaTeX document header
    latex_doc = [
        r"\documentclass[10pt,a4paper]{article}",
        r"\usepackage[margin=0.5in]{geometry}",
        r"\usepackage{booktabs}",
        r"\usepackage{caption}",
        r"\usepackage{hyperref}",
        r"\title{Box-and-Whisker Experiment Summary Tables}",
        r"\author{PyActiveStorage Concurrency Testing}",
        r"\date{\today}",
        r"\begin{document}",
        r"\maketitle",
        r"\section{Experiment Runtime Metrics}",
        r"This document collates all box-and-whisker metrics across all tested experiments. The mean runtime (indicated with $*$ in the plots) is highlighted in bold.",
        r"\clearpage",
        ""
    ]

    count = 0
    for root_str in ROOTS:
        root_path = Path(root_str)
        if not root_path.exists():
            print(f"Skipping missing directory: {root_str}")
            continue

        df = load_experiment(root_path)
        if df is not None and not df.empty:
            stats_df = compute_box_whisker_stats(df)
            table_latex = format_latex_table(stats_df, root_path.name)
            latex_doc.append(table_latex)
            count += 1

    # Close LaTeX document environment
    latex_doc.append(r"\end{document}")

    # Save to file
    with open(output_filename, "w", encoding="utf-8") as f:
        f.write("\n".join(latex_doc))

    print(f"\nSuccessfully generated {count} tables in '{output_filename}'.")


if __name__ == "__main__":
    main()
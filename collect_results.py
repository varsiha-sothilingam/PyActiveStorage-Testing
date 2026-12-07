#!/usr/bin/env python3

import re
import sys
from pathlib import Path
import statistics

import math
import numpy as np
import matplotlib
matplotlib.use("Agg")  # Save plots without a graphical display
import matplotlib.pyplot as plt

import warnings


ELAPSED_PATTERN = re.compile(r"Time elapsed:\s*([0-9.]+)")

ELAPSED_PATTERN_NORED = re.compile(r"Time to reduce chunk-noReductionist:\s*([0-9.]+)")

CHUNK_TIME_PATTERN = re.compile(
    r"Time to reduce chunk:\s*"
    r"([+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)"
)

CHUNK_TIME_PATTERN_NORED = re.compile(
    r"Time to reduce chunk-noReductionist:\s*"
    r"([+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)"
)

CHUNK_TIME_PATTERN_NORED_s3 = re.compile(
    r"Time to reduce s3 chunk locally:\s*"
    r"([+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)"
)

CHUNK_TIME_PATTERN_s3 = re.compile(
    r"Time to reduce s3 chunk \(via reductionist\): \s*"
    r"([+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)"
)


def process_directory(directory):
    directory = Path(directory)

    if not directory.is_dir():
        raise ValueError(f"Not a directory: {directory}")

    results = []

    log_files = sorted(
        directory.glob("user_*.log"),
        key=lambda p: int(re.search(r"user_(\d+)\.log$", p.name).group(1))
        if re.search(r"user_(\d+)\.log$", p.name)
        else float("inf")
    )

    for log_file in log_files:
        match = re.match(r"user_(\d+)\.log$", log_file.name)
        if not match:
            continue

        user_id = int(match.group(1))
        elapsed_time = None

        # Read elapsed time from log
        with log_file.open() as f:
            for line in f:
                match = ELAPSED_PATTERN.search(line)
                if match:
                    elapsed_time = match.group(1)

        if elapsed_time is None:
            print(f"WARNING: No 'Time elapsed:' found in {log_file}")
            continue

        results.append((user_id, elapsed_time))

    # Output file
    output_file = directory / f"user_summary_{directory.name}.txt"

    with output_file.open("w") as f:
        f.write("user\telapsed_seconds\n")

        for user_id, elapsed_time in results:
            f.write(f"{user_id}\t{elapsed_time}\n")

    print(f"Wrote {len(results)} users to {output_file}")



def analyze_elapsed_times(summary_file):
    summary_file = Path(summary_file)

    if not summary_file.is_file():
        raise ValueError(f"File not found: {summary_file}")

    times = []

    with summary_file.open() as f:
        header = f.readline().strip().split("\t")

        if "elapsed_seconds" not in header:
            raise ValueError(
                f"Missing elapsed_seconds column in {summary_file}"
            )

        elapsed_index = header.index("elapsed_seconds")

        for line_number, line in enumerate(f, start=2):
            if not line.strip():
                continue

            columns = line.strip().split("\t")

            try:
                value = float(columns[elapsed_index])
                if not (value >= 0 and value < float("inf")):
                    raise ValueError
                times.append(value)
            except (ValueError, IndexError):
                print(
                    f"WARNING: Invalid elapsed time at "
                    f"{summary_file}:{line_number}"
                )

    if not times:
        print(f"WARNING: No valid elapsed times in {summary_file}")
        return None

    times.sort()
    n = len(times)

    # Quartiles using the median-of-halves method
    median = statistics.median(times)
    if n == 1:
        q1 = q3 = median
    else:
        lower_half = times[:n // 2]
        upper_half = times[(n + 1) // 2:]
        q1 = statistics.median(lower_half)
        q3 = statistics.median(upper_half)

    iqr = q3 - q1

    # Tukey outlier thresholds
    lower_fence = q1 - 1.5 * iqr
    upper_fence = q3 + 1.5 * iqr
    outliers = [x for x in times if x < lower_fence or x > upper_fence]

    # Whiskers: most extreme observations within the fences
    non_outliers = [
        x for x in times if lower_fence <= x <= upper_fence
    ]

    stats = {
        "file": summary_file.name,
        "count": n,
        "mean": statistics.mean(times),
        "median": median,
        "std_dev": statistics.stdev(times) if n > 1 else 0.0,
        "min": times[0],
        "q1": q1,
        "q3": q3,
        "max": times[-1],
        "iqr": iqr,
        "lower_whisker": min(non_outliers) if non_outliers else None,
        "upper_whisker": max(non_outliers) if non_outliers else None,
        "lower_fence": lower_fence,
        "upper_fence": upper_fence,
        "outlier_count": len(outliers),
        "outliers": outliers,
    }

    print(f"\nStatistics for {summary_file.name}")
    print("-" * 45)

    for key, value in stats.items():
        if key != "file":
            print(f"{key:18s}: {value}")

    return stats



def analyze_chunk_reduction_times(directory, pattern):
    directory = Path(directory)

    if not directory.is_dir():
        raise ValueError(f"Not a directory: {directory}")

    # Read all chunk-reduction times for each user
    user_times = {}

    log_files = sorted(
        directory.glob("user_*.log"),
        key=lambda p: int(
            re.fullmatch(r"user_(\d+)\.log", p.name).group(1)
        ) if re.fullmatch(r"user_(\d+)\.log", p.name)
        else float("inf")
    )

    for log_file in log_files:
        match = re.fullmatch(r"user_(\d+)\.log", log_file.name)
        if not match:
            continue

        user_id = int(match.group(1))
        times = []

        with log_file.open() as f:
            for line in f:
                match = pattern.search(line)

                if match:
                    value = float(match.group(1))

                    if math.isfinite(value) and value >= 0:
                        times.append(value)

        if times:
            user_times[user_id] = times
        else:
            print(
                f"WARNING: No valid chunk-reduction times in "
                f"{log_file}"
            )

    if not user_times:
        print(f"WARNING: No chunk-reduction data in {directory}")
        return

    # Sort users consistently by ID
    user_ids = sorted(user_times)
    all_times = np.concatenate(
        [user_times[user_id] for user_id in user_ids]
    )

    # One set of shared bin edges for every plot
    bin_edges = np.histogram_bin_edges(all_times, bins=100)

    # Output directory
    plot_dir = directory / "plots"
    plot_dir.mkdir(exist_ok=True)

    # --------------------------------------------------
    # A. Individual histograms: one subplot per user
    # --------------------------------------------------
    n_users = len(user_ids)
    n_cols = 8 if n_users >= 8 else n_users
    n_rows = math.ceil(n_users / n_cols)

    fig, axes = plt.subplots(
        n_rows,
        n_cols,
        figsize=(24, max(3, n_rows * 2.2)),
        sharex=True,
        sharey=True,
        squeeze=False,
    )

    for i, user_id in enumerate(user_ids):
        ax = axes.flat[i]
        times = user_times[user_id]

        ax.hist(
            times,
            bins=bin_edges,
            color="steelblue",
            edgecolor="white",
            linewidth=0.3,
        )

        ax.set_title(f"User {user_id}", fontsize=8)
        ax.tick_params(axis="both", labelsize=6)

    # Hide unused panels
    for i in range(n_users, n_rows * n_cols):
        axes.flat[i].set_visible(False)

    fig.supxlabel("Time to reduce chunk (seconds)")
    fig.supylabel("Number of chunk reductions")
    fig.suptitle(
        f"Chunk-reduction time distributions by user "
        f"({n_users} users)",
        fontsize=14,
    )

    fig.tight_layout(rect=[0.02, 0.02, 1, 0.97])

    fig.savefig(
        plot_dir / "chunk_histograms_by_user.png",
        dpi=200,
        bbox_inches="tight",
    )
    fig.savefig(
        plot_dir / "chunk_histograms_by_user.pdf",
        bbox_inches="tight",
    )
    plt.close(fig)

    # --------------------------------------------------
    # B. Pooled histogram: all users combined
    # --------------------------------------------------
    fig, ax = plt.subplots(figsize=(10, 6))

    ax.hist(
        all_times,
        bins=bin_edges,
        color="darkorange",
        edgecolor="white",
    )

    ax.set_xlabel("Time to reduce chunk (seconds)")
    ax.set_ylabel("Number of chunk reductions")
    ax.set_title(
        f"Pooled chunk-reduction times "
        f"({n_users} users, {len(all_times)} observations)"
    )
    ax.grid(axis="y", alpha=0.25)

    fig.tight_layout()
    fig.savefig(
        plot_dir / "chunk_histogram_all_users.png",
        dpi=200,
        bbox_inches="tight",
    )
    fig.savefig(
        plot_dir / "chunk_histogram_all_users.pdf",
        bbox_inches="tight",
    )
    plt.close(fig)

    # --------------------------------------------------
    # C. Heatmap: users versus time bins
    # --------------------------------------------------
    counts = np.array([
        np.histogram(user_times[user_id], bins=bin_edges)[0]
        for user_id in user_ids
    ])

    # Put each user's counts on the same colour scale
    fig_height = max(8, n_users * 0.18)
    fig, ax = plt.subplots(
        figsize=(12, fig_height)
    )

    mesh = ax.pcolormesh(
        bin_edges,
        np.arange(n_users + 1),
        counts,
        cmap="viridis",
        shading="flat",
    )

    # Label each row with its user ID
    ax.set_yticks(
        np.arange(n_users) + 0.5,
        labels=[str(uid) for uid in user_ids],
    )
    ax.invert_yaxis()

    ax.set_xlabel("Time to reduce chunk (seconds)")
    ax.set_ylabel("User ID")
    ax.set_title("Chunk-reduction time heatmap by user")

    colorbar = fig.colorbar(mesh, ax=ax)
    colorbar.set_label("Number of chunk reductions per bin")

    fig.tight_layout()
    fig.savefig(
        plot_dir / "chunk_reduction_heatmap.png",
        dpi=200,
        bbox_inches="tight",
    )
    fig.savefig(
        plot_dir / "chunk_reduction_heatmap.pdf",
        bbox_inches="tight",
    )
    plt.close(fig)

    print(f"\nChunk-reduction analysis for {directory}")
    print(f"Users analysed: {n_users}")
    print(f"Total observations: {len(all_times)}")
    print(f"Mean time: {np.mean(all_times):.6f} seconds")
    print(f"Median time: {np.median(all_times):.6f} seconds")
    print(f"Plots saved in: {plot_dir}")





def compare_chunk_reduction_histograms(
    directory1,
    pattern1,
    label1,
    directory2,
    pattern2,
    label2,
    bins=100,
):
    """
    Overlay the chunk-reduction time distributions from two experiments.
    """

    def collect_times(directory, pattern):
        directory = Path(directory)

        if not directory.is_dir():
            raise ValueError(f"Not a directory: {directory}")

        all_times = []

        log_files = sorted(
            directory.glob("user_*.log"),
            key=lambda p: int(
                re.fullmatch(r"user_(\d+)\.log", p.name).group(1)
            ) if re.fullmatch(r"user_(\d+)\.log", p.name)
            else float("inf")
        )

        for log_file in log_files:
            with log_file.open() as f:
                for line in f:
                    match = pattern.search(line)

                    if match:
                        value = float(match.group(1))

                        if math.isfinite(value) and value >= 0:
                            all_times.append(value)

        if not all_times:
            raise ValueError(
                f"No valid chunk-reduction times found in {directory}"
            )

        return np.array(all_times)

    # Collect observations from both experiments
    times1 = collect_times(directory1, pattern1)
    times2 = collect_times(directory2, pattern2)

    MAX_TIME = 1.0

    # Shared bin edges for a fair comparison
    if MAX_TIME is not None:
        bin_edges = np.linspace(0, MAX_TIME, bins + 1)
    else:
        combined_times = np.concatenate((times1, times2))
        bin_edges = np.histogram_bin_edges(combined_times, bins=bins)

    # Save plot in the first experiment's plots directory
    plot_dir = Path(directory1) / "plots"
    plot_dir.mkdir(exist_ok=True)

    fig, ax = plt.subplots(figsize=(11, 6))


    ax.hist(
        times1,
        bins=bin_edges,
        alpha=0.55,
        color="steelblue",
        edgecolor="black",
        linewidth=0.4,
        label=f"{label1} (n={len(times1)})",
    )

    ax.hist(
        times2,
        bins=bin_edges,
        alpha=0.55,
        color="darkorange",
        edgecolor="black",
        linewidth=0.4,
        label=f"{label2} (n={len(times2)})",
    )


    if MAX_TIME is not None:
        ax.set_xlim(0, MAX_TIME)

    ax.set_xlabel("Time to reduce chunk (seconds)")
    ax.set_ylabel("Number of chunk reductions")

    ax.set_title(
        "Comparison of chunk-reduction time distributions"
    )

    ax.legend()
    ax.grid(axis="y", alpha=0.25)

    fig.tight_layout()

    fig.savefig(
        plot_dir / "chunk_histogram_experiment_comparison.png",
        dpi=200,
        bbox_inches="tight",
    )

    fig.savefig(
        plot_dir / "chunk_histogram_experiment_comparison.pdf",
        bbox_inches="tight",
    )

    plt.close(fig)

    # Print comparison statistics
    print("\nChunk-reduction experiment comparison")
    print("-" * 55)

    for label, times in [
        (label1, times1),
        (label2, times2),
    ]:
        print(f"\n{label}")
        print(f"Observations: {len(times)}")
        print(f"Mean:         {np.mean(times):.6f} seconds")
        print(f"Median:       {np.median(times):.6f} seconds")
        print(f"Std deviation:{np.std(times):.6f} seconds")
        print(f"Min:          {np.min(times):.6f} seconds")
        print(f"Max:          {np.max(times):.6f} seconds")

    print(f"\nComparison plots saved in: {plot_dir}")



if __name__ == "__main__":

    #analyze_chunk_reduction_times
    chunk_reduction_directories_noRed = [
        #"/home/users/varsiha/PyActiveStorage-Testing/concurrentTesting/results-concurrent-test/job_58933878_users_96"
        #"/home/users/varsiha/PyActiveStorage-Testing/concurrentTesting/results-cacheTesting-cl-s3-chunktimes/job_64268800_users_48-cacheON",
        "/home/users/varsiha/PyActiveStorage-Testing/concurrentTesting/results-cacheTesting-cl-s3-chunktimes/job_64268800_users_48-s3-cacheON",
        "/home/users/varsiha/PyActiveStorage-Testing/concurrentTesting/results-cacheTesting-cl-s3-chunktimes/job_64276944_users_48-https-cacheON"
    ]
    for directory in chunk_reduction_directories_noRed:
        try:
            process_directory(directory)


        except ValueError as e:
            print(f"ERROR: {e}", file=sys.stderr)

    analyze_chunk_reduction_times(chunk_reduction_directories_noRed[1],CHUNK_TIME_PATTERN)
    analyze_chunk_reduction_times(chunk_reduction_directories_noRed[0],CHUNK_TIME_PATTERN_s3)

    compare_chunk_reduction_histograms(
        directory1=chunk_reduction_directories_noRed[0],
        pattern1=CHUNK_TIME_PATTERN_s3,
        label1="S3 cache ON",
        directory2=chunk_reduction_directories_noRed[1],
        pattern2=CHUNK_TIME_PATTERN,
        label2="HTTPS cache ON",
    )

"""
    directories = [
    "/home/users/varsiha/PyActiveStorage-Testing/concurrentTesting/results-concurrent-test-ta/job_58789384_users_96-cacheOFF",
    "/home/users/varsiha/PyActiveStorage-Testing/concurrentTesting/results-concurrent-test-ta/job_58790262_users_1-coldRun",
    "/home/users/varsiha/PyActiveStorage-Testing/concurrentTesting/results-concurrent-test-ta/job_58790864_users_96-cacheON",
    "/home/users/varsiha/PyActiveStorage-Testing/concurrentTesting/results-concurrent-test-ta/job_58811532_users_96-reduceChunkTimes-cacheON",
    "/home/users/varsiha/PyActiveStorage-Testing/concurrentTesting/results-concurrent-test-ta/job_58844047_users_96-reduceChunkTimes-cacheOFF",
    "/home/users/varsiha/PyActiveStorage-Testing/concurrentTesting/results-concurrent-test-ta/job_58846034_users_1-reduceChunkTimes-cacheOFF",
    "/home/users/varsiha/PyActiveStorage-Testing/concurrentTesting/results-concurrent-test-ta/job_58847131_users_48-reduceChunkTimes-cacheOFF"
    ]

    for directory in directories:
        try:
            process_directory(directory)
            
            directory_path = Path(directory)
            summary_file = (
                directory_path
                / f"user_summary_{directory_path.name}.txt"
            )

            analyze_elapsed_times(summary_file)
        except ValueError as e:
            print(f"ERROR: {e}", file=sys.stderr)


    chunk_reduction_directories = [
    "/home/users/varsiha/PyActiveStorage-Testing/concurrentTesting/results-concurrent-test-ta/job_58811532_users_96-reduceChunkTimes-cacheON",
    "/home/users/varsiha/PyActiveStorage-Testing/concurrentTesting/results-concurrent-test-ta/job_58844047_users_96-reduceChunkTimes-cacheOFF",
    "/home/users/varsiha/PyActiveStorage-Testing/concurrentTesting/results-concurrent-test-ta/job_58846034_users_1-reduceChunkTimes-cacheOFF",
    "/home/users/varsiha/PyActiveStorage-Testing/concurrentTesting/results-concurrent-test-ta/job_58847131_users_48-reduceChunkTimes-cacheOFF"
    ]

    for directory in chunk_reduction_directories:
        try:
            analyze_chunk_reduction_times(directory)

        except ValueError as e:
            print(f"ERROR: {e}", file=sys.stderr)

"""


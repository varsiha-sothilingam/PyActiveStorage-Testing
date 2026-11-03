import numpy as np
import matplotlib.pyplot as plt

# Read time values from the file
times = []
#/home/users/varsiha/PyActiveStorage-Testing/timetoreducechunk_slice100-noCache.txt

with open("/home/users/varsiha/PyActiveStorage-Testing/timetoreducechunk_slice100_tmp-var-ta.txt", "r") as f:
    for line in f:
        line = line.strip()
        if line.startswith("Time elapsed:"):
            break
        if line:
            times.append(float(line))

# Print the sum of all time values
print(f"Sum of times: {sum(times):.6f} seconds")
print(f"Number of values: {len(times)}")

# Plot histogram
plt.hist(times, bins=30, edgecolor="black")
plt.xlabel("Time (seconds)")
plt.ylabel("Frequency")
plt.title("Histogram of Time Values")
plt.tight_layout()
plt.savefig("histogram.pdf", bbox_inches="tight")
plt.show()

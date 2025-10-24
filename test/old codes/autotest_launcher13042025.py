import os
import subprocess
from datetime import datetime

# == START TIME ==
global_start_time = datetime.now()

# === PATHS ===
# Base path
PROJECT_ROOT = os.path.join(os.path.expanduser("~/chromebook/chromebookFramework_V0_0_3"))

# Directory paths
AUTOTEST_ROOT = os.path.join(PROJECT_ROOT, "autotest")
AUTOTEST_CLIENT_DIR = os.path.join(AUTOTEST_ROOT, "client")
AUTOTEST_LOCAL = os.path.join(AUTOTEST_CLIENT_DIR, "autotest-local")
TESTS_ROOT = os.path.join(AUTOTEST_CLIENT_DIR, "tests", "autotest-client-tests-master1")
RESULT_DIR = os.path.join(AUTOTEST_CLIENT_DIR, "results", "default")
LOG_DIR = os.path.join(AUTOTEST_ROOT, "logs")

# Reports paths (this will be our custom HTML report)
CUSTOM_HTML_REPORT = os.path.join(RESULT_DIR, "custom_job_report.html")

# == PREP ===
os.makedirs(LOG_DIR, exist_ok=True)
results = []  # This will hold tuples of (test_name, status, duration)

print(f"Running Autotest from: {TESTS_ROOT}")
print("=" * 60)

# === RUN TESTS ====
# Iterate through each test folder
for folder in sorted(os.listdir(TESTS_ROOT)):
    test_path = os.path.join(TESTS_ROOT, folder)
    control_path = os.path.join(test_path, "control")

    # Skip non-folders or missing control files
    if not os.path.isdir(test_path):
        continue
    if not os.path.isfile(control_path):
        print(f"[skipped] {folder} - No control file")
        results.append((folder, "SKIPPED", 0))
        continue

    print(f"[Running] {folder}...")
    log_file = os.path.join(LOG_DIR, f"{folder}.log")

    # Record start time for this test
    test_start = datetime.now()
    try:
        with open(log_file, "w") as log:
            ret = subprocess.run(
                ["python2.7", AUTOTEST_LOCAL, control_path],
                cwd=AUTOTEST_CLIENT_DIR,
                stdout=log,
                stderr=subprocess.STDOUT,
                timeout=300  # Timeout after 5 minutes per test
            )
        status = "PASS" if ret.returncode == 0 else f"FAIL(code {ret.returncode})"
    except subprocess.TimeoutExpired:
        status = "TIMEOUT"
    except Exception as e:
        status = f"ERROR({e})"
    # Record end time for this test
    test_end = datetime.now()
    duration = (test_end - test_start).total_seconds()

    results.append((folder, status, duration))

# === Generate a Custom HTML Test Summary ===
html_content = """<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>Custom Autotest Report</title>
    <style>
        body { font-family: Arial, sans-serif; }
        table { border-collapse: collapse; width: 80%; margin: 20px auto; }
        th, td { border: 1px solid #ddd; padding: 8px; text-align: center; }
        th { background-color: #f2f2f2; }
        tr:nth-child(even){background-color: #f9f9f9;}
    </style>
</head>
<body>
    <h2 style="text-align:center;">Chrombook Autotest Report</h2>
    <table>
        <tr>
            <th>Test Name</th>
            <th>Status</th>
            <th>Duration (s)</th>
        </tr>
"""

for test_name, status, duration in results:
    html_content += f"        <tr><td>{test_name}</td><td>{status}</td><td>{duration:.2f}</td></tr>\n"

# Optionally, include overall elapsed time:
global_end_time = datetime.now()
total_duration = (global_end_time - global_start_time).total_seconds()
html_content += f"""    </table>
    <p style="text-align:center;">Total Execution Time: {total_duration:.2f} seconds</p>
</body>
</html>
"""

# Write the custom HTML report to file
with open(CUSTOM_HTML_REPORT, "w") as f:
    f.write(html_content)

# Print a simple text summary to console
print("\nAll tests completed. Summary:")
for test_name, status, duration in results:
    print(f"{test_name:30s}: {status:15s} | {duration:.2f}s")

print(f"\nDetailed logs directory: {LOG_DIR}")
print(f"Custom HTML summary saved to: {CUSTOM_HTML_REPORT}")

# === OPEN CUSTOM HTML REPORT ===
try:
    subprocess.run(["xdg-open", CUSTOM_HTML_REPORT], check=False)
except Exception as e:
    print(f"Failed to open HTML report: {e}")

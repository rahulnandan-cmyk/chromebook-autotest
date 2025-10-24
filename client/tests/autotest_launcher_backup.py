import os
import subprocess 
from datetime import datetime

# == START TIME ==
start_time = datetime.now()

# === PATHS ===
# Base path
PROJECT_ROOT = os.path.join(os.path.expanduser("~/chromebook/chromebookFramework_V0_0_3"))

# Directory paths
AUTOTEST_ROOT = os.path.join(PROJECT_ROOT, "autotest")

AUTOTEST_CLIENT_DIR = os.path.join(AUTOTEST_ROOT,"client")

AUTOTEST_LOCAL = os.path.join(AUTOTEST_CLIENT_DIR, "autotest-local")

TESTS_ROOT = os.path.join(AUTOTEST_CLIENT_DIR, "tests", "autotest-client-tests-master")

RESULT_DIR = os.path.join(AUTOTEST_CLIENT_DIR, "results","default")
LOG_DIR = os.path.join(AUTOTEST_ROOT, "logs")

#Reports
HTML_REPORT = os.path.join(RESULT_DIR, "job_report.html")

# == PREP ===
# Create log directory if it doesn't exist
os.makedirs(LOG_DIR, exist_ok=True)
results = []

print(f"Running Autotest from:{TESTS_ROOT}")
print("=" * 60)

# === RUN TESTS ====
#iterate through each test folder
for folder in sorted(os.listdir(TESTS_ROOT)):
    test_path = os.path.join(TESTS_ROOT, folder)
    control_path = os.path.join(test_path, "control")

    #skip the non-folders or missing control files
    if not os.path.isdir(test_path):
        continue
    if not os.path.isfile(control_path):
        print(f"[skipped]{folder} - No control file")
        results.append((folder, "SKIPPED"))
        continue

    print(f"[Running]{folder}...")
    log_file = os.path.join(LOG_DIR, f"{folder}.log")

    try:
        with open(log_file, "w") as log:
            ret = subprocess.run(
                ["python2.7", AUTOTEST_LOCAL, control_path],
                cwd=AUTOTEST_CLIENT_DIR,
                stdout= log,
                stderr=subprocess.STDOUT,
                timeout=300 # Timeout after 5 minutes per seconds
            )
        status = "PASS" if ret.returncode == 0 else f"FAIL(code{ret.returncode})"
    except subprocess.TimeoutExpired:
        status = "TIMEOUT"
    except Exception as e:
        status = f"ERROR({e})"
        
    results.append((folder, status))

# === Test SUMMARY ===
timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
report_path = os.path.join(LOG_DIR, f"summary_{timestamp}.txt")
with open(report_path, "w") as report:
    for test, status in results:
        report.write(f"{test}: {status}\n")

print("\n All tests completed. Summary:")
for test, status in results:
    print(f"{test:30s}: {status}")

print(f"\n Detailed logs directory: {LOG_DIR}")
print(f"Summary saved to: {report_path}")

# === OPEN HTML REPORT ===
try:
    subprocess.run(["xdg-open", HTML_REPORT], check=False)
except Exception as e:
    print(f"Failed to open HTML report: {e}")
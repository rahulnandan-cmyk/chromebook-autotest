import os
import subprocess
from datetime import datetime
import logging
import shutil

# Setup paths (normalized)
PROJECT_ROOT = os.path.abspath(os.path.expanduser("~/chromebook/chromebookFramework_V0_0_3"))
AUTOTEST_ROOT = os.path.join(PROJECT_ROOT, "autotest")
AUTOTEST_CLIENT_DIR = os.path.join(AUTOTEST_ROOT, "client")
AUTOTEST_LOCAL = os.path.join(AUTOTEST_CLIENT_DIR, "autotest-local")
TESTS_ROOT = os.path.join(AUTOTEST_CLIENT_DIR, "tests", "autotest-client-tests-master")
LOG_DIR = os.path.join(AUTOTEST_ROOT, "logs")

# Check required paths
for path in [PROJECT_ROOT, AUTOTEST_ROOT, AUTOTEST_CLIENT_DIR, AUTOTEST_LOCAL, TESTS_ROOT]:
    if not os.path.exists(path):
        raise FileNotFoundError(f"Required path missing: {path}")

os.makedirs(LOG_DIR, exist_ok=True)

# Setup logging
logging.basicConfig(
    filename=os.path.join(LOG_DIR, 'autotest_run.log'),
    level=logging.DEBUG,
    format='%(asctime)s %(levelname)s: %(message)s'
)

# Find python2 interpreter robustly
python2_path = shutil.which("python2.7") or shutil.which("python2")
if python2_path is None:
    raise EnvironmentError("Python 2 interpreter not found in PATH")

results = []

logging.info(f"Starting autotest run from {TESTS_ROOT}")

for folder in sorted(os.listdir(TESTS_ROOT)):
    test_path = os.path.join(TESTS_ROOT, folder)
    control_path = os.path.join(test_path, "control")

    if not os.path.isdir(test_path):
        continue
    if not os.path.isfile(control_path):
        logging.warning(f"[skipped] {folder} - No control file")
        results.append((folder, "SKIPPED"))
        continue

    logging.info(f"[Running] {folder}...")
    log_file = os.path.join(LOG_DIR, f"{folder}.log")

    # Prepare environment with PYTHONPATH including AUTOTEST_CLIENT_DIR
    env = os.environ.copy()
    pythonpath = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = f"{AUTOTEST_CLIENT_DIR}:{pythonpath}" if pythonpath else AUTOTEST_CLIENT_DIR

    logging.debug(f"Running command: {python2_path} {AUTOTEST_LOCAL} {control_path}")
    logging.debug(f"PYTHONPATH: {env['PYTHONPATH']}")

    try:
        ret = subprocess.run(
            [python2_path, AUTOTEST_LOCAL, control_path],
            cwd=AUTOTEST_CLIENT_DIR,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            timeout=60,
            env=env,
            text=True
        )
        with open(log_file, "w") as log:
            log.write(ret.stdout)

        if ret.returncode == 0:
            status = "PASS"
        else:
            status = f"FAIL(code{ret.returncode})"
            logging.error(f"Test {folder} failed with code {ret.returncode}. Output:\n{ret.stdout}")

    except subprocess.TimeoutExpired:
        status = "TIMEOUT"
        logging.error(f"{folder} timed out")
    except Exception as e:
        status = f"ERROR({e})"
        logging.error(f"Error running {folder}: {e}")

    results.append((folder, status))

# Write summary
timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
report_path = os.path.join(LOG_DIR, f"summary_{timestamp}.txt")
with open(report_path, "w") as report:
    for test, status in results:
        report.write(f"{datetime.now().isoformat()} - {test}: {status}\n")

logging.info("All tests completed.")
logging.info(f"Summary saved to: {report_path}")

print("\nAll tests completed. Summary:")
for test, status in results:
    print(f"{test:30s}: {status}")

print(f"\nDetailed logs directory: {LOG_DIR}")
print(f"Summary saved to: {report_path}")

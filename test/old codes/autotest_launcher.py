import os
import subprocess
from datetime import datetime
import logging
import shutil
import threading

class AutoTestRunner:
    def __init__(self, enable_multithreading=False):
        self.enable_multithreading = enable_multithreading
        self.results = []
        self.threads = []

        self.setup_paths()
        self.validate_environment()
        self.setup_logging()

    def setup_paths(self):
        self.project_root = os.path.abspath(os.path.expanduser("~/chromebook/chromebookFramework_V0_0_3"))
        self.autotest_root = os.path.join(self.project_root, "autotest")
        self.client_dir = os.path.join(self.autotest_root, "client")
        self.local_runner = os.path.join(self.client_dir, "autotest-local")
        self.tests_root = os.path.join(self.client_dir, "tests", "autotest-client-tests-master")
        self.log_dir = os.path.join(self.autotest_root, "logs")
        os.makedirs(self.log_dir, exist_ok=True)

    def validate_environment(self):
        required_paths = [
            self.project_root, self.autotest_root, self.client_dir,
            self.local_runner, self.tests_root
        ]
        for path in required_paths:
            if not os.path.exists(path):
                raise FileNotFoundError(f"Required path missing: {path}")
        if shutil.which("python2.7") is None:
            raise EnvironmentError("python2.7 interpreter not found in PATH")

    def setup_logging(self):
        logging.basicConfig(
            filename=os.path.join(self.log_dir, 'autotest_run.log'),
            level=logging.DEBUG,
            format='%(asctime)s %(levelname)s: %(message)s'
        )
        print("[INFO] Logging initialized.")

    def run_test(self, folder):
        test_path = os.path.join(self.tests_root, folder)
        control_path = os.path.join(test_path, "control")

        if not os.path.isdir(test_path) or not os.path.isfile(control_path):
            print(f"[SKIPPED] {folder} - No valid test/control file")
            self.results.append((folder, "SKIPPED"))
            return

        print(f"[RUNNING] {folder}...")
        logging.info(f"[Running] {folder}...")

        log_file = os.path.join(self.log_dir, f"{folder}.log")

        try:
            with open(log_file, "w") as log:
                ret = subprocess.run(
                    ["python2.7", self.local_runner, control_path],
                    cwd=self.client_dir,
                    stdout=log,
                    stderr=subprocess.STDOUT,
                    timeout=30
                )
            status = "PASS" if ret.returncode == 0 else f"FAIL(code{ret.returncode})"
        except subprocess.TimeoutExpired:
            status = "TIMEOUT"
            logging.error(f"{folder} timed out")
        except Exception as e:
            status = f"ERROR({e})"
            logging.error(f"Error running {folder}: {e}")

        self.results.append((folder, status))
        print(f"[{status}] {folder}")

    def run_all_tests(self):
        print(f"[INFO] Starting autotest run in: {self.tests_root}")
        logging.info("Autotest run started.")

        folders = sorted(os.listdir(self.tests_root))

        for folder in folders:
            if self.enable_multithreading:
                thread = threading.Thread(target=self.run_test, args=(folder,))
                self.threads.append(thread)
                thread.start()
            else:
                self.run_test(folder)

        # Wait for all threads to complete
        for t in self.threads:
            t.join()

        self.generate_summary()

    def generate_summary(self):
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        summary_file = os.path.join(self.log_dir, f"summary_{timestamp}.txt")

        with open(summary_file, "w") as f:
            for folder, status in self.results:
                f.write(f"{folder}: {status}\n")

        print("\n=== Test Summary ===")
        for folder, status in self.results:
            print(f"{folder:30s}: {status}")
        print(f"\nDetailed logs directory: {self.log_dir}")
        print(f"Summary saved to: {summary_file}")
        logging.info(f"Summary saved to: {summary_file}")


if __name__ == "__main__":
    # Enable multithreading by passing True
    runner = AutoTestRunner(enable_multithreading=False)
    runner.run_all_tests()

def is_real_pass(log_path):
    try:
        with open(log_path, 'r') as f:
            contents = f.read()
            if 'ERROR|' in contents or 'test does not exist' in contents:
                return False
        return True
    except Exception:
        return False


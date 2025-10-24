import os
import logging
import paramiko
from datetime import datetime
import stat
import concurrent.futures
from pathlib import Path
import shutil
import time
import subprocess

class AutoTestRunner:
    COMMAND_TIMEOUT = 300  # seconds

    def __init__(self):
        # SSH Configuration
        self.SSH_HOST = "172.24.135.181"
        self.SSH_PORT = 1088
        self.SSH_USER = "suriyaa"
        self.SSH_PASSWORD = "test@123"
        self.SSH_KEY_PATH = "/home/suriyaa/.ssh/id_rsa"
        self.MAX_WORKERS = 2

        # Path Setup (Local & Remote)
        self.LOCAL_PROJECT_ROOT = "/home/vvdn/chromebook/chromebookFramework_V0_0_3"
        self.LOCAL_AUTOTEST_ROOT = os.path.join(self.LOCAL_PROJECT_ROOT, "autotest")
        self.LOCAL_LOG_DIR = os.path.join(self.LOCAL_AUTOTEST_ROOT, "logs")
        self.REPORT_DIR = os.path.join(self.LOCAL_AUTOTEST_ROOT, "reports")

        self.REMOTE_PROJECT_ROOT = "/home/suriyaa/rahul/chromebookFramework_V0_0_3"
        self.REMOTE_AUTOTEST_ROOT = os.path.join(self.REMOTE_PROJECT_ROOT, "autotest")
        self.REMOTE_AUTOTEST_CLIENT_DIR = os.path.join(self.REMOTE_AUTOTEST_ROOT, "client")
        self.REMOTE_AUTOTEST_LOCAL = os.path.join(self.REMOTE_AUTOTEST_CLIENT_DIR, "autotest-local")
        self.REMOTE_TESTS_ROOT = os.path.join(self.REMOTE_AUTOTEST_CLIENT_DIR, "tests", "autotest-client-tests-master1")
        self.REMOTE_RESULTS_ROOT = os.path.join(self.REMOTE_AUTOTEST_CLIENT_DIR, "results")
        self.REMOTE_LOG_DIR = os.path.join(self.REMOTE_AUTOTEST_ROOT, "logs")

        # Ensure local directories exist
        for path in [self.LOCAL_PROJECT_ROOT, self.LOCAL_AUTOTEST_ROOT, self.LOCAL_LOG_DIR, self.REPORT_DIR]:
            Path(path).mkdir(parents=True, exist_ok=True)

        self.ssh_pool = []

    def clean_local_logs(self):
        """Remove all files and folders in the local logs directory before a new run."""
        if os.path.exists(self.LOCAL_LOG_DIR):
            for entry in os.listdir(self.LOCAL_LOG_DIR):
                path = os.path.join(self.LOCAL_LOG_DIR, entry)
                if os.path.isfile(path):
                    os.remove(path)
                elif os.path.isdir(path):
                    shutil.rmtree(path)

    def ssh_connect(self):
        ssh = paramiko.SSHClient()
        ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        if self.SSH_KEY_PATH and os.path.exists(self.SSH_KEY_PATH):
            ssh.connect(self.SSH_HOST, port=self.SSH_PORT, username=self.SSH_USER, key_filename=self.SSH_KEY_PATH)
        else:
            ssh.connect(self.SSH_HOST, port=self.SSH_PORT, username=self.SSH_USER, password=self.SSH_PASSWORD)
        return ssh

    def _create_ssh_pool(self, size):
        self.ssh_pool = [self.ssh_connect() for _ in range(size)]

    def _close_ssh_pool(self):
        for ssh in self.ssh_pool:
            ssh.close()
        self.ssh_pool = []

    def execute_command(self, ssh, cmd):
        stdin, stdout, stderr = ssh.exec_command(cmd, timeout=self.COMMAND_TIMEOUT)
        output = stdout.read().decode() + stderr.read().decode()
        exit_status = stdout.channel.recv_exit_status()
        return output, exit_status

    def verify_remote_connection(self, ssh):
        try:
            output, status = self.execute_command(ssh, "hostname")
            return status == 0
        except Exception:
            return False

    def get_remote_python2_path(self, ssh):
        for cmd in ["which python2.7", "which python2"]:
            output, status = self.execute_command(ssh, cmd)
            path = output.strip()
            if status == 0 and path and not path.startswith("which:"):
                check_cmd = f"test -x {path} && echo exists || echo missing"
                check_output, _ = self.execute_command(ssh, check_cmd)
                if "exists" in check_output:
                    return path
        raise RuntimeError("Python 2 not found on remote")

    def run_test(self, test_folder, ssh, python2_path):
        log_file = os.path.join(self.LOCAL_LOG_DIR, f"{test_folder}.log")
        logger = logging.getLogger(test_folder)
        logger.handlers.clear()
        handler = logging.FileHandler(log_file)
        formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
        handler.setFormatter(formatter)
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)

        control_file = os.path.join(self.REMOTE_TESTS_ROOT, test_folder, "control")
        remote_log_file = os.path.join(self.REMOTE_LOG_DIR, f"{test_folder}.log")

        # Check control file exists
        output, _ = self.execute_command(ssh, f"test -f {control_file} && echo exists || echo missing")
        if "missing" in output:
            logger.warning(f"[SKIPPED] {test_folder} - control file missing")
            logger.handlers.clear()
            return (test_folder, "SKIPPED", 0.0)

        cmd = f"{python2_path} {self.REMOTE_AUTOTEST_LOCAL} {control_file} > {remote_log_file} 2>&1"
        logger.info(f"Running test: {test_folder}")
        start = time.time()
        output, exit_status = self.execute_command(ssh, cmd)
        duration = time.time() - start

        # Download log file
        try:
            sftp = ssh.open_sftp()
            sftp.get(remote_log_file, log_file)
            sftp.close()
            logger.info(f"Downloaded log file for {test_folder}")
        except Exception as e:
            logger.error(f"Failed to download log file: {e}")

        logger.handlers.clear()
        status = "PASS" if exit_status == 0 else f"FAIL(code {exit_status})"
        return (test_folder, status, duration)

    def run_parallel_tests(self, test_folders, python2_path):
        self._create_ssh_pool(min(self.MAX_WORKERS, len(test_folders)))
        results = []
        with concurrent.futures.ThreadPoolExecutor(max_workers=self.MAX_WORKERS) as executor:
            futures = {
                executor.submit(self.run_test, test_folder, self.ssh_pool[i % len(self.ssh_pool)], python2_path): test_folder
                for i, test_folder in enumerate(test_folders)
            }
            for future in concurrent.futures.as_completed(futures):
                test_folder = futures[future]
                try:
                    result = future.result()
                    results.append(result)
                    print(f"✅ {result[0]:30}: {result[1]}")
                except Exception as e:
                    results.append((test_folder, f"ERROR: {e}", 0.0))
        self._close_ssh_pool()
        return results

    def download_remote_logs(self, ssh):
        sftp = ssh.open_sftp()
        try:
            for filename in sftp.listdir(self.REMOTE_LOG_DIR):
                remote_file = os.path.join(self.REMOTE_LOG_DIR, filename)
                local_file = os.path.join(self.LOCAL_LOG_DIR, filename)
                try:
                    sftp.get(remote_file, local_file)
                except Exception:
                    pass
        finally:
            sftp.close()

    def generate_html_report(self, results):
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        report_file = os.path.join(self.REPORT_DIR, f"autotest_report_{timestamp}.html")
        total_duration = sum(r[2] for r in results)

        html = f"""<!DOCTYPE html>
<html><head><meta charset="UTF-8"><title>Autotest Report {timestamp}</title>
<style>
body {{ font-family: Arial,sans-serif; }}
table {{ border-collapse: collapse; margin: 20px auto; width: 80%; }}
th, td {{ border: 1px solid #ddd; padding: 8px; text-align: center; }}
th {{ background: #f2f2f2; }}
.pass {{ color: green; }}
.fail {{ color: red; }}
.skipped {{ color: orange; }}
.log-link {{ font-family: monospace; }}
</style></head><body>
<h2 style="text-align:center;">Autotest Report - {timestamp}</h2>
<table>
<tr><th>Test Name</th><th>Status</th><th>Duration (s)</th><th>Log File</th></tr>
"""
        for test_name, status, duration in results:
            log_path = os.path.join(self.LOCAL_LOG_DIR, f"{test_name}.log")
            rel_path = os.path.relpath(log_path, os.path.dirname(report_file))
            if os.path.exists(log_path):
                log_link = f'<a href="{rel_path}" class="log-link">View Log</a>'
            else:
                log_link = "N/A"
            cls = "pass" if status == "PASS" else "skipped" if status == "SKIPPED" else "fail"
            html += f"<tr><td>{test_name}</td><td class='{cls}'>{status}</td><td>{duration:.2f}</td><td>{log_link}</td></tr>\n"
        html += f"""</table>
<p style="text-align:center;">Total Duration: {total_duration:.2f} seconds</p>
<p style="text-align:center;"><a href="file://{self.LOCAL_LOG_DIR}">Open Logs Directory</a></p>
</body></html>"""

        with open(report_file, "w") as f:
            f.write(html)
        print(f"\n📊 HTML report generated at: {report_file}")
        return report_file

    def main(self):
        self.clean_local_logs()
        ssh = self.ssh_connect()
        try:
            if not self.verify_remote_connection(ssh):
                print("SSH verification failed. Exiting.")
                return 1

            # Prepare remote environment
            self.execute_command(ssh, f"mkdir -p {self.REMOTE_LOG_DIR}")
            self.execute_command(ssh, f"rm -f {self.REMOTE_LOG_DIR}/*.log")
            self.execute_command(ssh, f"rm -rf {self.REMOTE_RESULTS_ROOT}/*")
            print("Cleaned remote logs and results.")

            python2_path = self.get_remote_python2_path(ssh)
            print(f"Using remote Python2 interpreter: {python2_path}")

            output, _ = self.execute_command(ssh, f"ls -1 {self.REMOTE_TESTS_ROOT}")
            test_folders = [line.strip() for line in output.splitlines() if line.strip()]
            print(f"Found {len(test_folders)} test folders.")

            results = self.run_parallel_tests(test_folders, python2_path)

            self.download_remote_logs(ssh)

            # Write summary file
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            summary_file = os.path.join(self.LOCAL_LOG_DIR, f"summary_{timestamp}.txt")
            with open(summary_file, "w") as f:
                for test, status, duration in results:
                    f.write(f"{datetime.now().isoformat()} - {test}: {status} ({duration:.2f}s)\n")

            # Print summary
            passed = sum(1 for _, s, _ in results if s == "PASS")
            failed = sum(1 for _, s, _ in results if s.startswith("FAIL"))
            skipped = sum(1 for _, s, _ in results if s == "SKIPPED")
            total = len(results)
            print(f"\nSummary: Total={total}, Passed={passed}, Failed={failed}, Skipped={skipped}")

            self.generate_html_report(results)

        finally:
            ssh.close()

if __name__ == "__main__":
    runner = AutoTestRunner()
    runner.main()

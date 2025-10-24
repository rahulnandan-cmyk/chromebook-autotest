import os
import logging
import paramiko
from datetime import datetime
import stat
from pathlib import Path
import subprocess
import shutil

class AutoTestRunner:
    COMMAND_TIMEOUT = 60  # Global timeout for SSH commands in seconds

    def __init__(self):
        # SSH Configuration
        self.SSH_HOST = "172.24.135.181"
        self.SSH_PORT = 1088
        self.SSH_USER = "suriyaa"
        self.SSH_PASSWORD = "test@123"
        self.SSH_KEY_PATH = "/home/suriyaa/.ssh/id_rsa"

        # Path Setup (Local & Remote)
        self.LOCAL_PROJECT_ROOT = "/home/vvdn/chromebook/chromebookFramework_V0_0_3"
        self.LOCAL_AUTOTEST_ROOT = os.path.join(self.LOCAL_PROJECT_ROOT, "autotest")
        self.LOCAL_LOG_DIR = os.path.join(self.LOCAL_AUTOTEST_ROOT, "logs")
        self.REPORT_DIR = os.path.join(self.LOCAL_AUTOTEST_ROOT, "reports")

        self.REMOTE_PROJECT_ROOT = "/home/suriyaa/rahul/chromebookFramework_V0_0_3"
        self.REMOTE_AUTOTEST_ROOT = os.path.join(self.REMOTE_PROJECT_ROOT, "autotest")
        self.REMOTE_AUTOTEST_CLIENT_DIR = os.path.join(self.REMOTE_AUTOTEST_ROOT, "client")
        self.REMOTE_AUTOTEST_LOCAL = os.path.join(self.REMOTE_AUTOTEST_CLIENT_DIR, "autotest-local")
        self.REMOTE_TESTS_ROOT = os.path.join(self.REMOTE_AUTOTEST_CLIENT_DIR, "tests", "autotest-client-tests-master2")
        self.REMOTE_RESULTS_ROOT = os.path.join(self.REMOTE_AUTOTEST_CLIENT_DIR, "results")
        self.REMOTE_LOG_DIR = os.path.join(self.REMOTE_AUTOTEST_ROOT, "logs")

        # Ensure local directories exist
        for path in [self.LOCAL_PROJECT_ROOT, self.LOCAL_AUTOTEST_ROOT, self.LOCAL_LOG_DIR, self.REPORT_DIR]:
            os.makedirs(path, exist_ok=True)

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
        try:
            if self.SSH_KEY_PATH and os.path.exists(self.SSH_KEY_PATH):
                ssh.connect(self.SSH_HOST, port=self.SSH_PORT, username=self.SSH_USER, key_filename=self.SSH_KEY_PATH)
            else:
                ssh.connect(self.SSH_HOST, port=self.SSH_PORT, username=self.SSH_USER, password=self.SSH_PASSWORD)
            return ssh
        except Exception as e:
            print(f"SSH connection failed: {e}")
            raise

    def execute_command(self, ssh, remote_command):
        try:
            stdin, stdout, stderr = ssh.exec_command(remote_command, timeout=self.COMMAND_TIMEOUT)
            output = stdout.read().decode("utf-8") + stderr.read().decode("utf-8")
            exit_status = stdout.channel.recv_exit_status()
            return output, exit_status
        except Exception as e:
            print(f"Command execution failed: {e}")
            return f"Execution Error: {e}", -1

    def get_remote_python2_path(self, ssh):
        for cmd in ["which python2.7", "which python2"]:
            output, status = self.execute_command(ssh, cmd)
            path = output.strip()
            if status == 0 and path and not path.startswith("which:"):
                check_cmd = f"test -x {path} && echo exists || echo missing"
                check_output, _ = self.execute_command(ssh, check_cmd)
                if "exists" in check_output:
                    return path
        raise EnvironmentError("Python 2 not found or not executable on remote machine.")

    def run_test(self, test_folder, ssh, remote_python2_path):
        test_start = datetime.now()
        log_file_path = os.path.join(self.LOCAL_LOG_DIR, f"{test_folder}.log")
        logger = logging.getLogger(test_folder)
        logger.setLevel(logging.INFO)
        handler = logging.FileHandler(log_file_path)
        formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
        handler.setFormatter(formatter)
        logger.handlers.clear()
        logger.addHandler(handler)

        control_path = os.path.join(self.REMOTE_TESTS_ROOT, test_folder, "control")
        remote_log_file_path = os.path.join(self.REMOTE_LOG_DIR, f"{test_folder}.log")
        local_log_file_path = os.path.join(self.LOCAL_LOG_DIR, f"{test_folder}.log")

        # Check if control file exists
        test_control_check_cmd = f"test -f {control_path} && echo exists || echo missing"
        output, _ = self.execute_command(ssh, test_control_check_cmd)
        if "missing" in output:
            logger.warning(f"[SKIPPED] {test_folder} - control file not found on remote")
            duration = (datetime.now() - test_start).total_seconds()
            logger.handlers.clear()
            return (test_folder, "SKIPPED", duration)

        remote_cmd = f"{remote_python2_path} {self.REMOTE_AUTOTEST_LOCAL} {control_path} > {remote_log_file_path} 2>&1"
        logger.info(f"Running test: {test_folder}")
        output, exit_status = self.execute_command(ssh, remote_cmd)

        # Download logs only (no folders)
        try:
            sftp = ssh.open_sftp()
            try:
                sftp.stat(remote_log_file_path)
                sftp.get(remote_log_file_path, local_log_file_path)
                logger.info(f"Log file downloaded to {local_log_file_path}")
            except FileNotFoundError:
                logger.warning(f"Remote log file {remote_log_file_path} not found.")
            finally:
                sftp.close()
        except Exception as e:
            logger.error(f"Error handling SFTP for logs: {e}")

        duration = (datetime.now() - test_start).total_seconds()
        logger.handlers.clear()

        status = "PASS" if exit_status == 0 else f"FAIL(code {exit_status})"
        return (test_folder, status, duration)

    def run_tests_sequentially(self, test_folders, remote_python2_path):
        results = []
        print("\n⚙️ Running tests sequentially...")
        print("-" * 50)
        for test_folder in test_folders:
            ssh = self.ssh_connect()
            try:
                result = self.run_test(test_folder, ssh, remote_python2_path)
                results.append(result)
                emoji = "✅" if result[1] == "PASS" else "⚠️" if result[1] == "SKIPPED" else "❌"
                print(f"{emoji} {test_folder:20s} | {result[2]:6.2f}s | {result[1]}")
            except Exception as e:
                print(f"❌ {test_folder:20s} |  0.00s | SKIPPED: {e}")
                results.append((test_folder, f"ERROR: {str(e)}", 0.0))
            finally:
                ssh.close()
        print("-" * 50)
        return results

    def download_remote_logs(self, ssh, test_folders):
        print("\n⬇️ Downloading logs for executed tests...")
        sftp = ssh.open_sftp()
        try:
            for test_folder in test_folders:
                remote_log_file = os.path.join(self.REMOTE_LOG_DIR, f"{test_folder}.log")
                local_log_file = os.path.join(self.LOCAL_LOG_DIR, f"{test_folder}.log")
                try:
                    sftp.stat(remote_log_file)
                    sftp.get(remote_log_file, local_log_file)
                except Exception:
                    pass
        finally:
            sftp.close()
        print(f"✅ All remote logs downloaded to {self.LOCAL_LOG_DIR}")

    def generate_html_report(self, results):
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        report_file = os.path.join(self.REPORT_DIR, f"autotest_report_{timestamp}.html")
        total_duration = sum(r[2] for r in results if len(r) > 2)

        html_content = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>Remote Autotest Report - {timestamp}</title>
    <style>
        body {{ font-family: Arial, sans-serif; }}
        table {{ border-collapse: collapse; width: 80%; margin: 20px auto; }}
        th, td {{ border: 1px solid #ddd; padding: 8px; text-align: center; }}
        th {{ background-color: #f2f2f2; }}
        tr:nth-child(even){{background-color: #f9f9f9;}}
        a {{ text-decoration: none; color: #0066cc; }}
        a:hover {{ text-decoration: underline; }}
        .pass {{ color: green; }}
        .fail {{ color: red; }}
        .skipped {{ color: orange; }}
        .log-link {{ font-family: monospace; }}
    </style>
</head>
<body>
    <h2 style="text-align:center;">Remote Autotest Report - {timestamp}</h2>
    <table>
        <tr>
            <th>Test Name</th>
            <th>Status</th>
            <th>Duration (s)</th>
            <th>Log File</th>
        </tr>
"""
        for test_name, status, duration in results:
            log_file = os.path.join(self.LOCAL_LOG_DIR, f"{test_name}.log")
            relative_log_path = os.path.relpath(log_file, os.path.dirname(report_file))
            if os.path.exists(log_file):
                log_link = f'<a href="{relative_log_path}" class="log-link">View Log</a>'
            else:
                log_link = '<span style="color:#999">N/A</span>'
            if status == "PASS":
                status_class = "pass"
            elif status == "SKIPPED":
                status_class = "skipped"
            else:
                status_class = "fail"
            html_content += f"""        <tr>
            <td>{test_name}</td>
            <td class="{status_class}">{status}</td>
            <td>{duration:.2f}</td>
            <td>{log_link}</td>
        </tr>\n"""
        html_content += f"""    </table>
    <p style="text-align:center;">
        Total Execution Time: {total_duration:.2f} seconds  |
        <a href="file://{self.LOCAL_LOG_DIR}">Open Logs Directory</a>
    </p>
</body>
</html>"""

        with open(report_file, "w") as f:
            f.write(html_content)

        print(f"\n📊 HTML report generated at: {report_file}")
        return report_file

    def verify_remote_connection(self, ssh):
        cmd = "pwd"
        output, status = self.execute_command(ssh, cmd)
        if status == 0:
            print(f"Remote execution test passed. Output: {output.strip()}")
            return True
        else:
            print(f"Remote execution test failed. Output: {output.strip()}")
            return False

    def main(self):
        self.clean_local_logs()
        ssh = None
        try:
            print("🔌 Connecting to SSH...")
            ssh = self.ssh_connect()
            print("✅ SSH connection established.")

            if not self.verify_remote_connection(ssh):
                print("❌ SSH verification failed. Exiting.")
                return 1

            print(f"🚀 Starting autotest run on remote: {self.REMOTE_TESTS_ROOT}")

            # Clean old logs and results on remote server
            clean_logs_cmd = f"rm -f {self.REMOTE_LOG_DIR}/*.log"
            self.execute_command(ssh, clean_logs_cmd)
            clean_results_cmd = f"rm -rf {self.REMOTE_RESULTS_ROOT}/*"
            self.execute_command(ssh, clean_results_cmd)
            print("🧹 Cleaned old logs and remote test results folder.")

            # Ensure remote log directory exists
            mkdir_cmd = f"mkdir -p {self.REMOTE_LOG_DIR}"
            self.execute_command(ssh, mkdir_cmd)

            # Get Python 2 path
            remote_python2_path = self.get_remote_python2_path(ssh)
            print(f"🐍 Using remote Python2 interpreter: {remote_python2_path}")

            # List test folders
            list_cmd = f"ls -1 {self.REMOTE_TESTS_ROOT}"
            output, _ = self.execute_command(ssh, list_cmd)
            test_folders = [folder.strip() for folder in output.splitlines() if folder.strip()]
            print(f"📦 Found {len(test_folders)} test folders to run.")

            # Run tests sequentially
            results = self.run_tests_sequentially(test_folders, remote_python2_path)

            # Download logs
            self.download_remote_logs(ssh, [r[0] for r in results])

            # Generate and open HTML report
            report_file = self.generate_html_report(results)
            try:
                subprocess.run(["xdg-open", report_file], check=False)
            except Exception as e:
                print(f"Failed to open HTML report automatically: {e}")

        except Exception as e:
            print(f"❌ An error occurred: {e}")
            return 1
        finally:
            if ssh:
                print("🔒 Closing SSH connection...")
                ssh.close()
                print("✅ SSH connection closed.")
        return 0


if __name__ == "__main__":
    runner = AutoTestRunner()
    runner.main()

import os
import logging
import paramiko
from datetime import datetime
import stat
from pathlib import Path


class AutoTestRunner:
    COMMAND_TIMEOUT = 300  # Global timeout for SSH commands in seconds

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
        self.REMOTE_TESTS_ROOT = os.path.join(self.REMOTE_AUTOTEST_CLIENT_DIR, "tests")
        self.REMOTE_RESULTS_ROOT = os.path.join(self.REMOTE_AUTOTEST_CLIENT_DIR, "results")
        self.REMOTE_LOG_DIR = os.path.join(self.REMOTE_AUTOTEST_ROOT, "logs")

        # Ensure local directories exist
        for path in [self.LOCAL_PROJECT_ROOT, self.LOCAL_AUTOTEST_ROOT, self.LOCAL_LOG_DIR, self.REPORT_DIR]:
            os.makedirs(path, exist_ok=True)

    def ssh_connect(self):
        ssh = paramiko.SSHClient()
        ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        try:
            if self.SSH_KEY_PATH and os.path.exists(self.SSH_KEY_PATH):
                ssh.connect(self.SSH_HOST, port=self.SSH_PORT, username=self.SSH_USER,
                            key_filename=self.SSH_KEY_PATH)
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
        """Find the path to Python 2 on the remote server"""
        for cmd in ["which python2.7", "which python2"]:
            output, status = self.execute_command(ssh, cmd)
            path = output.strip()
            if status == 0 and path and not path.startswith("which:"):
                check_cmd = f"test -x {path} && echo exists || echo missing"
                check_output, _ = self.execute_command(ssh, check_cmd)
                if "exists" in check_output:
                    return path
        raise EnvironmentError("Python 2 not found or not executable on remote machine.")

    def check_test_directory(self, ssh, test_folder):
        """Check if test directory structure is valid"""
        # Check for the test implementation file
        test_file = os.path.join(self.REMOTE_TESTS_ROOT, test_folder, test_folder)
        check_file_cmd = f"ls -la {self.REMOTE_TESTS_ROOT}/{test_folder}/"
        output, status = self.execute_command(ssh, check_file_cmd)

        # Test if the test folder exists and has proper structure
        return status == 0 and len(output) > 0

    def run_tests_sequentially(self, test_folders, remote_python2_path):
        """Run tests sequentially"""
        results = []
        for test_folder in test_folders:
            ssh = self.ssh_connect()  # Create a new SSH connection for each test
            try:
                result = self.run_test(test_folder, ssh, remote_python2_path)
                results.append(result)
                print(f"✅ Test {test_folder} completed with result: {result}")
            except Exception as e:
                print(f"❌ Test {test_folder} failed with exception: {e}")
                results.append((test_folder, f"ERROR: {e}"))
            finally:
                ssh.close()  # Close the SSH connection after each test
        return results

    def verify_remote_connection(self, ssh):
        """Verify basic remote execution capability"""
        cmd = "pwd"
        output, status = self.execute_command(ssh, cmd)
        if status == 0:
            print(f"Remote execution test passed. Output: {output.strip()}")
            return True
        else:
            print(f"Remote execution test failed. Output: {output.strip()}")
            return False

    def download_remote_logs(self, ssh, test_folders):
        """Download only log files for the given test folders from remote to local log directory."""
        try:
            sftp = ssh.open_sftp()
            try:
                for test_folder in test_folders:
                    remote_log_file = os.path.join(self.REMOTE_LOG_DIR, f"{test_folder}.log")
                    local_log_file = os.path.join(self.LOCAL_LOG_DIR, f"{test_folder}.log")
                    try:
                        sftp.stat(remote_log_file)  # Check if remote log exists
                        sftp.get(remote_log_file, local_log_file)
                        print(f"Downloaded log for {test_folder} successfully.")
                    except FileNotFoundError:
                        print(f"Log file {remote_log_file} not found on remote.")
                    except Exception as e:
                        print(f"Error downloading log for {test_folder}: {e}")
            finally:
                sftp.close()
        except Exception as e:
            print(f"SFTP error: {e}")

    def run_test(self, test_folder, ssh, remote_python2_path):
        """Run a single test and collect results"""
        # Setup individual test logging
        log_file_path = os.path.join(self.LOCAL_LOG_DIR, f'{test_folder}.log')  # Logs are saved directly into the log directory
        logger = logging.getLogger(test_folder)
        logger.setLevel(logging.INFO)
        handler = logging.FileHandler(log_file_path)
        formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
        handler.setFormatter(formatter)
        logger.addHandler(handler)

        control_path = os.path.join(self.REMOTE_TESTS_ROOT, test_folder, "control")
        remote_log_file_path = os.path.join(self.REMOTE_LOG_DIR, f"{test_folder}.log")
        local_log_file_path = os.path.join(self.LOCAL_LOG_DIR,
                                            f"{test_folder}.log")  # Logs are saved directly into the log directory

        # Check if control file exists
        test_control_check_cmd = f"test -f {control_path} && echo exists || echo missing"
        output, _ = self.execute_command(ssh, test_control_check_cmd)
        if "missing" in output:
            logger.warning(f"[SKIPPED] {test_folder} - control file not found on remote")
            return (test_folder, "SKIPPED")

        # Run the test with output redirected to log file
        remote_cmd = f"{remote_python2_path} {self.REMOTE_AUTOTEST_LOCAL} {control_path} > {remote_log_file_path} 2>&1"
        logger.info(f"Running test: {test_folder}")

        output, exit_status = self.execute_command(ssh, remote_cmd)

        # Download logs
        try:
            sftp = ssh.open_sftp()
            try:
                sftp.stat(remote_log_file_path)  # Check if log exists
                sftp.get(remote_log_file_path, local_log_file_path)  # Logs are saved directly into the log directory
                logger.info(f"Log file downloaded to {local_log_file_path}")
            except FileNotFoundError:
                logger.warning(f"Remote log file {remote_log_file_path} not found.")
            except Exception as e:
                logger.error(f"Failed to download log file for {test_folder}: {e}")
            finally:
                sftp.close()
        except Exception as e:
            logger.error(f"Error handling SFTP for logs: {e}")

        # Download test results
        remote_results_dir = os.path.join(self.REMOTE_RESULTS_ROOT, test_folder)
        local_results_dir = self.LOCAL_LOG_DIR  # Results are saved directly into the log directory
        try:
            self.download_autotest_report(ssh, remote_results_dir, local_results_dir)
        except Exception as e:
            logger.warning(f"Failed to download Autotest report for {test_folder}: {e}")

        # Remove handlers to prevent accumulation in the root logger
        for handler in logger.handlers[:]:
            logger.removeHandler(handler)

        return (test_folder, "PASS" if exit_status == 0 else f"FAIL(code {exit_status})")

    def download_autotest_report(self, ssh, remote_dir, local_dir):
        """Download test results recursively from remote to local"""
        sftp = ssh.open_sftp()

        try:
            if not os.path.exists(remote_dir):
                return  # skip if remote directory doesn't exist
            Path(local_dir).mkdir(parents=True, exist_ok=True)

            def recursive_download(remote_path, local_path):
                try:
                    for entry in sftp.listdir_attr(remote_path):
                        remote_entry = os.path.join(remote_path, entry.filename)
                        local_entry = os.path.join(local_path, entry.filename)
                        if stat.S_ISDIR(entry.st_mode):
                            Path(local_entry).mkdir(parents=True, exist_ok=True)
                            recursive_download(remote_entry, local_entry)
                        else:
                            sftp.get(remote_entry, local_entry)
                except FileNotFoundError:
                    pass
                except Exception as e:
                    pass

            try:
                recursive_download(remote_dir, local_dir)
            finally:
                sftp.close()
        except Exception as e:
            pass

    def generate_html_report(self, results):
        # results is a list of tuples (test_name, status)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        report_file = os.path.join(self.REPORT_DIR, f"autotest_report_{timestamp}.html")

        with open(report_file, "w") as f:
            f.write("<html><head><title>Autotest Report</title></head><body>\n")
            f.write(f"<h2>Remote Autotest Report - {timestamp}</h2>\n")
            f.write("<table border='1'>\n<tr><th>Test Name</th><th>Status</th></tr>\n")
            for test_name, result in results:
                color = "green" if "PASS" in result else "red" if "FAIL" in result else "orange"
                f.write(f"<tr><td>{test_name}</td><td style='color:{color}'>{result}</td></tr>\n")
            f.write("</table>\n</body></html>\n")

        print(f"HTML report generated at: {report_file}")
        return report_file

    def _close_ssh_pool(self):
        print("Closing all SSH connections...")

    def main(self):
        """Main execution method"""
        try:
            print("🔌 Connecting to SSH...")
            ssh = self.ssh_connect()
            print("✅ SSH connection established.")
            
            if not self.verify_remote_connection(ssh):
                print("❌ SSH verification failed. Exiting.")
                return 1

            print(f"🚀 Starting autotest run on remote: {self.REMOTE_TESTS_ROOT}")

            # Clean old logs on remote server
            clean_logs_cmd = f"rm -f {self.REMOTE_LOG_DIR}/*.log"
            self.execute_command(ssh, clean_logs_cmd)
            print("🧹 Cleaned old logs on remote server.")

            # Verify remote directory exists
            mkdir_cmd = f"mkdir -p {self.REMOTE_LOG_DIR}"
            self.execute_command(ssh, mkdir_cmd)

            # Get Python 2 path
            remote_python2_path = self.get_remote_python2_path(ssh)
            print(f"🐍 Using remote Python2 interpreter: {remote_python2_path}")

            # Get list of test folders
            list_cmd = f"ls -1 {self.REMOTE_TESTS_ROOT}"
            output, _ = self.execute_command(ssh, list_cmd)
            test_folders = [folder.strip() for folder in output.splitlines() if folder.strip()]
            print(f"📦 Found {len(test_folders)} test folders to run.")

            # Run tests sequentially
            print("⚙️ Running tests sequentially...")
            results = self.run_tests_sequentially(test_folders, remote_python2_path)

            # Extract test folder names from results
            executed_tests = [test[0] for test in results]

            # Download only logs for executed tests
            print("⬇️ Downloading logs for executed tests...")
            self.download_remote_logs(ssh, executed_tests)
            print(f"✅ All remote logs downloaded to {self.LOCAL_LOG_DIR}")

            # Generate HTML report
            print("📊 Generating HTML report...")
            report_file = self.generate_html_report(results)
            print(f"✅ HTML report generated at: {report_file}")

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

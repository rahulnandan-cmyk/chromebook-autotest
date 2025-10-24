import os
import shutil
import logging
import paramiko
from datetime import datetime
import stat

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
        self.REMOTE_TESTS_ROOT = os.path.join(self.REMOTE_AUTOTEST_CLIENT_DIR, "tests", "autotest-client-tests-master")
        self.REMOTE_RESULTS_ROOT = os.path.join(self.REMOTE_AUTOTEST_CLIENT_DIR, "results")
        self.REMOTE_LOG_DIR = os.path.join(self.REMOTE_AUTOTEST_ROOT, "logs") 

        # Ensure local directories exist
        for path in [self.LOCAL_PROJECT_ROOT, self.LOCAL_AUTOTEST_ROOT, self.LOCAL_LOG_DIR, self.REPORT_DIR]: 
            os.makedirs(path, exist_ok=True)

        # Setup Logging
        self.setup_logging()

    def setup_logging(self):
        logging.basicConfig(
            filename=os.path.join(self.LOCAL_LOG_DIR, 'autotest_run.log'),
            level=logging.DEBUG,
            format='%(asctime)s %(levelname)s: %(message)s'
        )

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
            logging.error(f"SSH connection failed: {e}")
            raise

    def verify_remote_connection(self, ssh):
        try:
            stdin, stdout, stderr = ssh.exec_command("hostname", timeout=self.COMMAND_TIMEOUT)
            hostname = stdout.read().decode().strip()
            logging.info(f"Connected to remote host: {hostname}")
            return True
        except paramiko.SSHException as e:
            logging.error(f"SSH command failed: {e}")
            return False

    def execute_command(self, ssh, remote_command):
        try:
            stdin, stdout, stderr = ssh.exec_command(remote_command, timeout=self.COMMAND_TIMEOUT)
            output = stdout.read().decode("utf-8") + stderr.read().decode("utf-8")
            exit_status = stdout.channel.recv_exit_status()
            return output, exit_status
        except Exception as e:
            logging.error(f"Command execution failed: {e}")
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

    def download_autotest_report(self, ssh, remote_dir, local_dir):
        sftp = ssh.open_sftp()
        os.makedirs(local_dir, exist_ok=True)

        def recursive_download(remote_path, local_path):
            for entry in sftp.listdir_attr(remote_path):
                remote_entry = os.path.join(remote_path, entry.filename)
                local_entry = os.path.join(local_path, entry.filename)
                if stat.S_ISDIR(entry.st_mode):
                    os.makedirs(local_entry, exist_ok=True)
                    recursive_download(remote_entry, local_entry)
                else:
                    sftp.get(remote_entry, local_entry)

        try:
            recursive_download(remote_dir, local_dir)
        except FileNotFoundError:
            logging.warning(f"Remote results directory {remote_dir} not found.")
        finally:
            sftp.close()

    def run_test(self, test_folder, ssh, remote_python2_path):
        control_path = os.path.join(self.REMOTE_TESTS_ROOT, test_folder, "control")
        remote_log_file_path = os.path.join(self.REMOTE_LOG_DIR, f"{test_folder}.log")
        local_log_file_path = os.path.join(self.LOCAL_LOG_DIR, f"{test_folder}.log")

        test_control_check_cmd = f"test -f {control_path} && echo exists || echo missing"
        output, _ = self.execute_command(ssh, test_control_check_cmd)
        if "missing" in output:
            logging.warning(f"[SKIPPED] {test_folder} - control file not found on remote")
            return (test_folder, "SKIPPED")

        remote_cmd = f"{remote_python2_path} {self.REMOTE_AUTOTEST_LOCAL} {control_path}"
        logging.info(f"Running test: {test_folder}")
        output, exit_status = self.execute_command(ssh, remote_cmd)

        sftp = ssh.open_sftp()
        try:
            sftp.get(remote_log_file_path, local_log_file_path)
        except FileNotFoundError:
            logging.warning(f"Remote log file {remote_log_file_path} not found.")
        except Exception as e:
            logging.error(f"Failed to download log file for {test_folder}: {e}")
        finally:
            sftp.close()

        remote_results_dir = os.path.join(self.REMOTE_RESULTS_ROOT, test_folder)
        local_results_dir = os.path.join(self.LOCAL_LOG_DIR, test_folder)
        try:
            self.download_autotest_report(ssh, remote_results_dir, local_results_dir)
        except Exception as e:
            logging.warning(f"Failed to download Autotest report for {test_folder}: {e}")

        if exit_status == 0:
            return (test_folder, "PASS")
        else:
            return (test_folder, f"FAIL(code {exit_status})")

    def download_remote_logs(self, ssh):
        sftp = ssh.open_sftp()
        try:
            for filename in sftp.listdir(self.REMOTE_LOG_DIR):
                remote_file_path = os.path.join(self.REMOTE_LOG_DIR, filename)
                local_file_path = os.path.join(self.LOCAL_LOG_DIR, filename)
                try:
                    sftp.get(remote_file_path, local_file_path)
                except FileNotFoundError:
                    logging.warning(f"Remote log file {remote_file_path} not found.")
                except Exception as e:
                    logging.error(f"Failed to download {remote_file_path}: {e}")
        finally:
            sftp.close()


    def generate_html_report(self, results):
    # results is a list of tuples (test_name, status)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        report_file = os.path.join(self.REPORT_DIR, f"autotest_report_{timestamp}.html")

        with open(report_file, "w") as f:
            f.write("<html><head><title>Autotest Report</title></head><body>\n")
            f.write(f"<h2>Autotest Report - {timestamp}</h2>\n")
            f.write("<table border='1'>\n<tr><th>Test Name</th><th>Status</th></tr>\n")
            for test_name, result in results:
                color = "green" if "PASS" in result else "red" if "FAIL" in result else "orange"
                f.write(f"<tr><td>{test_name}</td><td style='color:{color}'>{result}</td></tr>\n")
            f.write("</table>\n</body></html>\n")

        logging.info(f"HTML report generated at: {report_file}")
        return report_file



    def main(self):
        ssh = None
        try:
            print("🔌 Connecting to SSH...")
            ssh = self.ssh_connect()
            print("✅ SSH connection established.")

            if not self.verify_remote_connection(ssh):
                logging.error("SSH verification failed.")
                print("❌ SSH verification failed. Exiting.")
                ssh.close()
                exit(1)

            print(f"🚀 Starting autotest run on remote: {self.REMOTE_TESTS_ROOT}")
            logging.info(f"Starting autotest run on remote: {self.REMOTE_TESTS_ROOT}")

            remote_python2_path = self.get_remote_python2_path(ssh)
            print(f"🐍 Using remote Python2 interpreter: {remote_python2_path}")
            logging.info(f"Detected remote python2 path: {remote_python2_path}")

            list_cmd = f"ls -1 {self.REMOTE_TESTS_ROOT}"
            output, _ = self.execute_command(ssh, list_cmd)
            test_folders = [folder.strip() for folder in output.splitlines() if folder.strip()]
            print(f"📦 Found {len(test_folders)} test folders to run.")

            results = []
            for test_folder in test_folders:
                print(f"🧪 Running test: {test_folder}")
                result = self.run_test(test_folder, ssh, remote_python2_path)
                results.append(result)
                print(f"✅ {test_folder:30}: {result[1]}")

            # Download all remote logs after tests are done
            print("⬇️  Downloading all remote logs...")
            self.download_remote_logs(ssh)
            print(f"✅ All remote logs downloaded to {self.LOCAL_LOG_DIR}")

            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            summary_file = os.path.join(self.LOCAL_LOG_DIR, f"summary_{timestamp}.txt")
            with open(summary_file, "w") as summary:
                for test, status in results:
                    summary.write(f"{datetime.now().isoformat()} - {test}: {status}\n")

            print("\n✅ All tests completed. Summary:")
            for test, status in results:
                print(f"{test:30}: {status}")
            print(f"\n🗂️ Logs are saved in: {self.LOCAL_LOG_DIR}")
            print(f"📄 Summary File: {summary_file}")

            # Generate HTML report
            html_report_path = self.generate_html_report(results)
            print(f"🌐 HTML report saved to: {html_report_path}")

        finally:
            if ssh:
                ssh.close()
                print("🔒 SSH connection closed.")

if __name__ == "__main__":
    runner = AutoTestRunner()
    runner.main()
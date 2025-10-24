import os
import shutil
import logging
import paramiko
from datetime import datetime
import stat
import sys
sys.path.append('/home/vvdn/chromebook/chromebookFramework_V0_0_3')
from autotest.client import job  # Python 2-based AutoTest module


class AutoTestRunner:
    COMMAND_TIMEOUT = 5

    def __init__(self):
        self.SSH_HOST = "172.24.135.181"
        self.SSH_PORT = 1088
        self.SSH_USER = "suriyaa"
        self.SSH_PASSWORD = "test@123"
        self.SSH_KEY_PATH = "/home/suriyaa/.ssh/id_rsa"

        self.LOCAL_PROJECT_ROOT = "/home/vvdn/rahul/chromebookFramework_V0_0_3"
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

        for path in [self.LOCAL_PROJECT_ROOT, self.LOCAL_AUTOTEST_ROOT, self.LOCAL_LOG_DIR, self.REPORT_DIR]:
            os.makedirs(path, exist_ok=True)

        self.setup_logging()
        self.status_log = job.status_logger(testname="AutotestRun", resultdir=self.LOCAL_LOG_DIR)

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
                ssh.connect(self.SSH_HOST, port=self.SSH_PORT, username=self.SSH_USER,
                            key_filename=self.SSH_KEY_PATH)
            else:
                ssh.connect(self.SSH_HOST, port=self.SSH_PORT, username=self.SSH_USER,
                            password=self.SSH_PASSWORD)
            return ssh
        except Exception as e:
            logging.error(f"SSH connection failed: {e}")
            raise

    def verify_remote_connection(self, ssh):
        try:
            _, stdout, _ = ssh.exec_command("hostname", timeout=self.COMMAND_TIMEOUT)
            hostname = stdout.read().decode().strip()
            logging.info(f"Connected to remote host: {hostname}")
            return True
        except Exception as e:
            logging.error(f"Remote command failed: {e}")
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
        raise EnvironmentError("Python 2 not found on remote machine.")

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
            logging.warning(f"[SKIPPED] {test_folder} - control file not found")
            return test_folder, "SKIPPED"

        remote_cmd = f"{remote_python2_path} {self.REMOTE_AUTOTEST_LOCAL} {control_path}"
        output, exit_status = self.execute_command(ssh, remote_cmd)

        sftp = ssh.open_sftp()
        try:
            sftp.get(remote_log_file_path, local_log_file_path)
            logging.info(f"Downloaded log file for {test_folder}")
        except Exception as e:
            logging.warning(f"Log file download failed: {e}")
        finally:
            sftp.close()

        remote_results_dir = os.path.join(self.REMOTE_RESULTS_ROOT, test_folder)
        local_results_dir = os.path.join(self.LOCAL_LOG_DIR, test_folder)
        try:
            self.download_autotest_report(ssh, remote_results_dir, local_results_dir)
        except Exception as e:
            logging.warning(f"Report download failed for {test_folder}: {e}")

        return test_folder, "PASS" if exit_status == 0 else f"FAIL(code {exit_status})"

    def download_remote_logs(self, ssh):
        sftp = ssh.open_sftp()
        try:
            for filename in sftp.listdir(self.REMOTE_LOG_DIR):
                remote_file_path = os.path.join(self.REMOTE_LOG_DIR, filename)
                local_file_path = os.path.join(self.LOCAL_LOG_DIR, filename)
                try:
                    sftp.get(remote_file_path, local_file_path)
                    logging.info(f"Downloaded log file: {filename}")
                except Exception as e:
                    logging.warning(f"Failed to download {filename}: {e}")
        finally:
            sftp.close()


def main():
    runner = AutoTestRunner()
    ssh = runner.ssh_connect()
    if runner.verify_remote_connection(ssh):
        python2_path = runner.get_remote_python2_path(ssh)

        # Dynamically list test folders from the remote REMOTE_TESTS_ROOT
        sftp = ssh.open_sftp()
        try:
            test_folders = [
                f.filename for f in sftp.listdir_attr(runner.REMOTE_TESTS_ROOT)
                if stat.S_ISDIR(f.st_mode)
            ]
        except Exception as e:
            logging.error(f"Failed to list remote test folders: {e}")
            return
        finally:
            sftp.close()

        results = []
        for test in test_folders:
            result = runner.run_test(test, ssh, python2_path)
            results.append(result)

        runner.download_remote_logs(ssh)
        ssh.close()

        # Optional: Print summary
        print("\n=== Test Summary ===")
        for test_name, status in results:
            print(f"{test_name}: {status}")


if __name__ == "__main__":
    main()

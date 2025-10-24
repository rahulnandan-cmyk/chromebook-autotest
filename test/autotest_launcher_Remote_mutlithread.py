import os
import logging
import paramiko
from datetime import datetime
import stat
import concurrent.futures
import sys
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
        self.REMOTE_TESTS_ROOT = os.path.join(self.REMOTE_AUTOTEST_CLIENT_DIR, "tests", "autotest-client-tests-master1")
        self.REMOTE_RESULTS_ROOT = os.path.join(self.REMOTE_AUTOTEST_CLIENT_DIR, "results")
        self.REMOTE_LOG_DIR = os.path.join(self.REMOTE_AUTOTEST_ROOT, "logs")

        # Max number of concurrent test executions
        self.MAX_WORKERS = 4
        
        # Create local directories
        self._create_local_directories()
        
        # Setup Logging - REMOVE THIS
        #self.setup_logging()
        
        # Store SSH clients for the thread pool
        self.ssh_pool = []

    def _create_local_directories(self):
        """Create necessary local directories"""
        for path in [self.LOCAL_PROJECT_ROOT, self.LOCAL_AUTOTEST_ROOT, self.LOCAL_LOG_DIR, self.REPORT_DIR]:
            Path(path).mkdir(parents=True, exist_ok=True)

    def ssh_connect(self):
        """Establish SSH connection to the remote server"""
        ssh = paramiko.SSHClient()
        ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        try:
            if os.path.exists(self.SSH_KEY_PATH):
                ssh.connect(
                    self.SSH_HOST,
                    port=self.SSH_PORT, 
                    username=self.SSH_USER, 
                    key_filename=self.SSH_KEY_PATH,
                    timeout=10
                )
            else:
                ssh.connect(
                    self.SSH_HOST, 
                    port=self.SSH_PORT, 
                    username=self.SSH_USER, 
                    password=self.SSH_PASSWORD,
                    timeout=10
                )
            return ssh
        except Exception as e:
            # REMOVE THIS LINE: self.logger.error(f"SSH connection failed: {e}")
            raise

    def _create_ssh_pool(self, size):
        """Create multiple SSH connections for parallel execution"""
        for _ in range(size):
            self.ssh_pool.append(self.ssh_connect())
        return self.ssh_pool

    def _close_ssh_pool(self):
        """Close all SSH connections in the pool"""
        for ssh in self.ssh_pool:
            if ssh:
                ssh.close()
        self.ssh_pool = []

    def verify_remote_connection(self, ssh):
        """Verify SSH connection is working properly"""
        try:
            stdin, stdout, stderr = ssh.exec_command("hostname", timeout=self.COMMAND_TIMEOUT)
            hostname = stdout.read().decode().strip()
            # REMOVE THIS LINE: self.logger.info(f"Connected to remote host: {hostname}")
            return True
        except paramiko.SSHException as e:
            # REMOVE THIS LINE: self.logger.error(f"SSH command failed: {e}")
            return False

    def execute_command(self, ssh, remote_command):
        """Execute a command on the remote server and return output and status"""
        try:
            stdin, stdout, stderr = ssh.exec_command(remote_command, timeout=self.COMMAND_TIMEOUT)
            output = stdout.read().decode("utf-8") + stderr.read().decode("utf-8")
            exit_status = stdout.channel.recv_exit_status()
            return output, exit_status
        except Exception as e:
            # REMOVE THIS LINE: self.logger.error(f"Command execution failed: {e}")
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

    def download_autotest_report(self, ssh, remote_dir, local_dir):
        """Download test results recursively from remote to local"""
        sftp = ssh.open_sftp()
        
        try:
            if not os.path.exists(remote_dir):
                return # skip if remote directory doesn't exist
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
                    # REMOVE THIS LINE: self.logger.warning(f"Remote path {remote_path} not found.")
                    pass
                except Exception as e:
                    # REMOVE THIS LINE: self.logger.error(f"Error downloading from {remote_path}: {e}")
                    pass

            try:
                recursive_download(remote_dir, local_dir)
            finally:
                sftp.close()
        except Exception as e:
            # REMOVE THIS LINE: self.logger.error(f"Error in download_autotest_report: {e}")
            pass


    def run_test(self, test_folder, ssh, remote_python2_path):
        """Run a single test and collect results"""
        # Setup individual test logging
        log_file_path = os.path.join(self.LOCAL_LOG_DIR, f'{test_folder}.log')
        logger = logging.getLogger(test_folder)
        logger.setLevel(logging.INFO)
        handler = logging.FileHandler(log_file_path)
        formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
        handler.setFormatter(formatter)
        logger.addHandler(handler)

        control_path = os.path.join(self.REMOTE_TESTS_ROOT, test_folder, "control")
        remote_log_file_path = os.path.join(self.REMOTE_LOG_DIR, f"{test_folder}.log")
        local_log_file_path = os.path.join(self.LOCAL_LOG_DIR, f"{test_folder}.log")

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
                sftp.get(remote_log_file_path, local_log_file_path)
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
        local_results_dir = os.path.join(self.LOCAL_LOG_DIR, test_folder)
        try:
            self.download_autotest_report(ssh, remote_results_dir, local_results_dir)
        except Exception as e:
            logger.warning(f"Failed to download Autotest report for {test_folder}: {e}")

        # Remove handlers to prevent accumulation in the root logger
        for handler in logger.handlers[:]:
            logger.removeHandler(handler)

        return (test_folder, "PASS" if exit_status == 0 else f"FAIL(code {exit_status})")

    def download_remote_logs(self, ssh):
        """Download all logs from remote server"""
        sftp = ssh.open_sftp()
        try:
            for filename in sftp.listdir(self.REMOTE_LOG_DIR):
                remote_file_path = os.path.join(self.REMOTE_LOG_DIR, filename)
                local_file_path = os.path.join(self.LOCAL_LOG_DIR, filename)
                try:
                    sftp.get(remote_file_path, local_file_path)
                except Exception as e:
                    # REMOVE THIS LINE: self.logger.error(f"Failed to download {remote_file_path}: {e}")
                    pass
        finally:
            sftp.close()

    def generate_html_report(self, results):
        """Generate an HTML report from test results"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        report_file = os.path.join(self.REPORT_DIR, f"autotest_report_{timestamp}.html")
        
        pass_count = sum(1 for _, status in results if "PASS" in status)
        fail_count = sum(1 for _, status in results if "FAIL" in status)
        skip_count = sum(1 for _, status in results if "SKIPPED" in status)
        total_count = len(results)
        
        with open(report_file, "w") as f:
            f.write("""
            <html>
            <head>
                <title>Autotest Report</title>
                <style>
                    body { font-family: Arial, sans-serif; margin: 20px; }
                    h2 { color: #333; }
                    .summary { margin: 20px 0; padding: 10px; background-color: #f5f5f5; border-radius: 5px; }
                    .pass { color: green; }
                    .fail { color: red; }
                    .skip { color: orange; }
                    table { border-collapse: collapse; width: 100%; }
                    th, td { padding: 8px; text-align: left; border: 1px solid #ddd; }
                    th { background-color: #f2f2f2; }
                    tr:nth-child(even) { background-color: #f9f9f9; }
                </style>
            </head>
            <body>
            """)
            f.write(f"<h2>Autotest Report - {timestamp}</h2>\n")
            
            # Add summary section
            f.write("<div class='summary'>")
            f.write(f"<p><strong>Total Tests:</strong> {total_count}</p>")
            f.write(f"<p><strong>Passed:</strong> <span class='pass'>{pass_count}</span></p>")
            f.write(f"<p><strong>Failed:</strong> <span class='fail'>{fail_count}</span></p>")
            f.write(f"<p><strong>Skipped:</strong> <span class='skip'>{skip_count}</span></p>")
            f.write("</div>")
            
            f.write("<table>\n<tr><th>Test Name</th><th>Status</th></tr>\n")
            for test_name, result in results:
                css_class = "pass" if "PASS" in result else "fail" if "FAIL" in result else "skip"
                f.write(f"<tr><td>{test_name}</td><td class='{css_class}'>{result}</td></tr>\n")
            f.write("</table>\n</body></html>\n")

        # REMOVE THIS LINE: self.logger.info(f"HTML report generated at: {report_file}")
        return report_file

    def run_parallel_tests(self, test_folders, remote_python2_path):
        """Run tests in parallel using a thread pool"""
        results = []
        
        # Create SSH connection pool
        self._create_ssh_pool(min(self.MAX_WORKERS, len(test_folders)))
        
        with concurrent.futures.ThreadPoolExecutor(max_workers=self.MAX_WORKERS) as executor:
            # Map each test to an SSH connection from the pool
            future_to_test = {
                executor.submit(
                    self.run_test, 
                    test_folder, 
                    self.ssh_pool[i % len(self.ssh_pool)],
                    remote_python2_path
                ): test_folder
                for i, test_folder in enumerate(test_folders)
            }
            
            for future in concurrent.futures.as_completed(future_to_test):
                test_folder = future_to_test[future]
                try:
                    result = future.result()
                    results.append(result)
                    print(f"✅ {result[0]:30}: {result[1]}")
                except Exception as e:
                    # REMOVE THIS LINE: self.logger.error(f"Test {test_folder} generated an exception: {e}")
                    results.append((test_folder, f"ERROR: {str(e)}"))
        
        return results

    def main(self):
        """Main execution method"""
        ssh = None
        try:
            print("🔌 Connecting to SSH...")
            ssh = self.ssh_connect()
            print("✅ SSH connection established.")

            if not self.verify_remote_connection(ssh):
                # REMOVE THIS LINE: self.logger.error("SSH verification failed.")
                print("❌ SSH verification failed. Exiting.")
                return 1

            print(f"🚀 Starting autotest run on remote: {self.REMOTE_TESTS_ROOT}")
            
            # Verify remote directory exists
            mkdir_cmd = f"mkdir -p {self.REMOTE_LOG_DIR}"
            self.execute_command(ssh, mkdir_cmd)
            
             # Clean old logs on remote server
            clean_logs_cmd = f"rm -f {self.REMOTE_LOG_DIR}/*.log"
            self.execute_command(ssh, clean_logs_cmd)
            print("🧹 Cleaned old logs on remote server.")
            
            # Get Python 2 path
            remote_python2_path = self.get_remote_python2_path(ssh)
            print(f"🐍 Using remote Python2 interpreter: {remote_python2_path}")

            # Get list of test folders
            list_cmd = f"ls -1 {self.REMOTE_TESTS_ROOT}"
            output, _ = self.execute_command(ssh, list_cmd)
            test_folders = [folder.strip() for folder in output.splitlines() if folder.strip()]
            print(f"📦 Found {len(test_folders)} test folders to run.")

            # Run tests in parallel
            print(f"⚙️ Running tests with {self.MAX_WORKERS} parallel workers...")
            results = self.run_parallel_tests(test_folders, remote_python2_path)

            # Download all remote logs after tests are done
            print("⬇️ Downloading all remote logs...")
            self.download_remote_logs(ssh)
            print(f"✅ All remote logs downloaded to {self.LOCAL_LOG_DIR}")

            # Generate summary files
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            summary_file = os.path.join(self.LOCAL_LOG_DIR, f"summary_{timestamp}.txt")
            with open(summary_file, "w") as summary:
                for test, status in results:
                    summary.write(f"{datetime.now().isoformat()} - {test}: {status}\n")

            # Print summary
            passed = sum(1 for _, status in results if "PASS" in status)
            failed = sum(1 for _, status in results if "FAIL" in status)
            skipped = sum(1 for _, status in results if "SKIPPED" in status)
            
            print("\n✅ All tests completed. Summary:")
            print(f"Total: {len(results)}, Passed: {passed}, Failed: {failed}, Skipped: {skipped}")

            # Generate HTML report
            report_file = self.generate_html_report(results)
            print(f"📊 HTML report generated: {report_file}")

            return 0

        except Exception as e:
            print(f"🔥 An error occurred: {e}")
            # REMOVE THIS LINE: self.logger.exception(e)
            return 1

        finally:
            if ssh:
                ssh.close()
            self._close_ssh_pool()

if __name__ == "__main__":
    AutoTestRunner().main()

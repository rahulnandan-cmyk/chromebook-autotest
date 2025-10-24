import os
import shutil
import logging
import paramiko
from datetime import datetime
import subprocess  # Import the subprocess module

# =============================================================================
# SSH Configuration
# =============================================================================
SSH_HOST = "172.24.135.181"
SSH_PORT = 1088
SSH_USER = "suriyaa"
SSH_PASSWORD = "test@123"
SSH_KEY_PATH = "/home/suriyaa/.ssh/id_rsa"

# =============================================================================
# Path Setup (Local & Remote)
# =============================================================================
LOCAL_PROJECT_ROOT = "/home/vvdn/chromebookFramework_V0_0_3"
LOCAL_AUTOTEST_ROOT = os.path.join(LOCAL_PROJECT_ROOT, "autotest")
LOG_DIR = os.path.join(LOCAL_AUTOTEST_ROOT, "logs")
REPORT_DIR = os.path.join(LOCAL_AUTOTEST_ROOT, "reports")  # Define report directory

REMOTE_PROJECT_ROOT = "/home/suriyaa/rahul/chromebookFramework_V0_0_3"
REMOTE_AUTOTEST_ROOT = os.path.join(REMOTE_PROJECT_ROOT, "autotest")
REMOTE_AUTOTEST_CLIENT_DIR = os.path.join(REMOTE_AUTOTEST_ROOT, "client")
REMOTE_AUTOTEST_LOCAL = os.path.join(REMOTE_AUTOTEST_CLIENT_DIR, "autotest-local")
REMOTE_TESTS_ROOT = os.path.join(REMOTE_AUTOTEST_CLIENT_DIR, "tests",
                                      "autotest-client-tests-master1")
REMOTE_RESULTS_ROOT = os.path.join(REMOTE_AUTOTEST_CLIENT_DIR, "results")

# Ensure local directories exist
for path in [LOCAL_PROJECT_ROOT, LOCAL_AUTOTEST_ROOT, LOG_DIR, REPORT_DIR]:  # Include REPORT_DIR
    os.makedirs(path, exist_ok=True)


# =============================================================================
# Setup Logging
# =============================================================================
def setup_logging(log_dir):
    logging.basicConfig(
        filename=os.path.join(log_dir, 'autotest_run.log'),
        level=logging.DEBUG,
        format='%(asctime)s %(levelname)s: %(message)s'
    )


setup_logging(LOG_DIR)


# =============================================================================
# SSH Utilities
# =============================================================================
def ssh_connect():
    ssh = paramiko.SSHClient()
    ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    try:
        if SSH_KEY_PATH and os.path.exists(SSH_KEY_PATH):
            ssh.connect(SSH_HOST, port=SSH_PORT, username=SSH_USER,
                        key_filename=SSH_KEY_PATH)
        else:
            ssh.connect(SSH_HOST, port=SSH_PORT, username=SSH_USER,
                        password=SSH_PASSWORD)
        return ssh
    except Exception as e:
        logging.error(f"SSH connection failed: {e}")
        raise


def verify_remote_connection(ssh):
    try:
        stdin, stdout, stderr = ssh.exec_command("hostname", timeout=10)
        hostname = stdout.read().decode().strip()
        logging.info(f"Connected to remote host: {hostname}")
        return True
    except paramiko.SSHException as e:
        logging.error(f"SSH connection failed: {e}")
        return False
    except Exception as e:
        logging.error(f"SSH command failed: {e}")
        return False


def execute_command(ssh, remote_command):
    try:
        stdin, stdout, stderr = ssh.exec_command(remote_command, timeout=10)
        output = stdout.read().decode("utf-8") + stderr.read().decode("utf-8")
        exit_status = stdout.channel.recv_exit_status()
        return output, exit_status
    except Exception as e:
        logging.error(f"Command execution failed: {e}")
        return f"Execution Error: {e}", -1


def get_remote_python2_path(ssh):
    for cmd in ["which python2.7", "which python2"]:
        output, status = execute_command(ssh, cmd)
        path = output.strip()
        logging.debug(f"Trying {cmd} -> Output: {path}, Status: {status}")
        if status == 0 and path and not path.startswith("which:"):
            check_cmd = f"test -x {path} && echo exists || echo missing"
            check_output, _ = execute_command(ssh, check_cmd)
            if "exists" in check_output:
                logging.info(f"Found valid Python2 binary: {path}")
                return path
            else:
                logging.warning(f"Python binary path {path} is not executable.")
    raise EnvironmentError(
        "Python 2 not found or not executable on remote machine.")


def download_autotest_report(ssh, remote_dir, local_dir):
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

    import stat
    try:
        recursive_download(remote_dir, local_dir)
    except FileNotFoundError:
        logging.warning(f"Remote results directory {remote_dir} not found.")
    finally:
        sftp.close()


# =============================================================================
# Test Runner
# =============================================================================
def run_test(test_folder, ssh, remote_python2_path):
    control_path = os.path.join(REMOTE_TESTS_ROOT, test_folder, "control")
    log_file_path = os.path.join(LOG_DIR, f"{test_folder}.log")
    test_control_check_cmd = f"test -f {control_path} && echo exists || echo missing"
    output, _ = execute_command(ssh, test_control_check_cmd)
    if "missing" in output:
        logging.warning(
            f"[SKIPPED] {test_folder} - control file not found on remote")
        return (test_folder, "SKIPPED")

    remote_cmd = f"{remote_python2_path} {REMOTE_AUTOTEST_LOCAL} {control_path}"
    logging.info(f"Running test: {test_folder} with command: {remote_cmd}")
    output, exit_status = execute_command(ssh, remote_cmd)

    with open(log_file_path, "w") as log_file:
        log_file.write(output)

    remote_results_dir = os.path.join(REMOTE_RESULTS_ROOT, test_folder)
    local_results_dir = os.path.join(LOG_DIR, test_folder)
    try:
        download_autotest_report(ssh, remote_results_dir, local_results_dir)
        logging.info(
            f"Downloaded Autotest report for {test_folder} to {local_results_dir}")
    except Exception as e:
        logging.warning(
            f"Failed to download Autotest report for {test_folder}: {e}")

    if exit_status == 0:
        return (test_folder, "PASS")
    else:
        return (test_folder, f"FAIL(code {exit_status})")


# =============================================================================
# HTML Report Generation
# =============================================================================
def generate_html_report(results): # Corrected line
    # Define the reports directory path
    reports_dir = os.path.join(LOCAL_AUTOTEST_ROOT, "reports")
    os.makedirs(reports_dir, exist_ok=True)

    # Generate a timestamped filename for the report
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    html_report_path = os.path.join(reports_dir, f"report_{timestamp}.html")

    # HTML content structure
    html_content = """
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="UTF-8">
        <title>Autotest Summary Report</title>
        <style>
            body { font-family: Arial, sans-serif; margin: 20px; }
            h1 { color: #333; }
            table { border-collapse: collapse; width: 100%; }
            th, td { border: 1px solid #ccc; padding: 8px; text-align: left; }
            th { background-color: #f2f2f2; }
            .pass { color: green; }
            .fail { color: red; }
            .skipped { color: orange; }
        </style>
    </head>
    <body>
        <h1>Autotest Summary Report</h1>
        <table>
            <tr>
                <th>Test Name</th>
                <th>Status</th>
            </tr>
    """

    # Populate the table with test results
    for test_name, status in results:
        status_class = ""
        if status.startswith("PASS"):
            status_class = "pass"
        elif status.startswith("FAIL"):
            status_class = "fail"
        elif status.startswith("SKIPPED"):
            status_class = "skipped"
        html_content += f"<tr><td>{test_name}</td><td class='{status_class}'>{status}</td></tr>\n"

    # Close the HTML content
    html_content += """
        </table>
    </body>
    </html>
    """

    # Write the HTML content to the file
    with open(html_report_path, 'w') as html_file:
        html_file.write(html_content)

    print(f"🌐 HTML report saved to: {html_report_path}")
    return html_report_path


# =============================================================================
# Main Execution
# =============================================================================
if __name__ == "__main__":
    ssh = None
    try:
        print("🔌 Connecting to SSH...")
        ssh = ssh_connect()
        print("✅ SSH connection established.")

        if not verify_remote_connection(ssh):
            logging.error("SSH verification failed.")
            print("❌ SSH verification failed. Exiting.")
            if ssh:
                ssh.close()
            exit(1)

        print(f"🚀 Starting autotest run on remote: {REMOTE_TESTS_ROOT}")
        logging.info(f"Starting autotest run on remote: {REMOTE_TESTS_ROOT}")

        remote_python2_path = get_remote_python2_path(ssh)
        print(f"🐍 Using remote Python2 interpreter: {remote_python2_path}")
        logging.info(f"Detected remote python2 path: {remote_python2_path}")

        list_cmd = f"ls -1 {REMOTE_TESTS_ROOT}"
        output, _ = execute_command(ssh, list_cmd)
        test_folders = [folder.strip() for folder in output.splitlines() if
                        folder.strip()]
        print(f"📦 Found {len(test_folders)} test folders to run.")

        results = []
        for test_folder in test_folders:
            print(f"🧪 Running test: {test_folder}")
            result = run_test(test_folder, ssh, remote_python2_path)
            results.append(result)
            print(f"✅ {test_folder:30}: {result[1]}")

        # Write summary to text file
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        summary_file = os.path.join(LOG_DIR, f"summary_{timestamp}.txt")
        with open(summary_file, "w") as summary:
            for test, status in results:
                summary.write(
                    f"{datetime.now().isoformat()} - {test}: {status}\n")

        print("\n✅ All tests completed. Summary:")
        for test, status in results:
            print(f"{test:30}: {status}")

        print(f"\n🗂️ Logs are saved in: {LOG_DIR}")
        print(f"📄 Summary File: {summary_file}")

        # Generate HTML report
        html_report_path = generate_html_report(results)
        print(f"🌐 HTML report saved to: {html_report_path}")

    finally:
        if ssh:
            ssh.close()
            print("🔒 SSH connection closed.")

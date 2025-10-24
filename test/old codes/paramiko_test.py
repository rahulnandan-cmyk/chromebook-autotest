import paramiko
import time

# Define the paths to check on the remote server
remote_paths = [
    "/home/suriyaa/rahul/chromebookFramework_V0_0_3",
    "/home/suriyaa/rahul/chromebookFramework_V0_0_3/autotest",
    "/home/suriyaa/rahul/chromebookFramework_V0_0_3/autotest/client",
    "/home/suriyaa/rahul/chromebookFramework_V0_0_3/autotest/client/autotest-local",
    "/home/suriyaa/rahul/chromebookFramework_V0_0_3/autotest/client/tests/autotest-client-tests-master"
]

# SSH Connection details
SSH_HOST = "172.24.135.181"
SSH_PORT = 1088
SSH_USER = "suriyaa"
SSH_PASSWORD = "test@123"  # Use password for this test, or key-based auth if preferred
SSH_KEY_PATH = None       # Set to a valid key file path if you want to use key-based authentication

def ssh_connect():
    """Establish SSH connection."""
    ssh = paramiko.SSHClient()
    ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    
    # Retry logic for connection
    retries = 5
    for i in range(retries):
        try:
            if SSH_KEY_PATH:
                ssh.connect(SSH_HOST, port=SSH_PORT, username=SSH_USER, key_filename=SSH_KEY_PATH)
            else:
                ssh.connect(SSH_HOST, port=SSH_PORT, username=SSH_USER, password=SSH_PASSWORD)
            print(f"SSH connection established successfully! Attempt {i + 1}")
            return ssh
        except Exception as e:
            print(f"Connection failed (Attempt {i + 1}/{retries}): {e}")
            if i < retries - 1:
                time.sleep(2)  # Wait before retrying
            else:
                raise Exception("Failed to establish SSH connection after several attempts.")
    return ssh

def check_remote_paths(ssh):
    for path in remote_paths:
        stdin, stdout, stderr = ssh.exec_command(f'[ -e "{path}" ] && echo "Exists" || echo "Missing: {path}"')
        result = stdout.read().decode().strip()
        error = stderr.read().decode().strip()
        if error:
            print(f"Error checking path {path}: {error}")
        else:
            print(result)


def main():
    try:
        # Establish SSH connection
        ssh = ssh_connect()
        
        # Check remote paths
        check_remote_paths(ssh)
        
        # Execute a simple command; for example, get the hostname
        stdin, stdout, stderr = ssh.exec_command("hostname")
        hostname = stdout.read().decode().strip()
        print("Remote host name:", hostname)
        
        # Close the SSH connection
        ssh.close()
    except Exception as e:
        print("An error occurred:", e)

if __name__ == "__main__":
    main()

import sys
import os
import subprocess

# Add Infra path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'Infra')))
from remote_access import RemoteAccess

if __name__ == "__main__":
    remote = RemoteAccess(
        hostname="172.24.135.181",
        username="suriyaa",
        password="test@123",
        port=1088
    )

    try:
        # Step 1: Verify directory exists
        directory_check = remote.send_command_expect("ls /home/suriyaa/chromebook/chromebookFramework_V0_0_3/autotest/client")
        if "No such file" in directory_check:
            raise Exception("Autotest client directory not found on remote host!")

        # Step 2: Change to the autotest directory
        remote.send_command_expect("cd /home/suriyaa/rahul/chromebookFramework_V0_0_3/autotest/client")

    
        # Step 3: Run the autotest test
        output = remote.send_command_expect("python2 autotest-local tests/sleep_test/control")
        print("Autotest output:\n", output)

    except Exception as e:
        print(f"Error occurred: {e}")

    finally:
        remote.disconnect()

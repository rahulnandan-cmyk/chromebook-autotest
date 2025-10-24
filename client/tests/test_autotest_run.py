import sys
import os

# Add parent directory of Infra to the path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'Infra')))

from remote_access import RemoteAccess

def test_run_autotest():
    # Absolute path to the autotest/client dir
    client_dir = "/home/vvdn/chromebook/chromebookFramework_V0_0_3/autotest/client"

    # Full command to run
    result = subprocess.run(
        ["python2", "autotest-local", "tests/sleep_test/control"],
        cwd=client_dir,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE
    )

    print("STDOUT:\n", result.stdout.decode())
    print("STDERR:\n", result.stderr.decode())

    assert result.returncode == 0, "Autotest test execution failed"

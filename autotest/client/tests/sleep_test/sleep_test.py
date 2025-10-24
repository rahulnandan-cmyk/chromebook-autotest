from autotest.client import test
import time

class sleep_test(test.test):
    version = 1

    def run_once(self):
        time.sleep(5)  # Sleep for 5 seconds


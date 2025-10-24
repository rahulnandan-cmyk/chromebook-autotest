import os
import shutil

# Step 1: Listing contents of the original Autotest folder
print("Step 1: Listing ~/autotest/autotest/")
autotest_src = os.path.expanduser("~/autotest/autotest/")
print(os.listdir(autotest_src))

# Step 2: Navigate to the Chromebook framework
framework_path = os.path.expanduser("~/chromebook/chromebookFramework_V0_0_3")
os.chdir(framework_path)

# Step 3: Copy test files from ~/chromebook/chromebookFramework_V0_0_3/test/ to client/tests/
test_src = os.path.join(framework_path, "test")
test_dest = os.path.join(framework_path, "client", "tests")
os.makedirs(test_dest, exist_ok=True)  # Make sure the target directory exists
print(f"Copying test files from {test_src} to {test_dest}")
shutil.copytree(test_src, test_dest, dirs_exist_ok=True)

# Optional: List the files in client/tests to verify everything is copied
print("Step 4: Verifying copied files in ~/chromebook/chromebookFramework_V0_0_3/client/tests/")
print(os.listdir(test_dest))


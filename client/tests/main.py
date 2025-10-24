''' Main pytest file for execution the testscripts '''
''' Main pytest file for execution the testscripts '''
import sys
import os

# Append the parent directory (root project) to sys.path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from Infra.remote_access import RemoteAccess
import pytest
import yaml

class Data():
    """ To Store the variales for all the modules """
    pass
        
# Execute all the .py files in the directory where the test scripts is located.
script_dir = os.path.dirname(os.path.abspath(__file__))
FILES = os.listdir(script_dir)
script_subdir = []

for filename in FILES:
    if filename == f"{__name__}.py":
        continue
    filepath = os.path.join(script_dir, filename)

    # execute only .py files
    if  os.path.isfile(filepath) and filepath.endswith(".py"):
        with open(filepath, "rb") as f:
            data = f.read()
        exec(compile(data, filepath, "exec"))

    # also py files from this dirs
    elif os.path.isdir(filepath) and filename in script_subdir:
        script_files = os.listdir(filepath)
        for c_file in script_files:
            fp = os.path.join(filepath, c_file)
            if os.path.isfile(fp) and fp.endswith(".py"):
                with open(fp, "rb") as f:
                    data = f.read()
                exec(compile(data, fp, "exec"))

def setup_module():
    ''' Setup Modules '''
    try:
        with open("testbed.yaml", 'r') as file:
            data = yaml.safe_load(file)
            obj = RemoteAccess(**data['DUT_A'])
            setattr(Data, "device", obj)
    except FileNotFoundError:
        print(f"Error: testbed.yaml file not fount at {os.path.dirname(os.path.abspath(__file__))}")

def teardown_module():
    ''' Teardown Modules '''
    Data.device.disconnect()
    pass
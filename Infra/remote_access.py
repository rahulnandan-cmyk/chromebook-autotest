''' Device Remote Access '''
import paramiko
from paramiko_expect import SSHClientInteraction

class RemoteAccess:
    def __init__(self, hostname, username, password, port = 22, prompt = None, newline = "\n"):
        '''
        Initalizing the Remote Access Class

        :params hostname: Host IP Address or Name of the device
        :params username: Host login password of tht device
        :params port: Host port number for console access(default: 22)
        '''
        self.hostname = hostname
        self.username = username
        self.password = password
        self.port = port
        self.prompt = prompt if prompt else list([r"^>\s*", r".*[#$]\s*"])
        self.newline = newline

        self.client = paramiko.SSHClient()
        self.client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        self.client.connect(hostname = self.hostname, port = self.port, username = self.username, password = self.password)
        self.interact = SSHClientInteraction(self.client, timeout=10, display=True, buffer_size=65535, newline=self.newline)

    def send_command_expect(self, command, timeout = None, prompt = None):
        '''
        Send Command with Expect 
        
        :params command: Command to execute
        :params timeout: timeout in seconds, default 30. \
                            Timeout set to 5sec if not expecting any prompt
        :params prompt: regex string to match from the output

        :return output: Remote command output string
        '''

        if prompt == '' and timeout is None:
            timeout = 5
        else:
            prompt = self.prompt if prompt is None else prompt
            if timeout is None:
                timeout = 30

        if command in ["\n"]:
            self.interact.send("")
        elif command:
            print(f"\n+++ Tx:\n{command}\n+++\n")
            self.interact.send(command)

        # Waiting for the prompt to expose in the output till the timeout
        status = self.interact.expect(prompt, timeout=timeout)     
        output = self.interact.current_output_clean

        if status == -1 and prompt != '':
            raise Exception(f"Failed to match the prompt for the command '{command}'" +\
                            f" return status: {status}. Output: ->{output}<-")
        else:
            print(f"Prompt Matched as Expected: {prompt} - Status: {bool(status)}")
        print(f"\n+++ Rx:\n{output}\n+++\n")
        
        return output
    
    def disconnect(self):
        '''
        Disconecting the Remote Device
        '''

        self.client.close()
        print(f" Remote Access is closed ")

    def list_directory(self, directory_path) -> list[str]:
        '''
        Listing Files from Directory

        :params directory_path: Directory Path to List elements

        :return list_dir: 
        '''
        
        path = self.send_command(command=f"realpath {directory_path}")
        try:
            print(f"\n+++Tx:{directory_path}+++\n")
            list_dir = self.send_command_expect(f"ls {path}")       # Need to change to sftp
            print(f"+++Rx:{list_dir}+++\n")
            return list_dir
        except Exception as e:
            print(f"Error is raised as {e}")

    def make_directory(self, directory_name, base_path = "."):
        '''
        Make New Directory

        :params directory_name: Name to create a new directory
        :params base_path: x`
        '''



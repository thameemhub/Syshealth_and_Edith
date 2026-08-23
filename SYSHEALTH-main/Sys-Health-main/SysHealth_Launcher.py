import os
import sys
import subprocess

def main():
    # Hide the console window
    startupinfo = None
    if os.name == 'nt':
        startupinfo = subprocess.STARTUPINFO()
        startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW

    base_dir = os.path.dirname(os.path.abspath(sys.argv[0]))
    main_script = os.path.join(base_dir, "main.py")
    
    if os.path.exists(main_script):
        # We launch the python executable found in the current environment
        subprocess.Popen([sys.executable, main_script], startupinfo=startupinfo)
    else:
        # Fallback if python is in path
        subprocess.Popen(["python", "main.py"], startupinfo=startupinfo)

if __name__ == "__main__":
    main()

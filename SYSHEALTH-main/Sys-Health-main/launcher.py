import os
import sys
import zipfile
import subprocess
import tempfile
import shutil
import atexit

def main():
    # Find the base path where PyInstaller unpacks the payload
    if hasattr(sys, '_MEIPASS'):
        base_path = sys._MEIPASS
    else:
        base_path = os.path.dirname(os.path.abspath(__file__))
        
    zip_path = os.path.join(base_path, 'app_payload.zip')
    
    if not os.path.exists(zip_path):
        # Fallback for debugging
        sys.exit(1)
        
    # Create a unique temporary directory
    temp_dir = tempfile.mkdtemp(prefix="syshealth_app_")
    
    # Ensure cleanup on exit
    def cleanup():
        try:
            shutil.rmtree(temp_dir, ignore_errors=True)
        except:
            pass
    atexit.register(cleanup)
    
    print("\n===========================================")
    print("   SysHealth+ AI Engine v4.0               ")
    print("===========================================\n")
    print("Extracting AI Models and Framework... Please wait, this may take a minute or two.")
    
    # Extract the payload
    try:
        with zipfile.ZipFile(zip_path, 'r') as zip_ref:
            zip_ref.extractall(temp_dir)
    except Exception as e:
        print(f"Extraction failed: {e}")
        sys.exit(2)
        
    exe_path = os.path.join(temp_dir, 'SysHealth_App.exe')
    
    if not os.path.exists(exe_path):
        print("Error: SysHealth_App.exe not found after extraction.")
        sys.exit(3)
        
    print("Extraction complete. Starting SysHealth+...")
    
    # Run the application (wait for it to finish)
    subprocess.call([exe_path], cwd=temp_dir)

if __name__ == '__main__':
    main()

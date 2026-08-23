using System;
using System.Diagnostics;
using System.IO;

namespace SysHealthLauncher {
    class Program {
        static void Main(string[] args) {
            try {
                string baseDir = AppDomain.CurrentDomain.BaseDirectory;
                string script = Path.Combine(baseDir, "main.py");
                if (File.Exists(script)) {
                    ProcessStartInfo psi = new ProcessStartInfo();
                    psi.FileName = "pythonw.exe";
                    psi.Arguments = "\"" + script + "\"";
                    psi.UseShellExecute = false;
                    psi.CreateNoWindow = true;
                    Process.Start(psi);
                } else {
                    // Try without 'w' for debugging if needed, but pythonw hides console
                    ProcessStartInfo psi = new ProcessStartInfo();
                    psi.FileName = "python.exe";
                    psi.Arguments = "main.py";
                    psi.UseShellExecute = true;
                    psi.CreateNoWindow = true;
                    Process.Start(psi);
                }
            } catch (Exception ex) {
                // Silently exit
            }
        }
    }
}

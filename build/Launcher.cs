// Kosay Voice Studio.exe: starts the app (embedded Python + desktop.py) without a console window.
using System; using System.Diagnostics; using System.IO; using System.Windows.Forms;
[assembly: System.Reflection.AssemblyTitle("Kosay Voice Studio")]
[assembly: System.Reflection.AssemblyProduct("Kosay Voice Studio")]
[assembly: System.Reflection.AssemblyCompany("Kosay Studio")]
[assembly: System.Reflection.AssemblyCopyright("Kosay Studio")]
[assembly: System.Reflection.AssemblyVersion("2.0.0.0")]
[assembly: System.Reflection.AssemblyFileVersion("2.0.0.0")]
static class Launcher {
  [STAThread] static void Main() {
    string dir = AppDomain.CurrentDomain.BaseDirectory;
    string py = Path.Combine(dir, "python", "pythonw.exe"), app = Path.Combine(dir, "desktop.py");
    if (!File.Exists(py) || !File.Exists(app)) { MessageBox.Show("ملفات البرنامج ناقصة. أعد تثبيت Kosay Voice Studio.", "Kosay Voice Studio"); return; }
    var p = new ProcessStartInfo(py, "\"" + app + "\"") { WorkingDirectory = dir, UseShellExecute = false, CreateNoWindow = true };
    Process.Start(p);
  }
}

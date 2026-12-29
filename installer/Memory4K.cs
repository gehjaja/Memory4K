using System;
using System.IO;
using System.Diagnostics;
using System.Windows.Forms;
using System.Reflection;
[assembly: AssemblyTitle("记忆只有 4KB")]
[assembly: AssemblyProduct("记忆只有 4KB")]
[assembly: AssemblyVersion("2.0.0.0")]
static class Launcher {
    [STAThread]
    static void Main(string[] args) {
        string root=Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"app");
        try {
            var start=new ProcessStartInfo(Path.Combine(root,"pythonw.exe"),
                "-B -X utf8 desktop_main.py"+(args.Length==1 && args[0]=="--no-browser"?" --no-browser":""));
            start.WorkingDirectory=root;
            start.UseShellExecute=false;
            using (var child=Process.Start(start)) { child.WaitForExit(); }
        } catch(Exception) {
            MessageBox.Show("无法启动内置运行环境，请重新安装。","记忆只有 4KB", MessageBoxButtons.OK,MessageBoxIcon.Error);
        }
    }
}

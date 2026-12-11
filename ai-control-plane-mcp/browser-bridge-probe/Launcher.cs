using System;
using System.Diagnostics;
using System.IO;
using System.Threading.Tasks;
class Launcher {
 static int Main(string[] args) {
  if(args.Length<1 || args[0]!="chrome-extension://ednfaoacnohfhldfgmpgjmnbkohnmfdk/") return 3;
  string dir=AppDomain.CurrentDomain.BaseDirectory;
  string python=File.ReadAllText(Path.Combine(dir,"python-path.txt")).Trim();
  if(!Path.IsPathRooted(python)||!File.Exists(python))return 4;
  var psi=new ProcessStartInfo(python,"-B \""+Path.Combine(dir,"host.py")+"\""){
   UseShellExecute=false,CreateNoWindow=true,RedirectStandardInput=true,RedirectStandardOutput=true,WorkingDirectory=dir
  };
  using(var p=Process.Start(psi)){
   Task input=Task.Run(()=>{try{Console.OpenStandardInput().CopyTo(p.StandardInput.BaseStream);}finally{p.StandardInput.Close();}});
   p.StandardOutput.BaseStream.CopyTo(Console.OpenStandardOutput());
   p.WaitForExit();return p.ExitCode;
  }
 }
}

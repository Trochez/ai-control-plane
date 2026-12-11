using System;
using System.Diagnostics;
using System.IO;
using System.Threading.Tasks;
class Launcher {
 static byte[] ReadExact(Stream s,int n,bool eof=false){
  byte[] b=new byte[n];int k=0;
  while(k<n){int r=s.Read(b,k,n-k);if(r==0){if(eof&&k==0)return null;throw new EndOfStreamException();}k+=r;}
  return b;
 }
 static byte[] ReadFrame(Stream s){
  byte[] h=ReadExact(s,4,true);if(h==null)return null;
  int n=BitConverter.ToInt32(h,0);if(n<1||n>4096)throw new InvalidDataException("frame");
  byte[] b=ReadExact(s,n),f=new byte[n+4];Buffer.BlockCopy(h,0,f,0,4);Buffer.BlockCopy(b,0,f,4,n);return f;
 }
 static int Main(string[] args) {
  if(args.Length<1 || args[0]!="chrome-extension://ednfaoacnohfhldfgmpgjmnbkohnmfdk/") return 3;
  string dir=AppDomain.CurrentDomain.BaseDirectory;
  string python=File.ReadAllText(Path.Combine(dir,"python-path.txt")).Trim();
  if(!Path.IsPathRooted(python)||!File.Exists(python))return 4;
  var psi=new ProcessStartInfo(python,"-B \""+Path.Combine(dir,"host.py")+"\""){
   UseShellExecute=false,CreateNoWindow=true,RedirectStandardInput=true,RedirectStandardOutput=true,WorkingDirectory=dir
  };
  using(var p=Process.Start(psi)){
   try{
    Stream input=Console.OpenStandardInput(),output=Console.OpenStandardOutput();
    while(true){
     byte[] f;
     try{f=ReadFrame(input);}catch(InvalidDataException){return 0;}
     if(f==null)break;
     p.StandardInput.BaseStream.Write(f,0,f.Length);p.StandardInput.BaseStream.Flush();
     var reply=Task.Run(()=>ReadFrame(p.StandardOutput.BaseStream));
     if(!reply.Wait(5000)||reply.Result==null)return 5;
     output.Write(reply.Result,0,reply.Result.Length);output.Flush();
    }
    p.StandardInput.Close();if(!p.WaitForExit(2000))return 6;return p.ExitCode;
   }catch(Exception){return 7;}
   finally{if(!p.HasExited){try{p.Kill();p.WaitForExit(1000);}catch{}}}
  }
 }
}

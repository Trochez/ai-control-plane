Option Explicit
' Fixed entry points only. No caller-supplied executable or arbitrary arguments.
Dim shell, fs, base, pwsh, mode, script, profile, re, code, pin, stream, python, service, task, procenv, instance
Set shell = CreateObject("WScript.Shell")
Set fs = CreateObject("Scripting.FileSystemObject")
base = fs.GetParentFolderName(WScript.ScriptFullName)
shell.CurrentDirectory = base
If WScript.Arguments.Count < 1 Then WScript.Quit 64
mode = WScript.Arguments.Item(0)
If mode = "worker" And WScript.Arguments.Count = 1 Then
    ' Direct pinned Python launch avoids a PowerShell console and execution-policy bypass.
    pin = base & "\worker-python.path"
    If Not fs.FileExists(pin) Then WScript.Quit 66
    Set stream = CreateObject("ADODB.Stream")
    stream.Type = 2
    stream.Charset = "utf-8"
    stream.Open
    stream.LoadFromFile pin
    python = Trim(Replace(Replace(stream.ReadText, vbCr, ""), vbLf, ""))
    stream.Close
    If Not fs.FileExists(python) Then WScript.Quit 66
    Set procenv = shell.Environment("PROCESS")
    If procenv("CONTROL_PLANE_API_KEY") <> "" Then procenv.Remove "CONTROL_PLANE_API_KEY"
    code = shell.Run(Quote(python) & " " & Quote(base & "\acp_worker_supervisor.py") & " " & Quote(base & "\config.json"), 0, True)
ElseIf mode = "kick" And WScript.Arguments.Count = 1 Then
    ' Finite task: only ask the existing enabled primary task to start.
    Set service = CreateObject("Schedule.Service")
    service.Connect
    Set task = service.GetFolder("\").GetTask("ACP-Worker-Elevated")
    If Not task.Enabled Then WScript.Quit 0
    If task.State = 4 Or task.State = 2 Then WScript.Quit 0
    Set instance = task.Run(Empty)
    code = 0
ElseIf mode = "tunnel" And WScript.Arguments.Count <= 2 Then
    profile = ""
    If WScript.Arguments.Count = 2 Then profile = WScript.Arguments.Item(1)
    Set re = New RegExp
    re.Pattern = "^[A-Za-z0-9_-]{1,80}$"
    If profile <> "" And Not re.Test(profile) Then WScript.Quit 64
    pwsh = shell.ExpandEnvironmentStrings("%SystemRoot%") & "\System32\WindowsPowerShell\v1.0\powershell.exe"
    script = base & "\Start-ACP-TunnelBackground.ps1"
    code = shell.Run(Quote(pwsh) & " -NoProfile -NonInteractive -WindowStyle Hidden -File " & Quote(script) & IIf(profile = "", "", " -TunnelProfile " & profile), 0, True)
Else
    WScript.Quit 64
End If
WScript.Quit code
Function Quote(value)
    Quote = Chr(34) & value & Chr(34)
End Function

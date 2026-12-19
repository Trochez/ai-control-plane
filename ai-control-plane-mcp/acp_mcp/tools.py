"""Allowlisted capabilities; privilege changes require out-of-band local approval.

This module has no third-party dependencies and never uses shell=True.
"""
from __future__ import annotations

import fnmatch
import hashlib
import json
import os
import platform
import re
import secrets
import shlex
import shutil
import signal
import stat
import subprocess
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Callable

from .config import Config, expand
from .policy import Policy, Denied
from .store import Store
from .ssh_read import ReadProfiles

SECRET_OUTPUT = re.compile(r'(?i)(authorization\s*:\s*bearer\s+)[^\s]+|(sk-[A-Za-z0-9_-]{12,})|(AKIA[0-9A-Z]{16})|((?:^|[\s\"\'])(?:[A-Za-z0-9_]*(?:TOKEN|API_KEY|SECRET|PASSWORD|ACCESS_KEY)[A-Za-z0-9_]*)(?:[\"\']?\s*[:=]\s*))[^\s\"\']+')

def redact(text: str) -> str:
    return SECRET_OUTPUT.sub(lambda match: (match.group(1) or match.group(4) or '')+'[REDACTED]', text)


def size_limited(data: bytes, maximum: int) -> str:
    return redact(data[:maximum].decode('utf-8', errors='replace')) + ('\n[TRUNCATED]' if len(data)>maximum else '')


def schema(properties: dict, required: list[str] | None = None):
    return {'type':'object','properties':properties,'required':required or [],'additionalProperties':False}

STR={'type':'string'}
INTEGER={'type':'integer'}
BOOLEAN={'type':'boolean'}
ARGS={'type':'array','items':{'type':'string'},'minItems':1,'maxItems':48}
OBJ={'type':'object'}

TOOL_DEFS = [
('server_info','Server version, capabilities, security posture and configured integration availability',{},[],True,False),
('list_roots','List explicitly authorized workspace aliases; no discovery of private directories',{},[],True,False),
('list_files','List non-secret directory entries under an allowed root',{'root':STR,'path':STR,'limit':INTEGER},['root'],True,False),
('read_file','Read UTF-8 text in an allowed root, with secret-file protection and size limits',{'root':STR,'path':STR},['root','path'],True,False),
('file_metadata','Metadata and SHA256 for a file in an allowed root',{'root':STR,'path':STR},['root','path'],True,False),
('search_text','Search for a literal text fragment across allowed files, bounded to limit and byte budget',{'root':STR,'query':STR,'path':STR,'limit':INTEGER},['root','query'],True,False),
('research_wsl_log_tail','Read bounded redacted log tail under an existing WSL read-authorized root; use instead of run_command. No arbitrary command.',{'root':STR,'path':STR,'max_bytes':INTEGER},['root','path'],True,False),
('research_wsl_checkpoint','Read checkpoint slot count and manifest existence under an existing WSL read-authorized root; no shell.',{'root':STR,'path':STR},['root','path'],True,False),
('research_wsl_offline_run','Run a locally registered and qualified fixed offline Python profile under a scoped WSL grant. No caller commands, host mounts or network.',{'root':STR,'profile':STR},['root','profile'],False,False),
('research_wsl_download','Download a public historical Binance ZIP with published SHA256 under an explicit scoped WSL grant. No credentials, redirects or extraction.',{'root':STR,'path':STR,'sha256':STR},['root','path','sha256'],False,False),
('research_wsl_resources','Read WSL CPU, load and disk capacity for an existing authorized root; no shell.',{'root':STR},['root'],True,False),
('system_snapshot','Read OS/platform, CPU, memory and disk utilization metadata',{},[],True,False),
('process_list','List process metadata (never process environment or command-line secrets)',{'limit':INTEGER},[],True,False),
('git_status','Read Git status in an allowed repository',{'root':STR,'path':STR},['root'],True,False),
('git_diff','Read tracked file changes without invoking external diff commands',{'root':STR,'path':STR,'cached':BOOLEAN},['root'],True,False),
('docker_ps','List Docker containers (opt-in, read only)',{},[],True,False),
('docker_logs','Read redacted Docker logs (opt-in)',{'container':STR,'tail':INTEGER},['container'],True,False),
('service_get','Fetch a preconfigured, exact allowed endpoint; no arbitrary URLs',{'service':STR,'path':STR},['service','path'],True,False),
('ssh_read_profiles','List fixed SSH read profiles and local grant status',{'host':STR},['host'],True,False),
('ssh_read_query','Execute a fixed read-only SSH profile with a live local grant; no arbitrary commands',{'host':STR,'profile':STR},['host','profile'],True,False),
('list_ssh_hosts','List the operator-configured SSH host aliases only',{},[],True,False),
('list_workspace_agents','List configured ChatGPT Workspace Agent trigger aliases (no tokens)',{},[],True,False),
('workspace_agent_status','Check a Workspace Agent trigger run through the official API; response text is unavailable',{'agent':STR,'run_id':STR},['agent','run_id'],True,False),
('list_jobs','List execution jobs with durable state',{'limit':INTEGER},[],True,False),
('job_status','Inspect one execution job',{'job_id':STR},['job_id'],True,False),
('job_log','Read tail of job output with basic secret redaction',{'job_id':STR,'max_bytes':INTEGER},['job_id'],True,False),
('audit_recent','Read recent security metadata from the audit journal',{'limit':INTEGER},[],True,False),
('write_file','Write one text file atomically (requires a time-limited local write grant and expected SHA)',{'root':STR,'path':STR,'content':STR,'expected_sha256':STR},['root','path','content','expected_sha256'],False,True),
('make_directory','Create a directory under an authorized root (local write grant required)',{'root':STR,'path':STR},['root','path'],False,False),
('request_action','Create an exact action request. If APPROVED by existing local command trust, execute directly; otherwise require local approval. Prefer typed research tools.',{'action':STR,'arguments':OBJ},['action','arguments'],False,False),
('execute_action','Execute an EXACT, locally approved, single-use action; never approves anything itself',{'request_id':STR,'action':STR,'arguments':OBJ},['request_id','action','arguments'],False,True),
]

TOOLS=[]
for name, description, props, required, readonly, destructive in TOOL_DEFS:
    TOOLS.append({'name':name,'title':name.replace('_',' ').title(),'description':description,
                  'inputSchema':schema(props,required),
                  'annotations':{'readOnlyHint':readonly,'destructiveHint':destructive,
                                 'idempotentHint':readonly,'openWorldHint':name in ('ssh_read_query','service_get','execute_action','workspace_agent_status','research_wsl_download')}})

ACTIONS = ('run_command','ssh_command','start_plan','run_preflight','cancel_job','delete_file','docker_action','workspace_agent_trigger')

class Gateway:
    def __init__(self, config: Config):
        self.cfg = config
        self.policy = Policy(config)
        self.store = Store(config.state_dir)
        self.ssh_read = ReadProfiles(self)
        self._jobs: dict[str, subprocess.Popen] = {}
        self._lock = threading.Lock()
        self.started = time.time()
        self.instance = 'instance_' + secrets.token_hex(6)

    def call(self, name: str, args: dict) -> Any:
        if name not in {tool['name'] for tool in TOOLS}:
            raise ValueError('Unknown tool')
        if not isinstance(args,dict):
            raise ValueError('Tool arguments must be an object')
        definition=next(x for x in TOOLS if x['name']==name)
        allowed=definition['inputSchema']['properties']
        if (set(args)-set(allowed)) or (set(definition['inputSchema']['required'])-set(args)):
            raise ValueError('Unknown or missing tool arguments')
        for key, value in args.items():
            t=allowed[key]['type']
            if (t=='string' and not isinstance(value,str)) or (t=='integer' and (not isinstance(value,int) or isinstance(value,bool))) or (t=='boolean' and not isinstance(value,bool)) or (t=='array' and not isinstance(value,list)) or (t=='object' and not isinstance(value,dict)):
                raise ValueError(f'Invalid type: {key}')
        try:
            result=getattr(self,name)(**args)
            self.store.audit(name,'OK',{'root':args.get('root'), 'action':args.get('action')})
            return result
        except Exception as exc:
            self.store.audit(name,'ERROR',{'error_type':type(exc).__name__})
            raise

    def server_info(self):
        return {'name':'ai-control-plane-mcp','version':'1.1.0-rc3','protocols':['2025-11-25','2025-06-18'],
                'instance':self.instance,'uptime_seconds':int(time.time()-self.started),
                'roots':list(self.cfg.roots),'tools':len(TOOLS),'actions_requiring_local_approval':ACTIONS,
                'security':'loopback-only HTTP; local approval by default; opt-in command trust is NOT isolated',
                'command_trust':self.store.command_trust_status({k:str(v) for k,v in self.cfg.roots.items()}) if os.getuid()!=0 else {},
                'ai_loop_configured':bool(self.cfg.ai_loop_start), 'ssh_hosts':list(self.cfg.ssh_hosts), 'workspace_agents':list(self.cfg.workspace_agents)}

    def list_roots(self):
        return {'roots':[{'alias':k,'path':str(v)} for k,v in self.cfg.roots.items()]}

    def list_files(self, root: str, path: str='.', limit: int=100):
        target=self.policy.path(root,path)
        if not target.is_dir(): raise ValueError('Not a directory')
        out=[]
        for f in sorted(target.iterdir(),key=lambda p:p.name.lower()):
            try:
                self.policy.check_name(f.name)
                resolved=self.policy.path(root,str(f.relative_to(self.cfg.roots[root])))
                if not resolved.exists(): continue
                st=resolved.stat()
                out.append({'name':f.name,'type':'directory' if resolved.is_dir() else 'file',
                            'bytes':st.st_size if resolved.is_file() else None})
            except (Denied,OSError,ValueError):
                continue
            if len(out)>=max(1,min(limit,300)):break
        return {'root':root,'path':path,'entries':out}

    def read_file(self, root: str, path: str):
        target=self.policy.path(root,path)
        self.policy.ensure_file(target)
        data=target.read_bytes()
        if b'\x00' in data: raise ValueError('Binary files not supported by read_file')
        return {'root':root,'path':path,'content':size_limited(data,self.cfg.max_read_bytes),
                'sha256':hashlib.sha256(data).hexdigest()}

    def file_metadata(self, root: str, path: str):
        target=self.policy.path(root,path)
        self.policy.ensure_file(target)
        return {'root':root,'path':path,'size':target.stat().st_size,
                'sha256':hashlib.sha256(target.read_bytes()).hexdigest(),
                'modified_at':target.stat().st_mtime}

    def search_text(self, root: str, query: str, path: str='.', limit: int=50):
        if not query or len(query)>256:raise ValueError('Search query must be 1-256 characters')
        base=self.policy.path(root,path)
        if not base.is_dir():raise ValueError('Search path must be a directory')
        results=[]; visited=0; budget=4*1024*1024
        for current, dirs, files in os.walk(base,followlinks=False):
            dirs[:]=[d for d in dirs if not Path(current,d).is_symlink() and self._safe_relative(root,Path(current,d))]
            for filename in files:
                file=Path(current,filename)
                if not self._safe_relative(root,file):continue
                try:
                    if not file.is_file() or file.stat().st_size>self.cfg.max_read_bytes:continue
                    data=file.read_bytes(); budget-=len(data);visited+=1
                    if b'\x00' in data:continue
                    for num,line in enumerate(data.decode('utf-8','replace').splitlines(),start=1):
                        if query.casefold() in line.casefold():
                            results.append({'file':str(file.relative_to(self.cfg.roots[root])), 'line':num,'text':redact(line[:250])})
                            if len(results)>=max(1,min(limit,100)):break
                except (OSError,ValueError):pass
                if len(results)>=max(1,min(limit,100)) or budget<=0:break
            if len(results)>=max(1,min(limit,100)) or budget<=0:break
        return {'root':root,'query':query,'files_visited':visited,'matches':results,'truncated':budget<=0}

    def _safe_relative(self,root:str,path:Path):
        try:
            self.policy.path(root,str(path.relative_to(self.cfg.roots[root])))
            return True
        except (ValueError,Denied):return False

    def _research_fd(self, root, relative, directory=False):
        # Linux directory-descriptor traversal: never follow links, including during races.
        self.policy.path(root,relative)
        if not isinstance(relative,str) or chr(92) in relative or chr(0) in relative:
            raise Denied("Invalid relative path")
        parts=Path(relative).parts
        if any(p in ('..','.') or ':' in p for p in parts):
            raise Denied("Invalid path component")
        if not parts and not directory: raise Denied("File required")
        fd=os.open(self.cfg.roots[root],os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
        try:
            for i,part in enumerate(parts):
                self.policy.check_name(part)
                flags=os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK
                if i<len(parts)-1 or directory: flags|=os.O_DIRECTORY
                child=os.open(part,flags,dir_fd=fd)
                os.close(fd);fd=child
            st=os.fstat(fd)
            if directory and not stat.S_ISDIR(st.st_mode): raise Denied("Directory required")
            if not directory and (not stat.S_ISREG(st.st_mode) or st.st_nlink!=1): raise Denied("Regular unlinked file required")
            return fd
        except BaseException:
            os.close(fd);raise

    def research_wsl_log_tail(self,root:str,path:str,max_bytes:int=12000):
        if type(max_bytes) is not int or not 1<=max_bytes<=65536: raise ValueError("Invalid byte limit")
        if Path(path).suffix.lower() not in ('.log','.txt','.out','.err'): raise Denied("Log extension required")
        fd=self._research_fd(root,path)
        with os.fdopen(fd,'rb') as f:
            size=os.fstat(f.fileno()).st_size
            f.seek(max(0,size-max_bytes))
            data=f.read(max_bytes)
        return {'root':root,'path':path,'size':size,'tail':size_limited(data,max_bytes),'truncated':size>max_bytes}

    def research_wsl_checkpoint(self,root:str,path:str):
        try: fd=self._research_fd(root,path,True)
        except FileNotFoundError: return {'exists':False}
        count=0; truncated=False
        try:
            try:
                slots=os.open('slots',os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=fd)
            except FileNotFoundError: slots=None
            if slots is not None:
                try:
                    with os.scandir(slots) as entries:
                        for i,e in enumerate(entries):
                            if i>=10000: truncated=True;break
                            if e.name.endswith('.json') and e.is_file(follow_symlinks=False) and e.stat(follow_symlinks=False).st_nlink==1:
                                try: self.policy.check_name(e.name)
                                except Denied: continue
                                count+=1
                finally: os.close(slots)
            try:
                st=os.stat('manifest.json',dir_fd=fd,follow_symlinks=False)
                manifest=stat.S_ISREG(st.st_mode) and st.st_nlink==1
            except FileNotFoundError: manifest=False
            return {'root':root,'path':path,'exists':True,'slots':count,'truncated':truncated,'manifest_exists':manifest}
        finally: os.close(fd)

    def research_wsl_offline_run(self,root:str,profile:str):
        from .research_exec import run
        result=run(self.cfg,self.store,root,profile)
        result['stdout']=size_limited(result['stdout'].encode('utf-8'),self.cfg.max_tool_output)
        result['stderr']=size_limited(result['stderr'].encode('utf-8'),self.cfg.max_tool_output)
        return result

    def research_wsl_download(self,root:str,path:str,sha256:str):
        from .research_download import download
        return download(self.cfg,self.store,root,path,sha256)

    def research_wsl_resources(self,root:str):
        fd=self._research_fd(root,'.',True)
        try:
            disk=os.fstatvfs(fd)
            return {'root':root,'scope':'WSL gateway host','logical_cpus':os.cpu_count(),
                    'load':list(os.getloadavg()),'disk':{'total':disk.f_blocks*disk.f_frsize,'free':disk.f_bavail*disk.f_frsize,'used':(disk.f_blocks-disk.f_bfree)*disk.f_frsize}}
        finally: os.close(fd)

    def system_snapshot(self):
        disk=shutil.disk_usage(Path.home())
        data={'os':platform.platform(),'python':platform.python_version(),'architecture':platform.machine(),
              'logical_cpus':os.cpu_count(),'home_disk_gb':{k:round(v/(1024**3),2) for k,v in {'total':disk.total,'used':disk.used,'free':disk.free}.items()}}
        if Path('/proc/meminfo').is_file():
            vals={}
            for line in Path('/proc/meminfo').read_text().splitlines():
                if line.startswith(('MemTotal:', 'MemAvailable:')):
                    key,value=line.split(':',1);vals[key]=value.strip()
            data['memory']=vals
        return data

    def _subprocess(self, argv: list[str],cwd:Path|None=None,timeout:int|None=None) -> dict:
        self.policy.safe_command(argv)
        timeout=max(1,min(timeout or self.cfg.command_timeout,self.cfg.command_timeout))
        env={'PATH':os.getenv('PATH','/usr/local/bin:/usr/bin:/bin'), 'HOME':str(Path.home()),'LANG':'C.UTF-8'}
        try:
            proc=subprocess.run(argv,cwd=cwd,timeout=timeout,stdin=subprocess.DEVNULL,
                                capture_output=True,env=env,check=False)
        except subprocess.TimeoutExpired as exc:
            raise TimeoutError(f'Command timed out after {timeout}s') from exc
        return {'exit_code':proc.returncode,
                'stdout':size_limited(proc.stdout,self.cfg.max_tool_output),
                'stderr':size_limited(proc.stderr,self.cfg.max_tool_output)}

    def process_list(self,limit:int=40):
        if not shutil.which('ps'):raise ValueError('ps is not installed')
        out=self._subprocess(['ps','-eo','pid,ppid,stat,etime,comm'],timeout=15)
        return {'processes':'\n'.join(out['stdout'].splitlines()[:max(1,min(limit,200))+1])}

    def _git(self,root:str,path:str,cmd:list[str]):
        cwd=self.policy.path(root,path)
        if not cwd.is_dir():raise ValueError('Git path must be a directory')
        if not shutil.which('git'):raise ValueError('git unavailable')
        return self._subprocess(['git','--no-optional-locks','-c','core.fsmonitor=false',
            '-c','core.hooksPath=/dev/null','-c','diff.external=','-c','protocol.file.allow=never',*cmd],cwd=cwd)

    def git_status(self,root:str,path:str='.'):
        return self._git(root,path,['status','--short','--branch','--untracked-files=no'])

    def git_diff(self,root:str,path:str='.',cached:bool=False):
        return self._git(root,path,['--no-pager','diff','--no-ext-diff','--no-textconv',*(['--cached'] if cached else []),'--'])

    def docker_ps(self):
        if not self.cfg.enable_docker_read:raise PermissionError('Docker reads disabled in config')
        return self._subprocess(['docker','ps','-a','--format','{{json .}}'],timeout=20)

    def docker_logs(self,container:str,tail:int=50):
        if not self.cfg.enable_docker_read:raise PermissionError('Docker reads disabled in config')
        if not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_.-]{0,127}',container):raise ValueError('Invalid container name')
        return self._subprocess(['docker','logs','--tail',str(max(1,min(tail,200))),container],timeout=20)

    def service_get(self, service:str,path:str):
        spec=self.cfg.services.get(service)
        if not spec:raise PermissionError('Service not configured')
        allowed=spec.get('allowed_paths',[])
        if path not in allowed:raise PermissionError('Service endpoint not allowlisted')
        base=spec['base_url'].rstrip('/')
        parsed=urllib.parse.urlsplit(base)
        if parsed.scheme not in ('http','https') or parsed.username or parsed.password or parsed.query or parsed.fragment:
            raise ValueError('Unsafe configured service URL')
        if any(part in ('.','..') for part in path.split('/')) or not path.startswith('/') or path.startswith('//'):
            raise ValueError('Invalid service path')
        url=base+path
        headers={'Accept':'application/json,text/plain;q=0.9','User-Agent':'acp-mcp/1.0'}
        if spec.get('header_env'):
            val=os.getenv(spec['header_env'],'')
            if not val:raise RuntimeError('Configured service token unavailable')
            headers['Authorization']='Bearer '+val
        class NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self,*args,**kwargs):return None
        opener=urllib.request.build_opener(NoRedirect)
        request=urllib.request.Request(url,headers=headers,method='GET')
        try:
            with opener.open(request,timeout=min(self.cfg.command_timeout,15)) as response:
                content=response.read(self.cfg.max_tool_output+1)
                return {'service':service,'path':path,'status':response.status,
                        'content':size_limited(content,self.cfg.max_tool_output)}
        except urllib.error.HTTPError as exc:
            return {'service':service,'path':path,'status':exc.code,'error':'HTTP request failed'}

    def ssh_read_profiles(self, host: str):
        return self.ssh_read.status(host)

    def ssh_read_query(self, host: str, profile: str):
        return self.ssh_read.query(host, profile)

    def list_ssh_hosts(self):
        return {'hosts':[{'alias':k,'hostname':v['hostname'],'user':v['user'],'port':v.get('port',22)} for k,v in self.cfg.ssh_hosts.items()]}

    def list_workspace_agents(self):
        return {'agents':list(self.cfg.workspace_agents)}

    def _workspace_agent(self,alias:str):
        spec=self.cfg.workspace_agents.get(alias)
        if not spec:raise ValueError('Workspace Agent not configured')
        trigger_id=spec.get('trigger_id','')
        if not re.fullmatch(r'agtch_[A-Za-z0-9_-]{3,128}',trigger_id):
            raise ValueError('Invalid configured trigger_id')
        token=os.getenv(spec.get('token_env','WORKSPACE_AGENT_ACCESS_TOKEN'), '')
        if not token:raise RuntimeError('Workspace Agent access token not available in gateway environment')
        return trigger_id,token

    def _workspace_agent_request(self,alias:str,path:str,body:dict|None=None, idempotency_key:str|None=None):
        trigger_id,token=self._workspace_agent(alias)
        url='https://api.chatgpt.com/v1/workspace_agents/'+trigger_id+path
        headers={'Authorization':'Bearer '+token,'Content-Type':'application/json',
                 'OpenAI-Beta':'workspace_agent_runs=v1','User-Agent':'acp-mcp/1.0'}
        if idempotency_key:headers['Idempotency-Key']=idempotency_key
        payload=json.dumps(body,ensure_ascii=False).encode() if body is not None else None
        class NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self,*args,**kwargs):return None
        opener=urllib.request.build_opener(NoRedirect)
        req=urllib.request.Request(url,data=payload,headers=headers,
                                   method='POST' if payload is not None else 'GET')
        try:
            with opener.open(req,timeout=20) as res:
                data=res.read(65536)
                parsed=json.loads(data)
                return {'http_status':res.status,'result':parsed}
        except urllib.error.HTTPError as exc:
            raise RuntimeError(f'Workspace Agent API rejected request: HTTP {exc.code}') from exc

    def workspace_agent_status(self,agent:str,run_id:str):
        if not re.fullmatch(r'apirun_[A-Za-z0-9_-]{3,128}',run_id):raise ValueError('Invalid run ID')
        return self._workspace_agent_request(agent,'/runs/'+run_id)

    def list_jobs(self,limit:int=20):return {'jobs':self.store.list_jobs(limit)}

    def job_status(self,job_id:str):
        info=self.store.get_job(job_id)
        if info['state']=='RUNNING':
            pid=info.get('pid')
            try:os.kill(pid,0)
            except (ProcessLookupError,TypeError):
                info['state']='UNKNOWN_AFTER_RESTART'
            except PermissionError:pass
        return info

    def job_log(self,job_id:str,max_bytes:int=20000):
        info=self.store.get_job(job_id)
        log=Path(info['log_path'])
        if not log.is_relative_to(self.cfg.state_dir):raise PermissionError('Corrupt job log path')
        max_bytes=max(100,min(max_bytes,self.cfg.max_tool_output))
        with log.open('rb') as handle:
            handle.seek(0,2);size=handle.tell();handle.seek(max(0,size-max_bytes))
            data=handle.read(max_bytes)
        return {'job_id':job_id,'tail':size_limited(data,max_bytes),'truncated':size>max_bytes}

    def audit_recent(self,limit:int=30):return {'events':self.store.list_audit(limit)}

    def write_file(self,root:str,path:str,content:str,expected_sha256:str):
        self.store.require_grant('write',root)
        target=self.policy.path(root,path,write=True)
        if not isinstance(content,str):raise ValueError('Content must be UTF-8')
        data=content.encode('utf-8')
        if len(data)>self.cfg.max_write_bytes:raise ValueError('File exceeds write limit')
        if not re.fullmatch(r'([0-9a-f]{64})?',expected_sha256):raise ValueError('expected_sha256 must be lowercase SHA256 or empty for new file')
        if not target.parent.is_dir():raise ValueError('Parent directory does not exist')
        if target.exists():
            if not target.is_file():raise ValueError('Target is not a file')
            actual=hashlib.sha256(target.read_bytes()).hexdigest()
            if expected_sha256!=actual:raise ValueError('Content changed: expected_sha256 mismatch')
        elif expected_sha256!='':raise ValueError('File missing: expected existing SHA')
        # mkstemp already creates NEW files with a restrictive 0600 mode.
        # A redundant chmod can fail with EPERM on WSL DrvFs (/mnt/c, /mnt/d)
        # even though the file was successfully created. Preserve permissions
        # with chmod only when REPLACING an existing file.
        existing = target.exists()
        mode=(target.stat().st_mode & 0o777) if existing else 0o600
        tmp_name=None
        try:
            fd,tmp_name=tempfile.mkstemp(prefix='.acp-write-',dir=target.parent)
            with os.fdopen(fd,'wb') as handle:
                handle.write(data);handle.flush();os.fsync(handle.fileno())
            if existing:
                os.chmod(tmp_name,mode)
            os.replace(tmp_name,target)
        finally:
            if tmp_name and os.path.exists(tmp_name):os.unlink(tmp_name)
        return {'root':root,'path':path,'size':len(data),'sha256':hashlib.sha256(data).hexdigest()}

    def make_directory(self,root:str,path:str):
        self.store.require_grant('write',root)
        target=self.policy.path(root,path,write=True)
        if not target.parent.is_dir():raise ValueError('Parent directory must already exist')
        target.mkdir(mode=0o700,exist_ok=False)
        return {'created':path,'root':root}

    def _validated(self,action:str, arguments:dict):
        if action not in ACTIONS:raise ValueError('Unknown action type')
        if not isinstance(arguments,dict):raise ValueError('arguments must be an object')
        keys={
            'run_command':({'root','cwd','argv'}, {'timeout'}),
            'ssh_command':({'host','argv'}, {'timeout'}),
            'start_plan':({'root','plan'},set()),
            'run_preflight':({'root','plan'},set()),
            'cancel_job':({'job_id'},set()),
            'delete_file':({'root','path','sha256'},set()),
            'docker_action':({'container','operation'},set()),
            'workspace_agent_trigger':({'agent','input','conversation_key','idempotency_key'},set()),
        }
        required,optional=keys[action]
        if set(arguments)-required-optional or required-set(arguments):raise ValueError(f'Expected action args {sorted(required)} + {sorted(optional)}')
        for key,val in arguments.items():
            if key!='argv' and (not isinstance(val,str) if key!='timeout' else not isinstance(val,int)):
                raise ValueError(f'Invalid action parameter {key}')
        if action in ('run_command','ssh_command'):
            self.policy.safe_command(arguments['argv'])
            if 'timeout' in arguments and not 1<=arguments['timeout']<=self.cfg.command_timeout:
                raise ValueError('Invalid timeout')
        if action=='run_command':
            if not self.policy.path(arguments['root'],arguments['cwd']).is_dir():raise ValueError('Command cwd must be a directory')
        if action=='ssh_command':self.policy.safe_ssh_host(arguments['host'])
        if action in ('start_plan','run_preflight'):
            target=self.policy.path(arguments['root'],arguments['plan'])
            self.policy.ensure_file(target)
            binary=self.cfg.ai_loop_start if action=='start_plan' else self.cfg.ai_loop_preflight
            if not binary or not binary.is_file() or not os.access(binary,os.X_OK):
                raise ValueError('AI-loop executable is not configured or executable')
        if action=='cancel_job':self.store.get_job(arguments['job_id'])
        if action=='delete_file':
            target=self.policy.path(arguments['root'],arguments['path'],write=True)
            self.policy.ensure_file(target)
            if not re.fullmatch('[0-9a-f]{64}',arguments['sha256']):raise ValueError('sha256 required')
        if action=='workspace_agent_trigger':
            if not 1<=len(arguments['input'])<=16000:raise ValueError('Input must contain 1..16000 characters')
            if not re.fullmatch(r'[A-Za-z0-9_.-]{1,150}',arguments['conversation_key']):raise ValueError('Invalid conversation_key')
            if not re.fullmatch(r'[A-Za-z0-9_.:-]{8,150}',arguments['idempotency_key']):raise ValueError('Invalid idempotency_key')
            self._workspace_agent(arguments['agent'])
        if action=='docker_action':
            if arguments['operation'] not in ('start','stop','restart'):raise ValueError('Unsupported Docker action')
            if not re.fullmatch('[A-Za-z0-9][A-Za-z0-9_.-]{0,127}',arguments['container']):raise ValueError('Invalid container')
        return arguments

    def request_action(self,action:str,arguments:dict):
        self._validated(action,arguments)
        path=str(self.cfg.roots[arguments['root']]) if action=='run_command' and os.getuid()!=0 else None
        return self.store.request(action,arguments,trusted_root_path=path)

    def execute_action(self,request_id:str,action:str,arguments:dict):
        self._validated(action,arguments)
        path=str(self.cfg.roots[arguments['root']]) if action=='run_command' and os.getuid()!=0 else None
        self.store.consume(request_id,action,arguments,trusted_root_path=path)
        if action=='run_command':
            return self._subprocess(arguments['argv'],self.policy.path(arguments['root'],arguments['cwd']),arguments.get('timeout'))
        if action=='ssh_command':
            host=self.policy.safe_ssh_host(arguments['host'])
            argv=['ssh','-F','/dev/null','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes',
                  '-o','ForwardAgent=no','-o','ClearAllForwardings=yes','-o','ConnectTimeout=10',
                  '-p',str(int(host.get('port',22)))]
            if host.get('known_hosts'):argv+=['-o','UserKnownHostsFile='+str(expand(host['known_hosts']))]
            if host.get('identity_file'):argv+=['-i',str(expand(host['identity_file'])),'-o','IdentitiesOnly=yes']
            argv+=['--',f"{host['user']}@{host['hostname']}",shlex.join(arguments['argv'])]
            return self._subprocess(argv,timeout=arguments.get('timeout'))
        if action in ('start_plan','run_preflight'):
            binary=self.cfg.ai_loop_start if action=='start_plan' else self.cfg.ai_loop_preflight
            plan=self.policy.path(arguments['root'],arguments['plan'])
            if action=='run_preflight':
                return self._subprocess([str(binary),str(plan)],cwd=plan.parent,timeout=self.cfg.command_timeout)
            return self._start_job([str(binary),str(plan)],plan.parent,'ai_loop')
        if action=='cancel_job':return self._cancel_job(arguments['job_id'])
        if action=='delete_file':
            target=self.policy.path(arguments['root'],arguments['path'],write=True)
            self.policy.ensure_file(target)
            actual=hashlib.sha256(target.read_bytes()).hexdigest()
            if actual!=arguments['sha256']:raise ValueError('File changed; deletion refused')
            target.unlink()
            return {'deleted':arguments['path'],'root':arguments['root']}
        if action=='workspace_agent_trigger':
            return self._workspace_agent_request(arguments['agent'],'/trigger',
                {'input':arguments['input'],'conversation_key':arguments['conversation_key']},
                idempotency_key=arguments['idempotency_key'])
        if action=='docker_action':
            return self._subprocess(['docker',arguments['operation'],arguments['container']],timeout=60)
        raise ValueError('Unsupported action')

    def _start_job(self,argv:list[str],cwd:Path,kind:str):
        jobid='job_'+secrets.token_hex(8)
        logs=self.cfg.state_dir/'logs';logs.mkdir(mode=0o700,exist_ok=True)
        logfile=logs/(jobid+'.log')
        self.store.create_job(jobid,kind,argv,cwd,logfile)
        env={'PATH':os.getenv('PATH','/usr/local/bin:/usr/bin:/bin'),'HOME':str(Path.home()),'LANG':'C.UTF-8'}
        # The dedicated agent may need its own credentials; launch the gateway as a
        # purpose-built user with only the credentials that agent is allowed to use.
        for key in (*self.cfg.agent_env_allowlist, 'XDG_CONFIG_HOME','XDG_DATA_HOME'):
            if key in os.environ:env[key]=os.environ[key]
        try:
            with logfile.open('wb') as log:
                proc=subprocess.Popen(argv,cwd=cwd,env=env,stdin=subprocess.DEVNULL,
                         stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
        except Exception as exc:
            self.store.change_job(jobid,'FAILED',error=type(exc).__name__,finished_at=time.time())
            raise
        with self._lock:self._jobs[jobid]=proc
        self.store.change_job(jobid,'RUNNING',pid=proc.pid,started_at=time.time())
        def monitor():
            rc=proc.wait()
            self.store.change_job(jobid,'COMPLETED' if rc==0 else 'FAILED',return_code=rc,finished_at=time.time())
            with self._lock:self._jobs.pop(jobid,None)
        threading.Thread(target=monitor,daemon=True).start()
        return {'job_id':jobid,'state':'RUNNING','pid':proc.pid,'query_with':'job_status / job_log'}

    def _cancel_job(self,jobid:str):
        with self._lock:proc=self._jobs.get(jobid)
        if not proc or proc.poll() is not None:
            raise ValueError('Job not active in this process; no unsafe PID reuse cancellation')
        os.killpg(proc.pid,signal.SIGTERM)
        return {'job_id':jobid,'state':'CANCEL_REQUESTED'}

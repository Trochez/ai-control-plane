"""CLI for locally granted permissions. No MCP tool can approve a request."""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from .config import load
from .server import Protocol,serve_stdio,serve_http
from .tools import Gateway


def _tty_confirm(prompt:str):
    if not sys.stdin.isatty():
        raise PermissionError('Approvals and grants require an INTERACTIVE terminal, not an MCP subprocess')
    typed=input(prompt)
    if typed!='AUTHORIZE':raise PermissionError('User did not type AUTHORIZE')


def main():
    p=argparse.ArgumentParser(prog='acp-mcp',description='Local MCP infrastructure gateway')
    p.add_argument('--config',default=None,help='Path to config TOML; default ACP_CONFIG')
    sub=p.add_subparsers(dest='command',required=True)
    serve=sub.add_parser('serve');serve.add_argument('transport',choices=['stdio','http'])
    sub.add_parser('doctor')
    sub.add_parser('selfcheck')
    admin=sub.add_parser('admin');ad=admin.add_subparsers(dest='admin_action',required=True)
    ad.add_parser('pending')
    approve=ad.add_parser('approve');approve.add_argument('id')
    grant=ad.add_parser('grant');grant.add_argument('scope',choices=['write','research-run','research-download']);grant.add_argument('--root',required=True);grant.add_argument('--minutes',type=int,default=30)
    trust=ad.add_parser('trust-commands')
    trust.add_argument('--root',nargs='+',required=True)
    trust.add_argument('--minutes',type=int,default=43200)
    ad.add_parser('command-trust-status')
    ad.add_parser('revoke-command-trust')
    ad.add_parser('revoke-grants')
    sg=ad.add_parser('ssh-read-grant');sg.add_argument('--host',required=True);sg.add_argument('--profile',action='append',required=True);sg.add_argument('--minutes',type=int,default=10080)
    ss=ad.add_parser('ssh-read-status');ss.add_argument('--host',required=True)
    sr=ad.add_parser('ssh-read-revoke');sr.add_argument('--host',required=True)
    args=p.parse_args()
    try:
        cfg=load(args.config)
        gateway=Gateway(cfg)
        if args.command=='serve':
            import logging
            logging.basicConfig(level=logging.INFO,stream=sys.stderr,format='%(levelname)s %(message)s')
            protocol=Protocol(gateway)
            if args.transport=='stdio':serve_stdio(protocol)
            else:serve_http(protocol)
        elif args.command=='doctor':
            print(json.dumps({'config':str(cfg.path),'state_dir':str(cfg.state_dir),
                'roots':{k:str(v) for k,v in cfg.roots.items()},
                'integrations':{x:bool(shutil.which(x)) for x in ['git','ssh','docker','ps','tunnel-client']},
                'ai_loop_start':str(cfg.ai_loop_start) if cfg.ai_loop_start else None,
                'configured_ssh_hosts':list(cfg.ssh_hosts),
                'http_auth':bool(cfg.http_bearer_token),
                'http_unauth_loopback':cfg.allow_unauthenticated_loopback},indent=2))
        elif args.command=='selfcheck':
            pro=Protocol(gateway)
            for idx, req in enumerate([{'method':'initialize','params':{'protocolVersion':'2025-11-25'}},
                    {'method':'tools/list','params':{}},
                    {'method':'tools/call','params':{'name':'list_roots','arguments':{}}}],start=1):
                result=pro.handle({'jsonrpc':'2.0','id':idx,**req})
                assert result and 'result' in result and not result['result'].get('isError')
            print('SELF_CHECK=PASS MCP initialize/tools/list/tools/call')
        elif args.command=='admin':
            store=gateway.store
            if args.admin_action=='pending':
                print(json.dumps(store.pending(),indent=2,ensure_ascii=False))
            elif args.admin_action=='approve':
                req=store.get_request(args.id)
                if req is None:raise ValueError('Request not found')
                print('Action:',req['kind'],'\nRequest:',req['id'],'\nExpires:',req['expires_at'])
                print('Exact arguments:\n',json.dumps(json.loads(req['arguments']),indent=2,ensure_ascii=False))
                print('Fingerprint:',req['digest'][:16])
                _tty_confirm('Type AUTHORIZE to approve this EXACT single-use action: ')
                store.approve(args.id)
                print('APPROVED:',args.id)
            elif args.admin_action=='grant':
                if args.root not in cfg.roots:raise ValueError('Unknown root alias')
                limit=43200 if args.scope in ('research-run','research-download') else 480
                if not 1<=args.minutes<=limit:raise ValueError(f'minutes must be 1..{limit}')
                print(f'Grant {args.scope}: root={args.root} path={cfg.roots[args.root]} duration={args.minutes} minutes')
                _tty_confirm('Type AUTHORIZE to grant this time-limited scope: ')
                gid=store.grant(args.scope,args.root,args.minutes*60)
                print('GRANT:',gid)
            elif args.admin_action=='trust-commands':
                if os.getuid()==0: raise PermissionError('Command trust is forbidden for root gateway')
                if any(r not in cfg.roots for r in args.root): raise ValueError('Unknown root alias')
                if not 1<=args.minutes<=43200: raise ValueError('minutes must be 1..43200')
                roots={r:str(cfg.roots[r]) for r in args.root}
                print('WARNING: arbitrary code execution with ALL gateway-user permissions. CWD is NOT a sandbox.')
                print('Commands can read/change files outside these roots, access user credentials, network and launch persistent processes.')
                print('Separate action approvals are not a security boundary against arbitrary code. Revocation cannot stop detached processes.')
                print(json.dumps({'roots':roots,'minutes':args.minutes},indent=2))
                if not sys.stdin.isatty(): raise PermissionError('Interactive local terminal required')
                if input('Type TRUST_ARBITRARY_COMMANDS to accept these risks: ')!='TRUST_ARBITRARY_COMMANDS':
                    raise PermissionError('Trust not authorized')
                print(json.dumps(store.trust_commands(roots,args.minutes*60),indent=2))
            elif args.admin_action=='command-trust-status':
                print(json.dumps(store.command_trust_status({r:str(p) for r,p in cfg.roots.items()}),indent=2))
            elif args.admin_action=='revoke-command-trust':
                _tty_confirm('Type AUTHORIZE to revoke persistent command trust: ')
                print('REVOKED:',store.revoke_command_trust())
            elif args.admin_action=='ssh-read-status':
                print(json.dumps(gateway.ssh_read.status(args.host),indent=2))
            elif args.admin_action=='ssh-read-grant':
                from .ssh_read import MAX_MINUTES
                catalog=gateway.ssh_read.catalog(args.host)
                if not 1<=args.minutes<=MAX_MINUTES or any(x not in catalog for x in args.profile):
                    raise ValueError('Invalid profile or duration')
                print(json.dumps({'host':args.host,'minutes':args.minutes,'commands':{x:catalog[x][-1] for x in args.profile}},indent=2))
                _tty_confirm('Type AUTHORIZE to permit repeated fixed read-only SSH queries until expiry: ')
                print(json.dumps(gateway.ssh_read.activate(args.host,args.profile,args.minutes),indent=2))
            elif args.admin_action=='ssh-read-revoke':
                print('REVOKED:',gateway.ssh_read.revoke(args.host))
            elif args.admin_action=='revoke-grants':
                _tty_confirm('Type AUTHORIZE to revoke all gateway grants: ')
                print('REVOKED:',store.revoke_grants())
    except (RuntimeError,ValueError,PermissionError) as exc:
        print(f'ERROR: {exc}',file=sys.stderr);return 2
    return 0

if __name__=='__main__':raise SystemExit(main())

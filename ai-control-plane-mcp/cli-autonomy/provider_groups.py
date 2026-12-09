"""Operator-declared shared concurrency budgets, not inferred provider quotas.

All checks and adapter changes occur in the same BEGIN IMMEDIATE transaction
as the queue claim. An unresolved interrupted job retains its slot. Models and
actual upstream account quotas are unknown unless separately qualified.
"""
import re

def parse(c):
    raw=c.get("provider_groups",{})
    if not isinstance(raw,dict):raise ValueError("provider_groups must be an object")
    groups={};assigned=set()
    for name,v in raw.items():
        if not isinstance(name,str) or not re.fullmatch(r"[A-Za-z0-9_.-]{1,64}",name) or not isinstance(v,dict) or set(v)!={"limit","adapters"}:raise ValueError("Invalid provider group")
        limit,adapters=v["limit"],v["adapters"]
        if type(limit) is not int or not 1<=limit<=10000 or not isinstance(adapters,list) or not adapters:raise ValueError("Invalid provider group limit or adapters")
        if any(not isinstance(a,str) or a not in c["adapters"] or a in assigned for a in adapters) or len(set(adapters))!=len(adapters):raise ValueError("Unknown or multiply assigned adapter")
        groups[name]=(limit,tuple(sorted(adapters)));assigned.update(adapters)
    return groups

def counts(d,adapters,exclude=None):
    placeholders=",".join("?" for _ in adapters)
    return d.execute("SELECT count(*) FROM jobs WHERE adapter IN ("+placeholders+") AND (? IS NULL OR id!=?) AND (status='RUNNING' OR (status IN ('INTERRUPTED','TIMED_OUT') AND id NOT IN (SELECT job FROM recovery)))",(*adapters,exclude,exclude)).fetchone()[0]

def eligible(d,groups,adapter,exclude=None):
    for limit,adapters in groups.values():
        if adapter in adapters:return counts(d,adapters,exclude)<limit
    return True

def snapshot(d,groups,configured):
    known={a for _,members in groups.values() for a in members}
    return {"groups":[{"name":k,"limit":limit,"adapters":list(members),"occupied":counts(d,members)} for k,(limit,members) in sorted(groups.items())],
            "unclassified_adapters":sorted(set(configured)-known),"basis":"operator_declared_concurrency_not_upstream_quota"}

"""Harness 3.0 - local Claude Code & Codex installer. Python 3.8+."""
import argparse
import hashlib
import os
from pathlib import Path
import stat
import tempfile

OLD = 'd66fb32ab95649a0557d8a3a9a4c7c50d089fd226a5f4f2a83dbbd0d88df2218'
START = b'<!-- harness:partnership:begin -->'
END = b'<!-- harness:partnership:end -->'
HOME = Path.home()
SOURCE = Path(__file__).resolve().parent / 'harness' / 'SKILL.md'

def normalize(data):
    return data.replace(b'\r\n', b'\n')

def directory(key, default):
    raw = os.environ.get(key)
    path = Path(raw).expanduser() if raw else HOME / default
    if not path.is_absolute():
        raise ValueError('Expected absolute path for ' + key)
    return path

def read(path):
    if path.is_symlink():
        raise ValueError(f'Link protected: {path}')
    if not path.exists():
        return None
    if not path.is_file() or path.stat().st_nlink > 1:
        raise ValueError(f'Non-regular or shared file protected: {path}')
    return path.read_bytes()

def merge(data, block, path):
    original = data or b''
    text = original.decode('utf-8-sig')
    if '\x00' in text:
        raise ValueError(f'Expected UTF-8 Markdown: {path}')
    lf = normalize(original)
    if START in lf or END in lf:
        if lf.count(START) == lf.count(END) == 1 and block in lf:
            return original
        raise ValueError(f'Edited or incomplete Harness section protected: {path}')
    nl = b'\r\n' if b'\r\n' in original else b'\n'
    gap = b'' if not original or lf.endswith(b'\n\n') else (nl if lf.endswith(b'\n') else nl*2)
    return original + gap + block.replace(b'\n', nl) + nl

def replace(path, data, expected):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
    try:
        tmp.write_bytes(data)
        if read(path) != expected:
            raise ValueError(f'Concurrent edit: {path}')
        if expected is None:
            os.link(tmp, path)
        else:
            tmp.chmod(stat.S_IMODE(path.stat().st_mode))
            os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)

import json,sys,shlex,time
BASE=HOME/'.harness'
TOOL=BASE/'v3.py'
MARK='<!-- harness:project-v3 -->'
RULE="""<!-- harness:project-v3 -->
## 日常开发与复盘
每次开发先确定可观察的成功条件，检查调用方，修错尽量先复现，结束前跑相关验证。即使没有显式调用 Skill 或 Hook，也要在完成前简短自查。普通问答、只读任务不改文件。
遇到用户纠错、错误前提、连续失败、漏测、CI 与本地差异或重复手工操作时，找出根因和漏检原因。两次失败共享同一前提就先做能证伪的实验。对有跨任务价值的已证实教训，主动查重，在 {book} 合并同类记录，写明现象、原因、漏检点、改进和验证证据。保护已有记录，不记录敏感数据或虚构经验。
在任务授权内优先补一项直接有效的防护并实测，优先用设计消除错误，其次用测试或脚本发现，重复流程再考虑项目 Skill。已自动化的提醒可精简。没有新经验就安静结束，不写流水账。重大架构、权限、发布流程、全局配置变更只提出建议。报告实际验证和仍有的风险。
<!-- /harness:project-v3 -->"""
REASON="""执行一次本轮收尾自查，遵守原任务范围，不扩大授权。若只读、等待用户决定或已复盘，直接结束。只检查你自己的改动。按项目日常复盘规则核对失败、用户纠正、漏测和重复工作。仅有经证实且可复用的经验才查重更新项目 LESSONS.md，优先落实一项相关低风险防护并验证。没有实质发现无需写记录。简短报告新增结果，不要重复原答复。"""
def unique(pairs):
    d={}
    for k,v in pairs:
        if k in d: raise ValueError('Duplicate JSON key: '+k)
        d[k]=v
    return d

def insert_json(text,keys,item):
    # Insert into the deepest existing object/array without reserializing old values.
    decoder=json.JSONDecoder()
    def ws(i):
        while text[i].isspace():i+=1
        return i
    i=ws(0)
    for depth,wanted in enumerate(keys):
        if text[i]!='{':raise ValueError('Expected JSON object')
        j=ws(i+1)
        while text[j]!='}':
            keyname,j=decoder.raw_decode(text,j)
            j=ws(ws(j)+1)
            if keyname==wanted:
                i=j
                break
            _,j=decoder.raw_decode(text,j)
            j=ws(j)
            if text[j]==',':j=ws(j+1)
        else:
            for name in reversed(keys[depth+1:]): item={name:item}
            fragment=json.dumps(wanted)+': '+json.dumps(item)
            return text[:j]+(', ' if text[:j].rstrip()[-1]!='{' else '')+fragment+text[j:]
    _,j=decoder.raw_decode(text,i)
    j-=1
    fragment=(', ' if text[i+1:j].strip() else '')+json.dumps(item[0])
    return text[:j]+fragment+text[j:]

def hooks(old,path):
    cfg=json.loads(old.decode('utf-8-sig'),object_pairs_hook=unique) if old and old.strip() else {}
    if not isinstance(cfg,dict) or not isinstance(cfg.setdefault('hooks',{}),dict):
        raise ValueError('Unsupported hooks in '+str(path))
    if cfg.get('disableAllHooks'): print('WARNING hooks disabled:',path)
    cmd='py -3 -I "'+str(TOOL)+'" hook' if os.name=='nt' else 'python3 -I '+shlex.quote(str(TOOL))+' hook'
    changed=False
    text=old.decode('utf-8-sig') if old and old.strip() else '{}'
    for event in ('UserPromptSubmit','Stop'):
        groups=cfg['hooks'].setdefault(event,[])
        if not isinstance(groups,list): raise ValueError('Invalid hook list')
        owned=[h for g in groups for h in g['hooks'] if '.harness' in str(h.get('command','')) and 'v3.py' in h['command']]
        if owned:
            if len(owned)!=1 or owned[0].get('command')!=cmd: raise ValueError('Edited hook protected: '+str(path))
            continue
        groups.append({'hooks':[{'type':'command','command':cmd,'timeout':10}]})
        text=insert_json(text,['hooks',event],[groups[-1]])
        changed=True
    if not changed:return old
    if json.loads(text,object_pairs_hook=unique)!=cfg: raise ValueError('Merge failed: '+str(path))
    return (b'\xef\xbb\xbf' if old and old.startswith(b'\xef\xbb\xbf') else b'')+text.encode()

def key(s):
    return hashlib.sha256(str(s).encode('utf8','surrogatepass')).hexdigest()

def registry(root):
    return BASE/'projects'/key(root)

def init(root):
    if root in (HOME,Path(root.anchor)): raise ValueError('Choose a project directory')
    candidates=['LESSONS.md','docs/LESSONS.md']
    existing=[name for name in candidates if (root/name).exists()]
    if registry(root).exists():
        book=read(registry(root)).decode()
        if book not in candidates: raise ValueError('Unexpected project registry')
    elif len(existing)>1: raise ValueError('Two lesson logs. Resolve the canonical location first.')
    else: book=next(iter(existing),'docs/LESSONS.md')
    if (root/book).resolve().parent not in (root,root/'docs'): raise ValueError('External docs path')
    override=root/'AGENTS.override.md'
    primary=override if (read(override) or b'').decode('utf-8-sig').strip() else root/'AGENTS.md'
    claude=root/'CLAUDE.md'
    rule=RULE.format(book=book)
    changes=[]
    for i,path in enumerate([primary,claude,root/book,registry(root)]):
        old=read(path)
        if i<2:
            s=(old or b'').decode('utf-8-sig')
            nl='\r\n' if '\r\n' in s else '\n'
            addition=rule
            if i==1 and primary.name=='AGENTS.md':
                if '@AGENTS.md' in s.splitlines() or '@./AGENTS.md' in s.splitlines():continue
                if old is None and 'CLAUDE.md' not in (read(primary) or b'').decode('utf-8-sig'):
                    addition='@AGENTS.md'
            if MARK in s or '<!-- /harness:project-v3 -->' in s:
                if rule in s.replace('\r\n','\n'):continue
                raise ValueError('Modified project instructions protected: '+str(path))
            new=(old or b'')+((nl*2 if s else '')+addition.replace('\n',nl)+nl).encode()
        elif i==2: new=old if old is not None else '# 工程复盘\n'.encode()
        else:new=book.encode()
        if new!=old:changes.append((i,path,old,new))
    commit(changes)
    print('Project registered:',root,'Log:',book)

SKIP={'.git','.hg','.svn','node_modules','.venv','venv','__pycache__','.cache','target','build','dist','.gradle','.next','.idea','coverage','.pytest_cache','.dart_tool','Pods','DerivedData','vendor'}
def snapshot(root):
    end=time.monotonic()+2
    h=hashlib.sha256()
    count=0
    for base,dirs,files in os.walk(root):
        dirs[:]=sorted(d for d in dirs if d not in SKIP)
        for name in sorted(files):
            if name.endswith(('.log','.tmp','.pyc','.swp')):continue
            count+=1
            if count>40000 or time.monotonic()>end:return 'large'
            p=Path(base)/name
            try: st=p.lstat()
            except OSError:continue
            h.update(os.fsencode(p)+str((st.st_size,st.st_mtime_ns)).encode())
    return h.hexdigest()

def hook():
    event=json.load(sys.stdin)
    kind=event.get('hook_event_name')
    if kind not in ('UserPromptSubmit','Stop') or event.get('stop_hook_active') or event.get('agent_id'):return
    cwd=Path(event['cwd']).resolve()
    for root in (cwd,*cwd.parents):
        if registry(root).is_file():break
        if (root/'.git').exists():return
    else:return
    folder=BASE/'state'/key(root)
    folder.mkdir(parents=True,mode=0o700,exist_ok=True)
    ticket=folder/key(event.get('session_id') or cwd)
    if kind=='UserPromptSubmit':
        if str(event.get('prompt','')).startswith(REASON):return
        ticket.write_text(snapshot(root),encoding='ascii')
        return
    if not ticket.exists():return
    before=ticket.read_text(encoding='ascii')
    ticket.unlink()
    if before=='large':
        import re
        if not re.search(r'修复|修改|新增|实现|失败|测试|changed|fixed|implemented|tests?|failed|updated',event.get('last_assistant_message') or '',re.I):return
    elif snapshot(root)==before:return
    counter=folder/'count'
    n=int(counter.read_text())+1 if counter.exists() else 1
    counter.write_text(str(n))
    reason=REASON
    if n%10==0:reason+=' 本次额外抽查近期经验和变更，找重复根因、过时指令和慢检查。仅在授权范围内处理，其他改进只建议。'
    print(json.dumps({'decision':'block','reason':reason}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--check', action='store_true', help='verify only, exit 1 if pending')
    mode.add_argument('--dry-run', action='store_true', help='preview paths without writing')
    args = parser.parse_args()
    source = normalize(SOURCE.read_bytes())
    if source.count(START) != 1 or source.count(END) != 1 or source.index(END) < source.index(START):
        raise ValueError('Invalid packaged partnership section')
    block = source[source.index(START):source.index(END)+len(END)]
    claude = directory('CLAUDE_CONFIG_DIR', '.claude')
    codex = directory('CODEX_HOME', '.codex')
    override = codex / 'AGENTS.override.md'
    active = (read(override) or b'').decode('utf-8-sig').strip()
    targets = [claude/'CLAUDE.md', override if active else codex/'AGENTS.md',
               claude/'skills'/'harness'/'SKILL.md', HOME/'.agents'/'skills'/'harness'/'SKILL.md']
    changes = []
    for i,path in enumerate(targets):
        if i >= 2 and path.parent.is_symlink():
            raise ValueError(f'Skill link protected: {path.parent}')
        old = read(path)
        if i < 2:
            new = merge(old, block, path)
        elif old is None:
            new = source
        elif normalize(old) == source:
            new = old
        elif hashlib.sha256(old).hexdigest() in (OLD,'15485d7e6e5229d4527b6b3d21525655bdd0a6d269ed25e714dc08f7c473f3e1'):
            new = source
        else:
            raise ValueError(f'Custom skill protected: {path}')
        action = 'OK' if old == new else 'CREATE' if old is None else 'APPEND' if i < 2 else 'UPGRADE'
        print(action, path)
        if old != new:
            changes.append((i,path,old,new))
    for i,path in enumerate([TOOL,claude/'settings.json',codex/'hooks.json'],4):
        old=read(path)
        if i==4:
            new=Path(__file__).read_bytes()
            if old is not None and old!=new: raise ValueError('Existing helper protected: '+str(path))
        else:new=hooks(old,path)
        print('OK' if old==new else 'MERGE' if old else 'CREATE',path)
        if old!=new:changes.append((i,path,old,new))
    if args.check:
        return int(bool(changes))
    if not changes or args.dry_run:
        return 0
    commit(changes)
    print("Installed. Review hooks and start new sessions.")

def commit(changes):
    if any(old is not None for _,_,old,_ in changes):
        root = HOME/'.harness'/'backups'
        root.mkdir(mode=0o700, parents=True, exist_ok=True)
        backup = Path(tempfile.mkdtemp(prefix='v3-', dir=root))
        print('Backup:',backup)
        for i,path,old,_ in changes:
            if old is not None:
                (backup/(str(i)+'-'+path.name)).write_bytes(old)
        (backup/'paths.txt').write_text(''.join(f'{i} {path}\n' for i,path,old,_ in changes if old is not None),encoding='utf8')
    done = []
    try:
        for _,path,old,new in changes:
            replace(path,new,old)
            done.append((path,old,new))
        for path,_,new in done:
            if read(path) != new:
                raise ValueError(f'Verification failed: {path}')
    except BaseException:
        for path,old,new in reversed(done):
            try:
                if old is None and read(path) == new:
                    path.unlink()
                elif old is not None:
                    replace(path,old,new)
            except (OSError,ValueError) as error:
                print('Check backup manually:',error)
        raise

    return 0

if __name__ == '__main__':
    try:
        if sys.argv[1:]==['hook']:
            try:hook()
            except Exception as exc:print('Harness review skipped:',type(exc).__name__,file=sys.stderr)
        elif sys.argv[1:]==['init']:init(Path.cwd().resolve())
        else:raise SystemExit(main())
    except (ValueError,OSError) as error:
        raise SystemExit(str(error))

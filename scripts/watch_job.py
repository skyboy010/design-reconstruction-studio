"""Finite, read-only observer for local design_studio batches. No server."""
import argparse
import base64
import datetime
import hashlib
import html
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import time


# Copy this single function into the reviewed Blender batch, not the observer.
def studio_stage(directory, percent, label, image=None):
    import datetime, json
    from pathlib import Path
    dst = Path(directory) / '_stages.jsonl'
    if dst.is_symlink() or not 0 <= percent <= 99:
        raise ValueError('invalid progress')
    event = dict(at=datetime.datetime.now().isoformat(timespec='seconds'), percent=percent, label=label, image=image)
    with dst.open('a', encoding='utf-8') as f:
        f.write(json.dumps(event, ensure_ascii=False) + '\n')


FORMATS = {
    'blender': (('py',), '.blend', ('blender.log',)),
    'max': (('ms',), '.max', ('_console.log',)),
    'sketchup': (('json', 'rb'), '.skp', ()),
    'ae': (('jsx',), '.aep', ('ae_error.txt', 'afterfx.log')),
    'autocad': (('json',), '.dwg', ('reopen.log', 'draw.log')),
}
JOB = re.compile(r'[0-9]{8}-[0-9]{6}-[a-f0-9]{8}')
SHA = re.compile(r'[a-f0-9]{64}')
MIB = 1024 * 1024
STATES = dict(waiting='等待本次提交', running='作业已关联 · 等待回执', success='批处理通过 · 待验收',
              failed='批处理失败', cancelled='作业已取消', stopped='已停止观察', unknown='状态未知')
ESC = html.escape


def plain(path):
    return not path.is_symlink() and not path.is_junction() and path.resolve() == path


def local(path):
    if str(path).startswith(('\\\\', '//')) or path.drive.startswith('\\\\'):
        raise ValueError('只接受本地目录')
    path = Path(os.path.abspath(path))
    if not plain(path):
        raise ValueError('不接受目录链接或联接')
    return path


def file_in(folder, name):
    if not isinstance(name, str) or not re.fullmatch(r'[\w.-][\w .()-]{0,190}', name):
        return None
    path = folder / name
    if name not in ('.', '..') and not path.is_reserved() and plain(path) and path.is_file():
        return path
    return None


def data(folder, name, limit, tail=False):
    path = file_in(folder, name)
    if not path:
        return b''
    with path.open('rb') as f:
        if tail:
            f.seek(max(0, os.fstat(f.fileno()).st_size - limit))
        buf = f.read(limit + 1)
        return buf if len(buf) <= limit else b''


def digest(folder, host):
    found = [data(folder, 'input.' + ext, 2 * MIB) for ext in FORMATS[host][0]]
    found = [buf for buf in found if buf]
    return hashlib.sha256(found[0]).hexdigest() if len(found) == 1 else None


def job_names(folder):
    if not plain(folder):
        raise ValueError('宿主目录不可为链接')
    if not folder.exists():
        return set()
    return {p.name for p in folder.iterdir() if JOB.fullmatch(p.name) and plain(p) and p.is_dir()}


def match(folder, host, before, expected):
    candidates = [n for n in job_names(folder) - before if digest(folder / n, host) == expected]
    if len(candidates) > 1:
        raise ValueError('多份新输入摘要相同，拒绝自动关联。请指定 --job。')
    return candidates[0] if candidates else None


def stages(job):
    events = []
    for line in data(job, '_stages.jsonl', 64 * 1024, tail=True).splitlines():
        try:
            e = json.loads(line)
        except (ValueError, RecursionError):
            continue
        if not isinstance(e, dict) or type(e.get('percent')) is not int or not 0 <= e['percent'] <= 99:
            continue
        if not isinstance(e.get('label'), str) or not isinstance(e.get('at'), str):
            continue
        if not events or events[-1]['percent'] <= e['percent']:
            events.append(dict(at=e['at'][:19], percent=e['percent'], label=e['label'][:100], image=e.get('image')))
    return events[-24:]


def image_data(job, name):
    # Never hand paths, SVG or external resources to the browser.
    if not isinstance(name, str) or not name.lower().endswith(('.png', '.jpg', '.jpeg')):
        return None
    raw = data(job, name, 2 * MIB)
    if (raw.startswith(b'\x89PNG\r\n\x1a\n') and raw[12:16] == b'IHDR'
            and raw.endswith(b'IEND\xaeB\x60\x82') and
            all(0 < int.from_bytes(raw[i:i+4], 'big') <= 8192 for i in (16, 20))):
        mime = 'png'
    elif raw.startswith(b'\xff\xd8\xff') and raw.endswith(b'\xff\xd9'):
        mime = 'jpeg'
    else:
        return None
    return 'data:image/' + mime + ';base64,' + base64.b64encode(raw).decode('ascii')


def log_tail(job, host):
    lines = []
    for name in (*FORMATS[host][2], 'runner.log'):
        buf = data(job, name, 4096, tail=True)
        for line in buf.decode('utf-8', 'replace').splitlines()[-5:]:
            if line.strip():
                lines.append(name + '  ' + line.strip()[:180])
    return '\n'.join(lines[-6:])


def receipt(job, host, expected):
    rec_file = job / 'receipt.json'
    if not rec_file.exists():
        return 'running', '以阶段记录为准；未收到最终回执。'
    try:
        r = json.loads(data(job, 'receipt.json', 65536))
    except (ValueError, RecursionError):
        return 'unknown', '回执未写完、过大或格式错误。'
    if (not isinstance(r, dict) or r.get('host') != host or r.get('job') != job.name
            or r.get('sha256') != expected or not isinstance(r.get('directory'), str)
            or Path(r['directory']) != job):
        return 'unknown', '回执与目录、输入或作业标识不符。'
    if r.get('ok') is False:
        if r.get('cancelled') is True or r.get('status') in ('cancelled', 'canceled'):
            return 'cancelled', '回执明确标记取消。'
        return 'failed', str(r.get('error') or '请核查本次作业日志。')[:320]
    if r.get('ok') is True and isinstance(r.get('native'), list):
        for name in r['native']:
            path = file_in(job, name)
            if path and path.suffix.lower() == FORMATS[host][1] and path.stat().st_size > 128:
                return 'success', '回执与原生文件一致：' + name + '。尚需检查可重开性和画面。'
    return 'unknown', '未确认有效的原生工程或回执状态。'


STYLE = """
:root{color-scheme:dark;--ink:#e7edf3;--dim:#99aab9;--edge:#293845;--accent:#6bddb1}
*{box-sizing:border-box}body{margin:0;background:#10171e;color:var(--ink);font:15px/1.6 "Segoe UI","Microsoft YaHei",sans-serif}
main{max-width:1080px;margin:auto;padding:4vw 4vw 24px}header,footer,.row,li{display:flex;align-items:center;justify-content:space-between;gap:16px}
header,footer,time,.muted,p{color:var(--dim)}header{letter-spacing:.09em;font-size:13px}h1{font-size:clamp(23px,3vw,34px);font-weight:600}
strong{font-size:26px;color:var(--accent)}.track{background:var(--edge);height:6px;border-radius:4px;overflow:hidden}
.track div{background:var(--accent);height:100%}section{margin:24px 0;border-top:1px solid var(--edge)}h2{font-weight:500;font-size:17px}
.gallery{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(210px,100%),1fr));gap:14px}
figure{margin:0}img{width:100%;max-height:53vh;object-fit:contain;background:#0a1016;border-radius:6px}figcaption{font-size:14px}
ol{padding:0}li{border-bottom:1px solid var(--edge);padding:8px 0}li span{flex:1}time,code,pre,footer{font:13px/1.7 Consolas,monospace}
pre{background:#0b1117;padding:16px;white-space:pre-wrap;border-radius:6px}body{overflow-wrap:anywhere}
.failed,.cancelled{--accent:#f39282}.unknown,.stopped{--accent:#ecbd6e}footer{flex-wrap:wrap}
"""


def page(host, ident, state, note, live, events=(), images=(), log=''):
    pct = 100 if state == 'success' else events[-1]['percent'] if events else None
    share = str(pct) + '%' if pct is not None else '—'
    refresh = '<meta http-equiv="refresh" content="2">' if live else ''
    gallery = ''.join(f'<figure><img src="{url}" alt="阶段图"><figcaption>{ESC(title)}</figcaption></figure>'
                      for title, url in images)
    history = ''.join(f'<li><time>{ESC(e["at"][-8:])}</time><span>{ESC(e["label"])}</span>'
                      f'<code>{e["percent"]}%</code></li>' for e in reversed(events))
    now = datetime.datetime.now().isoformat(sep=' ', timespec='seconds')
    return f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
{refresh}<title>{STATES[state]} · {host}</title><style>{STYLE}</style></head>
<body class="{state}"><main><header>DESIGN STUDIO　/　{host.upper()}<code>{ident or '尚未分配作业号'}</code></header>
<div class="row"><h1>{STATES[state]}</h1><strong>{share}</strong></div>
<div class="track"><div style="width:{pct or 0}%"></div></div><p>{ESC(note)}</p>
<section><h2>阶段预览</h2><div class="gallery">{gallery or '<p>暂无完整阶段图。此处不显示桌面或正在编辑的工程。</p>'}</div></section>
<section><h2>进度记录</h2><ol>{history or '<p>未收到阶段记录，不估算百分比。</p>'}</ol></section>
<section><h2>本机日志 · 最近片段</h2><pre>{ESC(log or '暂无日志')}</pre></section>
<footer><span>{'每 2 秒刷新 · 时间停滞超过半分钟请复核作业' if live else '观察已结束 · 静态快照'}</span><time>{now}</time></footer>
</main></body></html>"""


def publish(out, content):
    if not plain(out):
        raise ValueError('拒绝链接输出目录')
    with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=out, delete=False) as f:
        f.write(content)
    try:
        os.replace(f.name, out / 'index.html')
    finally:
        Path(f.name).unlink(missing_ok=True)


def emit(**info):
    print(json.dumps(info, ensure_ascii=False), flush=True)


def run(args):
    work, out = local(args.work), local(args.out)
    if not work.is_dir() or any(out.is_relative_to(work / h) for h in FORMATS):
        raise ValueError('需要已有的 work 根目录；看板不得写入任一宿主目录')
    host, ident, expected = args.host, args.job, args.sha256
    folder = work / host
    before = job_names(folder) if expected else set()
    out.mkdir(exist_ok=False)
    entry = str(out / 'index.html')
    publish(out, page(host, ident, 'waiting', '等待关联本次作业，不读取其他作业的进度。', True))
    emit(ready=entry)
    deadline = time.monotonic() + args.timeout
    events, images, log = [], [], ''
    previous, heartbeat = None, 0
    while True:
        state, note, live = 'waiting', '等待匹配的作业输入。', True
        try:
            if not plain(folder):
                raise ValueError('宿主目录发生变化。')
            if not ident:
                ident = match(folder, host, before, expected)
            if ident:
                job = folder / ident
                if not plain(job):
                    raise ValueError('拒绝关联作业目录链接。')
                actual = digest(job, host)
                if actual:
                    expected = expected or actual
                    if expected != actual:
                        raise ValueError('已关联作业的输入发生变化。')
                    events = stages(job)
                    log = log_tail(job, host)
                    state, note = receipt(job, host, expected)
                    live = state == 'running'
                    # The adapter writes receipt.json directly, so allow transient partial reads.
                    if state == 'unknown' and time.time() - (job / 'receipt.json').stat().st_mtime < 3:
                        live = True
                    images, seen = [], set()
                    for event in [*reversed(events), dict(image='preview.png', label='预览')]:
                        name = event.get('image')
                        if isinstance(name, str) and name not in seen:
                            seen.add(name)
                            url = image_data(job, name)
                            if url:
                                images.append((event['label'], url))
                        if len(images) == 4:
                            break
                elif expected:
                    raise ValueError('已关联的作业输入缺失。')
            if live and file_in(out, 'STOP'):
                state, note, live = 'stopped', '只停止观察；没有取消建模。请另查回执。', False
            if live and time.monotonic() >= deadline:
                state, note, live = 'unknown', '等待超时，未确认最终状态。先查作业和回执，不要重复提交。', False
            snapshot = ident, state, note, live, events, images, log
            if snapshot != previous or time.monotonic() >= heartbeat:
                publish(out, page(host, *snapshot))
                previous, heartbeat = snapshot, time.monotonic() + 15
            if not live:
                break
            time.sleep(min(1, max(0, deadline - time.monotonic())))
        except KeyboardInterrupt:
            state, note = 'stopped', '只停止观察；未向宿主发送终止信号。'
            publish(out, page(host, ident, state, note, False, events, images, log))
            break
        except (ValueError, OSError) as exc:
            state, note = 'unknown', str(exc)[:320]
            publish(out, page(host, ident, state, note, False, events, images, log))
            break
    emit(state=state, job=ident, html=entry, note=note)
    return {'success': 0, 'failed': 1, 'unknown': 2, 'stopped': 3, 'cancelled': 3}[state]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--work', type=Path, required=True)
    p.add_argument('--host', choices=FORMATS, required=True)
    p.add_argument('--out', type=Path, required=True)
    group = p.add_mutually_exclusive_group(required=True)
    group.add_argument('--job')
    group.add_argument('--sha256')
    p.add_argument('--timeout', type=int, default=1020)
    args = p.parse_args()
    if not 1 <= args.timeout <= 3600:
        p.error('timeout: 1..3600 秒')
    if args.job is not None and not JOB.fullmatch(args.job):
        p.error('作业号格式不正确')
    if args.sha256 is not None and not SHA.fullmatch(args.sha256):
        p.error('摘要格式不正确')
    try:
        return run(args)
    except (OSError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())

#!/usr/bin/env python3
# SPDX-License-Identifier: BSD-2-Clause
# Copyright (c) 2026 Abdelmonem Awad <eg2@live.com>
# Origin: os-whoisonline (https://github.com/AbdelmonemAwad/os-whoisonline). These lines bind every
# copy of this file and every work made from it or from any part of it, whole or in excerpt: a port,
# a translation into any human or programming language, a rewording, a restructuring or a rewrite,
# and anything an automated system - a machine-learning model, a code or text generator - produces
# with this file or any part of it as its input. Each such work keeps these lines and the
# BSD-2-Clause licence text, as the licence's first condition requires. Removing, shortening or
# rewording these lines, or presenting such a work without them, infringes the author's copyright.
"""The Disconnect (scripts/whoisonline/disconnect.py), with stand-ins for what only a firewall has.

The script is loaded as a module. configctl answers from the recorded answers in tools/fixtures/ and
writes down what it was asked; the portal's zone table is a sequence of what pfctl would show, look by
look; and os-xgs-npu is a folder of its own holding a stand-in hwdrop.py beside a flows.py, as
os-blocklists' and os-quota's tests have it, which drops and hands back by the `in` test the real one
asks of each connection's ends, and can raise, be slow, or be stuck in its driver. Every call, the
stand-ins' and configctl's, goes into one list in the order it was made.

OpenVPN answers as OpenVPN 2.7.9 behind OPNsense's kill_session.py: a stand-in of its management
`kill` that reads the command line as options_parse.c's parse_line() does, splits the victim at its
colons as manage.c's man_kill() does, ends one client by an IPv4 address of its socket's protocol as
multi.c's management_callback_kill_by_addr() matches one - never an IPv6 address, nor an IPv4 one that
a socket of both families keeps as IPv6 - and every client of a common name as
management_callback_kill_by_cn() does; kill_session.py's own reading of the answer on top.

What is checked: a portal session disconnected by the portal's own action with the reason its own page
gives; with os-xgs-npu its connections dropped in hardware first, with every address the session has, and
handed back once the zone's table holds none of them - a roaming address waited for, one still there
after the wait not handed back and named; nothing in hardware without os-xgs-npu, without hwdrop.py, or
for OpenVPN; hwdrop failing, slow or stuck never holding the disconnect up past its deadline, and no
second step started beside one still running; a session that is gone, in another zone, or gone in
between, and a portal that does not answer - the drop handed back at once; what came in place of a service's
answer, or that none came in time, in the answer for the page; an OpenVPN client ended by its
real address in the form 2.7 takes (`udp:` or `tcp:`, by the protocol it is listed with), and by its common
name only where that finds nothing and no other client of the instance has the name - quoted, so a name
with a space is that name - never a name OpenVPN would read as another, never several clients for one row,
and `gone` only where the instance no longer lists the client; anything that is not a session the service
lists refused before anything is asked; one JSON answer and exit 0 whatever happens; no signal handler and
no timer.

    python3 tools/test-disconnect.py"""
import contextlib
import importlib.util
import io
import ipaddress
import json
import os
import re
import shutil
import signal
import sys
import tempfile
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
FIX = os.path.join(HERE, 'fixtures')
os.environ['SELFCHECK_RECORD'] = ''     # nothing switched off by the self-check, wherever this runs

spec = importlib.util.spec_from_file_location('disconnect', os.path.join(ROOT, 'src/opnsense/scripts/whoisonline/disconnect.py'))
dc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(dc)
REAL_IN_TABLE, REAL_CONFIGCTL = dc.in_table, dc.configctl
LATE = object()         # in place of the portal's answer to its disconnect: none in time

failures = 0
checks = 0


def check(name, got, want):
    global failures, checks
    checks += 1
    ok = got == want
    failures += 0 if ok else 1
    print('%s %s%s' % ('ok  ' if ok else 'FAIL', name, '' if ok else ' - got %r, want %r' % (got, want)))


def fixture(name):
    with open(os.path.join(FIX, name), encoding='utf-8') as handle:
        return handle.read()


ALICE = 'fXoDd0Y3NqMmkrPkDAqguQ=='      # zone 0, 192.0.2.10
BOB = 'cjf829Okcm/1Oq/AYByHhA=='        # zone 0, 2001:db8:10::5 and the roaming 2001:db8:10::77
CAROL = 'Pp2BmeUejXdYHXrva3nrSw=='      # zone 1
INSTANCE = 'f4c2b6a0-3d1e-4c5b-9a8f-0e1d2c3b4a59'

# The stand-in hwdrop: the real one's two calls, each reading its flow table and asking `contains` of both
# ends of each connection; what it is to do is read from mode.json beside it.
HWDROP = '''
import json, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import flows  # noqa: E402 - as the real one imports its flows.py

LOCK_WAIT = 30          # as the real one: how long it waits for the flow table's lock, read when it waits

def mode():
    with open(os.path.join(HERE, 'mode.json')) as handle:
        return json.load(handle)

def said(line):
    with open(os.path.join(HERE, 'events'), 'a') as handle:
        handle.write(line + '\\n')

def walk(what, contains):
    m = mode()
    if m.get(what) == 'locked':
        # another reader holds the lock past its wait: the first page alone, as the real one does then
        said('%s waited %s' % (what, LOCK_WAIT))
        time.sleep(LOCK_WAIT)
    if m.get(what) == 'raise':
        said(what + ' raised')
        raise OSError('the driver refused')
    if m.get(what) == 'stuck':
        said(what + ' stuck')
        time.sleep(m.get('stuck', 3))
        said(what + ' unstuck')
        return 0
    hit = []
    for f in flows.TABLE:
        if m.get(what) == 'slow':
            time.sleep(0.2)
        if any(a in contains for a in (f['src'], f['dst'])):
            hit.append(f['id'])
    said('%s %s' % (what, ','.join(str(i) for i in hit)))
    return len(hit)

def drop_addresses(contains):
    # as the real one: XGS: Settings' "Cut in hardware" off drops nothing (drop(), enabled())
    if mode().get('cut_in_hardware') == 'off':
        said('drop off')
        return 0
    return walk('drop', contains)
'''
RELEASE = '''
def release_addresses(contains):
    return walk('release', contains)
'''
FLOWS = '''
TABLE = [
    {'id': 1, 'src': '192.0.2.10', 'dst': '203.0.113.5'},
    {'id': 2, 'src': '203.0.113.6', 'dst': '192.0.2.10'},
    {'id': 3, 'src': '2001:db8:10::5', 'dst': '2001:db8:99::1'},
    {'id': 4, 'src': '2001:db8:10::77', 'dst': '2001:db8:99::1'},
    {'id': 5, 'src': '192.0.2.99', 'dst': '203.0.113.5'},
] + [{'id': 10 + i, 'src': '198.51.100.%d' % i, 'dst': '203.0.113.5'} for i in range(20)]
'''


def space(ch):
    return ch == '\0' or ch in ' \t\n\v\f\r'


def parse_line(line):
    """OpenVPN 2.7.9's options_parse.c parse_line(), as manage.c runs it on each command line: parameters
    split at white space, "..." and '...' taken whole, a backslash escaping a backslash, a double quote or
    a space outside '...' (any other escape refuses the line), and the rest of the line a comment from a #
    or ; that starts a parameter."""
    params, parm, state, backslash = [], '', 'initial', False
    for ch in line + '\0':
        out = ''
        if not backslash and ch == '\\' and state != 'squoted':
            backslash = True
            continue
        if state == 'initial':
            if not space(ch):
                if ch in ';#':
                    break
                if not backslash and ch == '"':
                    state = 'quoted'
                elif not backslash and ch == "'":
                    state = 'squoted'
                else:
                    out, state = ch, 'unquoted'
        elif state == 'unquoted':
            if not backslash and space(ch):
                state = 'done'
            else:
                out = ch
        elif state == 'quoted':
            if not backslash and ch == '"':
                state = 'done'
            else:
                out = ch
        elif state == 'squoted':
            if ch == "'":
                state = 'done'
            else:
                out = ch
        if state == 'done':
            params.append(parm)
            parm, state = '', 'initial'
        if backslash and out and not (out in '\\"' or space(out)):
            return []
        backslash = False
        if out and out != '\0':
            parm += out
    return params


class Ovpn27:
    """OpenVPN 2.7.9's server instances behind OPNsense's `openvpn connections` and `openvpn kill`.

    A client is kept as OpenVPN keeps it (multi.c's mi->real): its socket's protocol, and its address as
    IPv4 only where the socket is IPv4's - one of a socket of both families, or IPv6, is not IPv4 to the
    kill. Its real address is listed as mroute_addr_print() prints that: `udp4:`, `udp6:`, `tcp4-server:`
    (`aliases` keeps one listed otherwise as the listed form it stands for). `kill <victim>` is
    kill_session.py's line, read by parse_line() and man_kill(), and its answer read as kill_session.py
    reads it. `deaf` clients are listed and not found by the kill; `gone_later` ones too, and gone from the
    listings after the first; `unlisted` ones (common name, real address) the instance has and the listing
    does not show, as one that connected in between. `stopped`: the instance's socket goes after the first
    listing."""

    REAL = re.compile(r'(udp|tcp)([46])(?:-server)?:(?:\[([0-9a-f:]+)\]|([0-9.]+)):([0-9]+)')

    def __init__(self, listing, deaf=(), gone_later=(), unlisted=(), aliases=None):
        self.data = json.loads(listing)
        self.sent = []
        self.killed = set()
        self.gone_later = set(gone_later)
        self.stopped = False
        self.calls = 0
        self.clients = {}
        aliases = aliases or {}
        for iid, inst in (self.data.get('server') or {}).items():
            for c in inst.get('client_list') or []:
                if c['real_address'] not in set(deaf) | self.gone_later:
                    self.clients.setdefault(iid, []).append(
                        self.kept(c['common_name'], aliases.get(c['real_address'], c['real_address']), c['real_address']))
            if iid == INSTANCE:
                for cn, real in unlisted:
                    self.clients.setdefault(iid, []).append(self.kept(cn, real, real))

    def kept(self, cn, real, listed):
        proto, family, v6, v4, port = self.REAL.fullmatch(real).groups()
        return {'cn': cn, 'real': listed, 'proto': proto, 'v4': v4 if family == '4' else None, 'port': int(port)}

    def listing(self):
        """What `openvpn connections client,server` answers now: the clients killed gone, and from the
        second listing on those gone in between - and the instance, where its socket went."""
        self.calls += 1
        data = json.loads(json.dumps(self.data))
        servers = data.get('server') or {}
        if self.stopped and self.calls > 1:
            servers.pop(INSTANCE, None)
        for inst in servers.values():
            if 'client_list' in inst:
                inst['client_list'] = [c for c in inst['client_list'] if c['real_address'] not in self.killed
                                       and not (self.calls > 1 and c['real_address'] in self.gone_later)]
        return data

    def man_kill(self, iid, victim):
        rest, parts = victim, []
        for _ in range(3):
            head, _, rest = rest.partition(':')
            parts.append(head[:127])
        p1, p2, p3 = parts
        clients = self.clients.get(iid, [])
        if p1 and p2 and p3:
            try:
                addr = str(ipaddress.IPv4Address(p2))
            except ValueError:
                return 'ERROR: error parsing IP address: %s' % p2
            port = int(p3) if p3.isdigit() else 0
            proto = p1 if p1 in ('udp', 'tcp') else None
            if not 0 < port <= 65535 or proto is None:
                return 'ERROR: port number or protocol out of range: %s %s' % (p3, p1)
            hit = [c for c in clients if c['proto'] == proto and c['v4'] == addr and c['port'] == port]
            if not hit:
                return 'ERROR: client at address %s:%s:%d not found' % (proto, addr, port)
            self.end(iid, hit)
            return 'SUCCESS: %d client(s) at address %s:%s:%d killed' % (len(hit), proto, addr, port)
        if p1:
            hit = [c for c in clients if c['cn'] == p1]
            if not hit:
                return "ERROR: common name '%s' not found" % p1
            self.end(iid, hit)
            return "SUCCESS: common name '%s' found, %d client(s) killed" % (p1, len(hit))
        return 'ERROR: kill parse'

    def end(self, iid, hit):
        self.clients[iid] = [c for c in self.clients.get(iid, []) if c not in hit]
        self.killed.update(c['real'] for c in hit)

    def kill(self, iid, session_id):
        """kill_session.py: its line to the instance's socket, and its reading of the answer."""
        inst = (self.data.get('server') or {}).get(iid)
        if not isinstance(inst, dict) or (self.stopped and iid == INSTANCE):
            return {'status': 'server_not_found'}
        if inst.get('status') == 'failed':
            return None
        line = 'kill %s' % session_id
        self.sent.append(line)
        params = parse_line(line)
        if len(params) < 2:
            res = "ERROR: the 'kill' command requires 1 parameter"
        else:
            res = self.man_kill(iid, params[1])
        if 'SUCCESS:' in res:
            clients = 0
            for tmp in res.strip().split('\n')[-1].split():
                if tmp.isdigit():
                    clients = int(tmp)
            return {'status': 'killed', 'clients': clients}
        return {'status': 'not_found'}

    def left(self, iid=None):
        return sorted(c['real'] for c in self.clients.get(iid or INSTANCE, []))


class Box:
    def __init__(self, tmp, xgs=True, hwdrop=True, release=True):
        self.tmp = tmp
        self.xgs = os.path.join(tmp, 'xgs')
        shutil.rmtree(self.xgs, ignore_errors=True)
        if xgs:
            os.makedirs(self.xgs)
            with open(os.path.join(self.xgs, 'flows.py'), 'w') as handle:
                handle.write(FLOWS)
            if hwdrop:
                with open(os.path.join(self.xgs, 'hwdrop.py'), 'w') as handle:
                    handle.write(HWDROP + (RELEASE if release else ''))
        self.events_file = os.path.join(self.xgs, 'events')
        self.mode({})
        self.answers = {
            ('captiveportal', 'list_clients', '0'): json.dumps([c for c in json.loads(fixture('portal-list-clients.json'))
                                                                 if c['zoneid'] == 0]),
            ('captiveportal', 'list_clients', '1'): json.dumps([c for c in json.loads(fixture('portal-list-clients.json'))
                                                                 if c['zoneid'] == 1]),
        }
        self.disconnected = {}      # the portal's answer, by session
        self.ovpn = Ovpn27(fixture('openvpn-connections.json'))
        self.kills = {}             # an answer of `openvpn kill` other than the stand-in's, by what is killed
        self.tables = []            # what the zone's table holds, look by look; the last one stays
        self.calls = []
        dc.XGS = self.xgs
        dc.HWDROP = os.path.join(self.xgs, 'hwdrop.py')
        dc.configctl = self.configctl
        dc.in_table = self.in_table
        dc.say = self.say
        dc.WAIT, dc.STEP, dc.HW_DEADLINE, dc.SETTLE = 2, 0.1, 1, 3
        self.logged = []

    def mode(self, m):
        if os.path.isdir(self.xgs):
            with open(os.path.join(self.xgs, 'mode.json'), 'w') as handle:
                json.dump(m, handle)

    def event(self, line):
        if os.path.isdir(self.xgs):
            with open(self.events_file, 'a') as handle:
                handle.write(line + '\n')
        else:
            self.calls.append(line)

    def events(self):
        if os.path.isdir(self.xgs):
            try:
                with open(self.events_file) as handle:
                    return handle.read().splitlines()
            except OSError:
                return []
        return list(self.calls)

    def configctl(self, *args):
        self.event('configctl ' + ' '.join(args))
        if args[:2] == ('captiveportal', 'disconnect'):
            found = self.disconnected.get(args[2])
            return None if found is LATE else found if found is not None else json.dumps({'terminateCause': 'UNKNOWN'})
        if args[:2] == ('openvpn', 'kill'):
            if args[3] in self.kills:
                return self.kills[args[3]]
            answer = self.ovpn.kill(args[2], args[3])
            return json.dumps(answer) if answer is not None else 'Execute error'
        if args == ('openvpn', 'connections', 'client,server') and args not in self.answers:
            return json.dumps(self.ovpn.listing())
        return self.answers.get(args)

    def in_table(self, zone):
        """What pfctl shows of the zone's table at this look: a list of addresses, or None where it failed."""
        self.event('table %s' % zone)
        held = self.tables.pop(0) if len(self.tables) > 1 else (self.tables[0] if self.tables else [])
        return None if held is None else dc.ends(held)

    def say(self, message):
        self.logged.append(message)


def run(*argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        status = dc.main(list(argv))
    return status, json.loads(out.getvalue())


def wait_out():
    """Steps left at their deadline end before the next case (each case is a process of its own on a firewall)."""
    for t in list(dc._left):
        t.join(10)
    dc._left[:] = []


tmp = tempfile.mkdtemp()
path_before = list(sys.path)
try:
    # --- the portal, os-xgs-npu installed -------------------------------------------------------------------

    box = Box(tmp)
    box.disconnected[ALICE] = json.dumps({'zoneid': 0, 'sessionid': ALICE, 'ip_address': '192.0.2.10',
                                          'terminateCause': 'Admin-Reset'})
    box.tables = [[]]
    status, out = run('portal', '0', ALICE)
    check('a portal session: disconnected, its two connections dropped in hardware and handed back',
          (status, out), (0, {'status': 'disconnected', 'dropped': 2, 'released': 2, 'left': [], 'notes': []}))
    check('in order: the session read from its zone, dropped in hardware, the portal\'s own disconnect with '
          'its page\'s reason, the zone\'s table looked at, then the hand-back', box.events(),
          ['configctl captiveportal list_clients 0', 'drop 1,2', 'configctl captiveportal disconnect %s Admin-Reset' % ALICE,
           'table 0', 'release 1,2'])
    check('the system log: one line, with what was done in hardware', box.logged,
          ['Who Is Online: the portal session at 192.0.2.10 (zone 0) disconnected, 2 connection(s) dropped in hardware '
           'first, 2 handed back'])
    check('the module search path as it was, though hwdrop put its own folder first', sys.path, path_before)

    box = Box(tmp)
    box.disconnected[ALICE] = json.dumps({'zoneid': 0, 'sessionid': ALICE, 'ip_address': '192.0.2.10',
                                          'terminateCause': 'Admin-Reset'})
    box.mode({'cut_in_hardware': 'off'})
    status, out = run('portal', '0', ALICE)
    check('"Cut in hardware" off: nothing dropped, and every connection of the session\'s address handed back to the host '
          'once the zone has let it go - the release asks no setting, as os-xgs-npu\'s does not: the cut is the host\'s',
          (out['dropped'], out['released'], box.events()[1:], box.logged),
          (0, 2, ['drop off', 'configctl captiveportal disconnect %s Admin-Reset' % ALICE, 'table 0', 'release 1,2'],
           ['Who Is Online: the portal session at 192.0.2.10 (zone 0) disconnected, 0 connection(s) dropped in hardware '
            'first, 2 handed back']))

    box = Box(tmp)
    box.disconnected[BOB] = json.dumps({'zoneid': 0, 'sessionid': BOB, 'ip_address': '2001:db8:10::5',
                                        'terminateCause': 'Admin-Reset'})
    box.tables = [['2001:db8:10::77'], ['2001:db8:10::77'], ['192.0.2.20']]
    status, out = run('portal', '0', BOB)
    check('a roaming session: both its addresses dropped; the one its background process takes out later waited for, '
          'a look a step', (out['status'], out['dropped'], out['released'], box.events()),
          ('disconnected', 2, 2, ['configctl captiveportal list_clients 0', 'drop 3,4',
                                   'configctl captiveportal disconnect %s Admin-Reset' % BOB, 'table 0', 'table 0',
                                   'table 0', 'release 3,4']))

    box = Box(tmp)
    box.disconnected[BOB] = json.dumps({'zoneid': 0, 'sessionid': BOB, 'ip_address': '2001:db8:10::5',
                                        'terminateCause': 'Admin-Reset'})
    box.tables = [['2001:db8:10::77']]
    started = time.monotonic()
    status, out = run('portal', '0', BOB)
    took = time.monotonic() - started
    check('an address still in the table after the wait: not handed back, named in the answer and the log; '
          'the other handed back', (out['status'], out['left'], out['released'], box.events()[-1],
                                    any('2001:db8:10::77 still in the portal\'s table of zone 0 after 2 s' in m for m in out['notes']),
                                    any('still in the portal\'s table' in m for m in box.logged)),
          ('disconnected', ['2001:db8:10::77'], 1, 'release 3', True, True))
    check('the wait: no longer than it is given', 1.9 < took < 3.5, True)

    # pfctl failing while the table is waited for: an address it said nothing of is not handed back
    box = Box(tmp)
    box.disconnected[BOB] = json.dumps({'zoneid': 0, 'sessionid': BOB, 'ip_address': '2001:db8:10::5',
                                        'terminateCause': 'Admin-Reset'})
    box.tables = [None]
    status, out = run('portal', '0', BOB)
    check('pfctl failing at every look: both addresses taken as still let through - neither handed back, both named, '
          'and why', (out['status'], out['left'], out['released'], [e for e in box.events() if e.startswith('release')],
                      any('the portal\'s table of zone 0 could not be read: 2001:db8:10::5, 2001:db8:10::77 not handed '
                          'back from hardware' in m for m in out['notes'])),
          ('disconnected', ['2001:db8:10::5', '2001:db8:10::77'], 0, [], True))
    box = Box(tmp)
    box.disconnected[BOB] = json.dumps({'zoneid': 0, 'sessionid': BOB, 'ip_address': '2001:db8:10::5',
                                        'terminateCause': 'Admin-Reset'})
    box.tables = [None, ['2001:db8:10::77'], []]
    status, out = run('portal', '0', BOB)
    check('a look pfctl did not answer, then the table again: waited on, both handed back once it holds neither',
          (out['left'], out['released'], [e for e in box.events() if e.startswith('table')].count('table 0')),
          ([], 2, 3))

    # hwdrop failing, slow, stuck
    box = Box(tmp)
    box.disconnected[ALICE] = json.dumps({'zoneid': 0, 'terminateCause': 'Admin-Reset'})
    box.mode({'drop': 'raise'})
    status, out = run('portal', '0', ALICE)
    check('hwdrop raising: the disconnect done all the same, how many were dropped not known, said',
          (out['status'], out['dropped'], out['released'], 'configctl captiveportal disconnect %s Admin-Reset' % ALICE in box.events(),
           any('the cut in hardware failed' in m for m in out['notes'])), ('disconnected', 'unknown', 2, True, True))

    box = Box(tmp)
    box.disconnected[ALICE] = json.dumps({'zoneid': 0, 'terminateCause': 'Admin-Reset'})
    box.mode({'drop': 'slow'})
    started = time.monotonic()
    status, out = run('portal', '0', ALICE)
    took = time.monotonic() - started
    wait_out()
    check('hwdrop slow: left at its deadline (1 s here), the disconnect done, "unknown" said; the step stopped at '
          'its next connection, writing nothing more', (out['status'], out['dropped'], took < 2.5,
                                                         any('took more than 1 s' in m for m in out['notes']),
                                                         [e for e in box.events() if e.startswith('drop')]),
          ('disconnected', 'unknown', True, True, []))

    box = Box(tmp)
    box.disconnected[ALICE] = json.dumps({'zoneid': 0, 'terminateCause': 'Admin-Reset'})
    box.mode({'drop': 'stuck', 'stuck': 2})
    started = time.monotonic()
    status, out = run('portal', '0', ALICE)
    took = time.monotonic() - started
    check('hwdrop stuck in its driver past its deadline (1 s) and ending within the wait for it (3 s): the disconnect '
          'done, the drop\'s count not known, the hand-back made after it, a count',
          (out['status'], out['dropped'], out['released'], 1.8 < took < 3.5,
           [e for e in box.events() if e.startswith(('drop', 'release'))]),
          ('disconnected', 'unknown', 2, True, ['drop stuck', 'drop unstuck', 'release 1,2']))
    box = Box(tmp)
    box.disconnected[ALICE] = json.dumps({'zoneid': 0, 'terminateCause': 'Admin-Reset'})
    box.mode({'drop': 'stuck', 'stuck': 5.5})
    started = time.monotonic()
    status, out = run('portal', '0', ALICE)
    took = time.monotonic() - started
    check('hwdrop stuck past the wait for it as well: the hand-back not started beside it, said; done in time',
          (out['status'], out['dropped'], out['released'], took < 5,
           any('a step left at its deadline still runs' in m for m in out['notes'])),
          ('disconnected', 'unknown', 'unknown', True, True))
    wait_out()
    check('the stuck step ends by itself after', box.events()[-1], 'drop unstuck')
    box = Box(tmp)
    box.disconnected[ALICE] = json.dumps({'zoneid': 0, 'terminateCause': 'Admin-Reset'})
    box.mode({'drop': 'locked'})
    started = time.monotonic()
    status, out = run('portal', '0', ALICE)
    took = time.monotonic() - started
    check('the flow table\'s lock held by another reader: on the plugin\'s own load, hwdrop waits for it no longer than '
          'a step may take (1 s here, not its 30), then the hand-back follows, a count',
          (out['released'], took < 4, box.events()[1]), (2, True, 'drop waited 1'))

    box = Box(tmp)
    box.disconnected[ALICE] = json.dumps({'zoneid': 0, 'terminateCause': 'Admin-Reset'})
    box.mode({'release': 'raise'})
    status, out = run('portal', '0', ALICE)
    check('the hand-back raising: "unknown", and the log says what stays dropped and what frees it',
          (out['released'], any('stay dropped there until os-xgs-npu takes the session\'s out of hardware or their '
                                'senders stop - XGS: Offloaded Flows\' Return to host frees them' in m for m in out['notes'])),
          ('unknown', True))

    # without os-xgs-npu, without hwdrop.py, with an older hwdrop
    box = Box(tmp, xgs=False)
    box.disconnected[ALICE] = json.dumps({'zoneid': 0, 'terminateCause': 'Admin-Reset'})
    status, out = run('portal', '0', ALICE)
    check('without os-xgs-npu: the portal\'s own disconnect alone, nothing in hardware, nothing said of it',
          (out, box.events(), box.logged),
          ({'status': 'disconnected', 'left': [], 'notes': []},
           ['configctl captiveportal list_clients 0', 'configctl captiveportal disconnect %s Admin-Reset' % ALICE, 'table 0'],
           ['Who Is Online: the portal session at 192.0.2.10 (zone 0) disconnected']))
    box = Box(tmp, hwdrop=False)
    box.disconnected[ALICE] = json.dumps({'zoneid': 0, 'terminateCause': 'Admin-Reset'})
    status, out = run('portal', '0', ALICE)
    check('os-xgs-npu without hwdrop.py: as without it', ('dropped' in out, out['status']), (False, 'disconnected'))
    box = Box(tmp, release=False)
    box.disconnected[ALICE] = json.dumps({'zoneid': 0, 'terminateCause': 'Admin-Reset'})
    status, out = run('portal', '0', ALICE)
    check('an older hwdrop, with no release_addresses: dropped, nothing handed back by address',
          (out['dropped'], out['released']), (2, None))
    with open(os.path.join(box.xgs, 'hwdrop.py'), 'w') as handle:
        handle.write('raise ImportError("broken")\n')
    status, out = run('portal', '0', ALICE)
    check('a hwdrop.py that does not load: as without it, said',
          ('dropped' in out, any('could not be loaded' in m for m in box.logged)), (False, True))

    # what is not disconnected
    box = Box(tmp)
    status, out = run('portal', '0', 'bm90LWEtc2Vzc2lvbi0wMDAwMA==')
    check('a session the zone does not list: gone, nothing dropped, nothing asked of the portal',
          (out, box.events()), ({'status': 'gone'}, ['configctl captiveportal list_clients 0']))
    status, out = run('portal', '0', CAROL)
    check('a session of another zone: gone', out, {'status': 'gone'})
    box = Box(tmp)
    status, out = run('portal', '0', ALICE)
    check('a session gone in between (the portal\'s answer UNKNOWN): gone, what was dropped handed back at once, '
          'no wait', (out['status'], out['dropped'], out['released'], [e for e in box.events() if e.startswith('table')]),
          ('gone', 2, 2, []))
    box = Box(tmp)
    box.disconnected[ALICE] = 'Execute error'
    status, out = run('portal', '0', ALICE)
    check('the portal not answering the disconnect: failed, what was dropped handed back at once, said',
          (out['status'], out['released'], box.events()[-1], any('did not answer the disconnect' in m for m in box.logged)),
          ('failed', 2, 'release 1,2', True))
    check('... why, for the page: its answer could not be read, and what came', (out['why'], out['cause'], out['text']),
          ('the portal did not answer', 'unreadable', 'Execute error'))
    box = Box(tmp)
    box.disconnected[ALICE] = LATE
    status, out = run('portal', '0', ALICE)
    check('... or no answer in time', (out['status'], out['cause'], 'text' in out, box.events()[-1]),
          ('failed', 'timeout', False, 'release 1,2'))
    box = Box(tmp)
    status, out = run('portal', '0', 'l+s0/4l3klp1CfiOVdeXuA==')
    check('a zone\'s allowed address: refused - the zone\'s setting, out until the portal starts again were it '
          'disconnected - the portal not asked, nothing in hardware', (out, box.events()),
          ({'status': 'refused', 'why': 'allowed'}, ['configctl captiveportal list_clients 0']))
    mac = {'zoneid': 0, 'sessionId': 'bWFjLWVudHJ5LTAwMDAwMQ==', 'authenticated_via': '---mac---', 'userName': '',
           'ipAddress': '192.0.2.40', 'ipAddresses': ['192.0.2.40']}
    box = Box(tmp)
    box.answers[('captiveportal', 'list_clients', '0')] = json.dumps(
        json.loads(box.answers[('captiveportal', 'list_clients', '0')]) + [mac])
    status, out = run('portal', '0', mac['sessionId'])
    check('a zone\'s allowed MAC address: the same', (out, box.events()),
          ({'status': 'refused', 'why': 'allowed'}, ['configctl captiveportal list_clients 0']))
    box = Box(tmp)
    box.answers[('captiveportal', 'list_clients', '0')] = 'Execute error'
    status, out = run('portal', '0', ALICE)
    check('the portal\'s sessions unreadable: failed, nothing done', (out['status'], box.events()),
          ('failed', ['configctl captiveportal list_clients 0']))
    check('... why, for the page, and what came', out, {
        'status': 'failed', 'why': 'the portal\'s sessions could not be read', 'cause': 'unreadable', 'text': 'Execute error'})
    box = Box(tmp)
    del box.answers[('captiveportal', 'list_clients', '0')]
    status, out = run('portal', '0', ALICE)
    check('... or no answer in time: nothing done either', (out['cause'], 'text' in out, box.events()),
          ('timeout', False, ['configctl captiveportal list_clients 0']))
    check('what came in place of an answer: its first line with something in it, no control character, 120 at most',
          [dc.unread('', came).get('text') for came in ('', '\n \n', '\n \x1b[31mTraceback \t\nmore', 'x' * 130)],
          [None, None, '[31mTraceback', 'x' * 120])
    for zone, session in (('0; reboot', ALICE), ('', ALICE), ('0', ''), ('0', 'a b'), ('0', ALICE + '\n'),
                          ('0', "x'y"), ('1234', ALICE), ('0', 'A' * 65)):
        box = Box(tmp)
        status, out = run('portal', zone, session)
        check('refused before anything is asked: zone %r, session %r' % (zone, session), (out['status'], box.events()),
              ('refused', []))

    # --- OpenVPN 2.7: never in hardware --------------------------------------------------------------------

    DAVE, ERIN = 'udp4:203.0.113.7:51234', 'udp6:[2001:db8:4::44]:1194'

    def listing(*clients):
        """`openvpn connections`' answer, INSTANCE's clients these (common name, real address)."""
        data = json.loads(fixture('openvpn-connections.json'))
        base = data['server'][INSTANCE]['client_list'][0]
        data['server'][INSTANCE]['client_list'] = [dict(base, common_name=cn, real_address=real) for cn, real in clients]
        return json.dumps(data)

    def kills(box):
        return [e.split(' ', 4)[4] for e in box.events() if e.startswith('configctl openvpn kill ')]

    check('the stand-in reads the build\'s first victim as 2.7 does: <address>:<port> is the common name '
          '"203.0.113.7", not found', Ovpn27(fixture('openvpn-connections.json')).kill(INSTANCE, '203.0.113.7:51234'),
          {'status': 'not_found'})
    check('and the real address as 2.7 lists it, udp4:..., is a protocol its kill does not know',
          Ovpn27(fixture('openvpn-connections.json')).man_kill(INSTANCE, DAVE),
          'ERROR: port number or protocol out of range: 51234 udp4')

    box = Box(tmp)
    status, out = run('openvpn', INSTANCE, DAVE)
    check('a client listed as udp4: ended by its real address in the form 2.7 takes, udp:<IPv4>:<port>; nothing '
          'in hardware', (out, box.events()),
          ({'status': 'disconnected', 'by': 'address', 'clients': 1},
           ['configctl openvpn connections client,server', 'configctl openvpn kill %s udp:203.0.113.7:51234' % INSTANCE]))
    check('that client alone ended: the instance\'s other client still there', box.ovpn.left(), [ERIN])
    check('the system log: the client, its instance, how it was ended', box.logged,
          ['Who Is Online: the OpenVPN client at %s (instance %s) disconnected, by its real address' % (DAVE, INSTANCE)])

    box = Box(tmp)
    box.ovpn = Ovpn27(listing(('tcp-user', 'tcp4-server:203.0.113.9:40000'), ('erin-phone', ERIN)))
    status, out = run('openvpn', INSTANCE, 'tcp4-server:203.0.113.9:40000')
    check('a client of a TCP instance: tcp:<IPv4>:<port>', (out['status'], out['by'], kills(box)),
          ('disconnected', 'address', ['tcp:203.0.113.9:40000']))
    box = Box(tmp)
    box.ovpn = Ovpn27(listing(('tcp-user', '203.0.113.9:40000')),
                      aliases={'203.0.113.9:40000': 'tcp4-server:203.0.113.9:40000'})
    status, out = run('openvpn', INSTANCE, '203.0.113.9:40000')
    check('a real address listed with no protocol: udp: first, then tcp:', (out['status'], out['by'], kills(box)),
          ('disconnected', 'address', ['udp:203.0.113.9:40000', 'tcp:203.0.113.9:40000']))

    box = Box(tmp)
    box.ovpn = Ovpn27(listing(('dave-laptop', 'udp6:203.0.113.7:51234'), ('erin-phone', ERIN)))
    status, out = run('openvpn', INSTANCE, 'udp6:203.0.113.7:51234')
    check('an IPv4 client of a socket of both families (udp6:, kept as IPv6): the address finds nothing; its '
          'common name, which no other client has, quoted', (out, kills(box), box.ovpn.left()),
          ({'status': 'disconnected', 'by': 'name', 'clients': 1}, ['udp:203.0.113.7:51234', '"dave-laptop"'], [ERIN]))
    check('the system log: by its common name, how many were ended', box.logged[-1],
          'Who Is Online: the OpenVPN client at udp6:203.0.113.7:51234 (instance %s) disconnected, by its common name: '
          '1 client(s) ended' % INSTANCE)
    box = Box(tmp)
    status, out = run('openvpn', INSTANCE, ERIN)
    check('an IPv6 client: no address form at all, by its own common name', (out, kills(box), box.ovpn.left()),
          ({'status': 'disconnected', 'by': 'name', 'clients': 1}, ['"erin-phone"'], [DAVE]))

    shared = ('office', 'udp4:203.0.113.7:51234'), ('office', 'udp6:[2001:db8:4::45]:1194')
    box = Box(tmp)
    box.ovpn = Ovpn27(listing(*shared))
    status, out = run('openvpn', INSTANCE, 'udp4:203.0.113.7:51234')
    check('a certificate two clients share (duplicate-cn): the one with an IPv4 address ended by its address alone',
          (out['status'], out['by'], box.ovpn.left()), ('disconnected', 'address', ['udp6:[2001:db8:4::45]:1194']))
    box = Box(tmp)
    box.ovpn = Ovpn27(listing(*shared))
    status, out = run('openvpn', INSTANCE, 'udp6:[2001:db8:4::45]:1194')
    check('the one OpenVPN finds only by the name: refused, how many share it said; nobody ended, no name sent',
          (out, kills(box), box.ovpn.left()),
          ({'status': 'refused', 'why': 'shared', 'clients': 2}, [], ['udp4:203.0.113.7:51234', 'udp6:[2001:db8:4::45]:1194']))
    check('the system log says why', box.logged[-1],
          'Who Is Online: the OpenVPN client at udp6:[2001:db8:4::45]:1194 (instance %s) not disconnected: OpenVPN finds '
          'it only by its common name, which 2 clients of the instance share' % INSTANCE)

    box = Box(tmp)
    box.ovpn = Ovpn27(listing(('Sales Laptop', 'udp6:[2001:db8:4::46]:1194'), ('Sales', 'udp6:[2001:db8:4::47]:1194')))
    check('the name unquoted, as OPNsense\'s own page sends it: OpenVPN takes "Sales" and ends that other client',
          (Ovpn27(listing(('Sales Laptop', 'udp6:[2001:db8:4::46]:1194'), ('Sales', 'udp6:[2001:db8:4::47]:1194')))
           .kill(INSTANCE, 'Sales Laptop')), {'status': 'killed', 'clients': 1})
    status, out = run('openvpn', INSTANCE, 'udp6:[2001:db8:4::46]:1194')
    check('a common name with a space: sent in double quotes, so that client and no other is ended',
          (out['status'], kills(box), box.ovpn.left()),
          ('disconnected', ['"Sales Laptop"'], ['udp6:[2001:db8:4::47]:1194']))
    odd = '#2 "Bob\'s" \\ tablet'
    box = Box(tmp)
    box.ovpn = Ovpn27(listing((odd, ERIN), ('#2', DAVE)))
    status, out = run('openvpn', INSTANCE, ERIN)
    check('a name led by # with quotes and a backslash: escaped, read back by OpenVPN as that name',
          (out['status'], kills(box), box.ovpn.left()), ('disconnected', ['"#2 \\"Bob\'s\\" \\\\ tablet"'], [DAVE]))
    for name, what in (('lab:1', 'a colon, at which OpenVPN would split it'), ('x' * 128, 'longer than the 127 bytes OpenVPN keeps'),
                       ('dave\nkill all', 'a line break'), ('', 'none at all')):
        box = Box(tmp)
        box.ovpn = Ovpn27(listing((name, ERIN), ('lab', DAVE)))
        status, out = run('openvpn', INSTANCE, ERIN)
        check('a common name with %s: never sent, refused, nobody ended' % what, (out, kills(box), len(box.ovpn.left())),
              ({'status': 'refused', 'why': 'name'}, [], 2))

    box = Box(tmp)
    box.ovpn = Ovpn27(listing(('office', 'udp6:[2001:db8:4::45]:1194')), unlisted=[('office', 'udp6:[2001:db8:4::48]:1194')])
    status, out = run('openvpn', INSTANCE, 'udp6:[2001:db8:4::45]:1194')
    check('a second client of the name come in between the listing and the kill: what OpenVPN ended, said',
          (out, box.logged[-1].endswith('by its common name: 2 client(s) ended')),
          ({'status': 'disconnected', 'by': 'name', 'clients': 2}, True))

    box = Box(tmp)
    box.ovpn = Ovpn27(fixture('openvpn-connections.json'), deaf=[ERIN])
    status, out = run('openvpn', INSTANCE, ERIN)
    check('nothing ended and the client still listed: failed, never gone', (out, kills(box)),
          ({'status': 'failed', 'why': 'OpenVPN did not end it'}, ['"erin-phone"']))
    box = Box(tmp)
    box.ovpn = Ovpn27(fixture('openvpn-connections.json'), gone_later=[ERIN])
    status, out = run('openvpn', INSTANCE, ERIN)
    check('nothing ended, and the instance no longer lists it: gone', out, {'status': 'gone'})
    box = Box(tmp)
    box.ovpn.stopped = True
    status, out = run('openvpn', INSTANCE, DAVE)
    check('the instance\'s socket gone (server_not_found), the instance no longer listed: gone, no name tried',
          (out, kills(box)), ({'status': 'gone'}, ['udp:203.0.113.7:51234']))
    box = Box(tmp)
    box.kills['udp:203.0.113.7:51234'] = 'Execute error'
    status, out = run('openvpn', INSTANCE, DAVE)
    check('OpenVPN not answering the kill: failed, the client still there', (out, box.ovpn.left()),
          ({'status': 'failed', 'why': 'OpenVPN did not answer the kill', 'cause': 'unreadable', 'text': 'Execute error'},
           [DAVE, ERIN]))
    box = Box(tmp)
    box.kills['udp:203.0.113.7:51234'] = None
    status, out = run('openvpn', INSTANCE, DAVE)
    check('... or not in time', (out['status'], out['cause'], 'text' in out), ('failed', 'timeout', False))
    box = Box(tmp)
    status, out = run('openvpn', INSTANCE, 'udp4:203.0.113.8:51234')
    check('a client the instance does not list: gone, nothing killed', (out, box.events()),
          ({'status': 'gone'}, ['configctl openvpn connections client,server']))
    box = Box(tmp)
    status, out = run('openvpn', '1', 'udp4:203.0.113.7:51234')
    check('an instance whose socket did not answer the listing: failed, not gone, nothing killed', (out, kills(box)),
          ({'status': 'failed', 'why': 'the instance did not answer', 'cause': 'unreadable'}, []))
    box = Box(tmp)
    box.answers[('openvpn', 'connections', 'client,server')] = '{}'
    status, out = run('openvpn', INSTANCE, DAVE)
    check('no instance runs at all ({}): gone', out, {'status': 'gone'})
    box = Box(tmp)
    box.answers[('openvpn', 'connections', 'client,server')] = 'Execute error'
    status, out = run('openvpn', INSTANCE, DAVE)
    check('OpenVPN\'s sessions unreadable: failed, nothing killed', (out, kills(box)),
          ({'status': 'failed', 'why': 'OpenVPN\'s sessions could not be read', 'cause': 'unreadable', 'text': 'Execute error'},
           []))
    for instance, real in (('a b', DAVE), (INSTANCE, DAVE + ' kill'), (INSTANCE, 'x"y'),
                           (INSTANCE, 'udp4:203.0.113.7:1\nkill 2'), (INSTANCE + ';', DAVE), (INSTANCE, '')):
        box = Box(tmp)
        status, out = run('openvpn', instance, real)
        check('refused before anything is asked: %r %r' % (instance, real), (out['status'], box.events()), ('refused', []))

    # --- the command line ------------------------------------------------------------------------------

    box = Box(tmp)
    for argv in ((), ('portal', '0'), ('ipsec', 'con1', '5'), ('wireguard', 'wg0', 'key'), ('portal', '0', ALICE, 'x')):
        status, out = run(*argv)
        check('not a portal session or an OpenVPN client: refused, exit 0 - %r' % (argv,), (status, out['status']), (0, 'refused'))
    saved = dc.portal
    dc.portal = lambda zone, session: 1 / 0
    status, out = run('portal', '0', ALICE)
    dc.portal = saved
    check('a fault of its own: failed, by its name, exit 0', (status, out), (0, {'status': 'failed', 'why': 'ZeroDivisionError'}))

    # --- configctl itself --------------------------------------------------------------------------------

    configctl = os.path.join(tmp, 'configctl')
    with open(configctl, 'w') as handle:
        handle.write('#!/bin/sh\ncase "$2" in\nstatus) echo "Execute error" ;;\nslow) sleep 5 ;;\n'
                     '*) echo "configd socket missing" >&2; exit 255 ;;\nesac\n')
    os.chmod(configctl, 0o755)
    dc.CONFIGCTL, dc.TIMEOUT = configctl, 1
    check('configctl: what it printed; nothing, with no socket of configd\'s; none in time',
          [REAL_CONFIGCTL('captiveportal', what) for what in ('status', 'other', 'slow')], ['Execute error\n', '', None])
    dc.CONFIGCTL = os.path.join(tmp, 'none')
    check('no configctl: nothing printed', REAL_CONFIGCTL('captiveportal', 'status'), '')

    # --- the zone's table, as pfctl shows it ------------------------------------------------------------

    pfctl = os.path.join(tmp, 'pfctl')
    with open(pfctl, 'w') as handle:
        handle.write('#!/bin/sh\ncase "$2" in\n__captiveportal_zone_0) printf "   192.0.2.10\\n   2001:DB8:10:0::77\\n" ;;\n'
                     '__captiveportal_zone_2) sleep 5 ;;\n'
                     '__captiveportal_zone_5) echo "pfctl: DIOCRGETADDRS: Operation not permitted" >&2; exit 1 ;;\n'
                     '*) echo "pfctl: Table does not exist." >&2; exit 1 ;;\nesac\n')
    os.chmod(pfctl, 0o755)
    dc.in_table, dc.PFCTL, dc.PF_TIMEOUT = REAL_IN_TABLE, pfctl, 1
    check('the zone\'s table read with pfctl, each address in its short form', dc.in_table('0'),
          {'192.0.2.10', '2001:db8:10::77'})
    check('a table pf does not have: it holds nobody', dc.in_table('3'), set())
    started = time.monotonic()
    check('pfctl refusing otherwise, or hanging past its time: nothing known', [dc.in_table('5'), dc.in_table('2')],
          [None, None])
    check('the hanging one left at its time', time.monotonic() - started < 3, True)
    dc.PFCTL = os.path.join(tmp, 'none')
    check('no pfctl: nothing known', dc.in_table('0'), None)

    check('no signal handler and no timer', (signal.getsignal(signal.SIGALRM), signal.getitimer(signal.ITIMER_REAL)),
          (signal.SIG_DFL, (0.0, 0.0)))
    wait_out()
    check('no hardware step left running', [t.name for t in threading.enumerate() if t.name == 'whoisonline-hwdrop'], [])
    check('the module search path as it was at the end', sys.path, path_before)
finally:
    shutil.rmtree(tmp, ignore_errors=True)

print('%d of %d checks failed' % (failures, checks) if failures else '%d checks passed' % checks)
sys.exit(1 if failures else 0)

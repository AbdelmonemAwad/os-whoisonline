#!/usr/bin/env python3
# SPDX-License-Identifier: BSD-2-Clause
# Copyright (c) 2026 Abdelmonem Awad <eg2@live.com>
"""The Disconnect (scripts/whoisonline/disconnect.py), with stand-ins for what only a firewall has.

The script is loaded as a module. configctl answers from the recorded answers in tools/fixtures/ and
writes down what it was asked; the portal's zone table is a sequence of what pfctl would show, look by
look; and os-xgs-npu is a folder of its own holding a stand-in hwdrop.py beside a flows.py, as
os-blocklists' and os-quota's tests have it, which drops and hands back by the `in` test the real one
asks of each connection's ends, and can raise, be slow, or be stuck in its driver. Every call, the
stand-ins' and configctl's, goes into one list in the order it was made.

What is checked: a portal session disconnected by the portal's own action with the reason its own page
gives; with os-xgs-npu its connections dropped in hardware first, with every address the session has, and
handed back once the zone's table holds none of them - a roaming address waited for, one still there
after the wait not handed back and named; nothing in hardware without os-xgs-npu, without hwdrop.py, or
for OpenVPN; hwdrop failing, slow or stuck never holding the disconnect up past its deadline, and no
second step started beside one still running; a session that is gone, in another zone, or gone in
between, and a portal that does not answer - the drop handed back at once; an OpenVPN client killed by its
real address, by its common name where OpenVPN does not take the address, as OPNsense's own page does;
anything that is not a session the service lists refused before anything is asked; one JSON answer and
exit 0 whatever happens; no signal handler and no timer.

    python3 tools/test-disconnect.py"""
import contextlib
import importlib.util
import io
import json
import os
import shutil
import signal
import sys
import tempfile
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
FIX = os.path.join(HERE, 'fixtures')

spec = importlib.util.spec_from_file_location('disconnect', os.path.join(ROOT, 'src/opnsense/scripts/whoisonline/disconnect.py'))
dc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(dc)
REAL_IN_TABLE = dc.in_table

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

def mode():
    with open(os.path.join(HERE, 'mode.json')) as handle:
        return json.load(handle)

def said(line):
    with open(os.path.join(HERE, 'events'), 'a') as handle:
        handle.write(line + '\\n')

def walk(what, contains):
    m = mode()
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
            ('openvpn', 'connections', 'client,server'): fixture('openvpn-connections.json'),
        }
        self.disconnected = {}      # the portal's answer, by session
        self.kills = {}             # OpenVPN's answer, by what is killed
        self.tables = []            # what the zone's table holds, look by look; the last one stays
        self.calls = []
        dc.XGS = self.xgs
        dc.HWDROP = os.path.join(self.xgs, 'hwdrop.py')
        dc.configctl = self.configctl
        dc.in_table = self.in_table
        dc.say = self.say
        dc.WAIT, dc.STEP, dc.HW_DEADLINE = 2, 0.1, 1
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
            return found if found is not None else json.dumps({'terminateCause': 'UNKNOWN'})
        if args[:2] == ('openvpn', 'kill'):
            return self.kills.get(args[3], json.dumps({'status': 'not_found'}))
        return self.answers.get(args)

    def in_table(self, zone):
        self.event('table %s' % zone)
        held = self.tables.pop(0) if len(self.tables) > 1 else (self.tables[0] if self.tables else [])
        return dc.ends(held)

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
    box.mode({'drop': 'stuck', 'stuck': 2.5})
    started = time.monotonic()
    status, out = run('portal', '0', ALICE)
    took = time.monotonic() - started
    check('hwdrop stuck in its driver: left at 1 s; the hand-back not started beside it, said; done in time',
          (out['status'], out['dropped'], out['released'], took < 2.5,
           any('a step left at its deadline still runs' in m for m in out['notes'])),
          ('disconnected', 'unknown', 'unknown', True, True))
    wait_out()
    check('the stuck step ends by itself after', box.events()[-1], 'drop unstuck')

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
    box = Box(tmp)
    box.answers[('captiveportal', 'list_clients', '0')] = 'Execute error'
    status, out = run('portal', '0', ALICE)
    check('the portal\'s sessions unreadable: failed, nothing done', (out['status'], box.events()),
          ('failed', ['configctl captiveportal list_clients 0']))
    for zone, session in (('0; reboot', ALICE), ('', ALICE), ('0', ''), ('0', 'a b'), ('0', ALICE + '\n'),
                          ('0', "x'y"), ('1234', ALICE), ('0', 'A' * 65)):
        box = Box(tmp)
        status, out = run('portal', zone, session)
        check('refused before anything is asked: zone %r, session %r' % (zone, session), (out['status'], box.events()),
              ('refused', []))

    # --- OpenVPN: never in hardware ----------------------------------------------------------------------

    box = Box(tmp)
    box.kills['203.0.113.7:51234'] = json.dumps({'status': 'killed', 'clients': 1})
    status, out = run('openvpn', INSTANCE, '203.0.113.7:51234')
    check('an OpenVPN client: killed by its real address on its own instance; nothing in hardware',
          (out, box.events()), ({'status': 'disconnected'},
                                ['configctl openvpn connections client,server',
                                 'configctl openvpn kill %s 203.0.113.7:51234' % INSTANCE]))
    check('the system log', box.logged, ['Who Is Online: the OpenVPN client at 203.0.113.7:51234 disconnected (instance %s)'
                                         % INSTANCE])
    box = Box(tmp)
    box.kills['dave-laptop'] = json.dumps({'status': 'killed', 'clients': 1})
    status, out = run('openvpn', INSTANCE, '203.0.113.7:51234')
    check('OpenVPN not taking the address: by the common name it listed, as OPNsense\'s page does',
          (out, box.events()[-1]), ({'status': 'disconnected'}, 'configctl openvpn kill %s dave-laptop' % INSTANCE))
    box = Box(tmp)
    status, out = run('openvpn', INSTANCE, '203.0.113.7:51234')
    check('found by neither: gone', (out, len([e for e in box.events() if ' kill ' in e])), ({'status': 'gone'}, 2))
    box = Box(tmp)
    box.kills['203.0.113.7:51234'] = json.dumps({'status': 'server_not_found'})
    status, out = run('openvpn', INSTANCE, '203.0.113.7:51234')
    check('its instance gone: gone', out, {'status': 'gone'})
    box = Box(tmp)
    box.kills['203.0.113.7:51234'] = 'Execute error'
    status, out = run('openvpn', INSTANCE, '203.0.113.7:51234')
    check('OpenVPN not answering: failed', out['status'], 'failed')
    box = Box(tmp)
    status, out = run('openvpn', INSTANCE, '203.0.113.8:51234')
    check('a client the instance does not list: gone, nothing killed', (out, box.events()),
          ({'status': 'gone'}, ['configctl openvpn connections client,server']))
    status, out = run('openvpn', '1', '203.0.113.7:51234')
    check('an instance whose socket failed: gone', out, {'status': 'gone'})
    odd = json.loads(fixture('openvpn-connections.json'))
    odd['server'][INSTANCE]['client_list'][0]['common_name'] = 'dave\nkill all'
    box = Box(tmp)
    box.answers[('openvpn', 'connections', 'client,server')] = json.dumps(odd)
    status, out = run('openvpn', INSTANCE, '203.0.113.7:51234')
    check('a common name with a line break: never sent, no second kill', len([e for e in box.events() if ' kill ' in e]), 1)
    for instance, real in (('a b', '203.0.113.7:51234'), (INSTANCE, '203.0.113.7:51234 kill'), (INSTANCE, 'x"y'),
                           (INSTANCE, '203.0.113.7:1\nkill 2'), (INSTANCE + ';', '203.0.113.7:51234'), (INSTANCE, '')):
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

    # --- the zone's table, as pfctl shows it ------------------------------------------------------------

    pfctl = os.path.join(tmp, 'pfctl')
    with open(pfctl, 'w') as handle:
        handle.write('#!/bin/sh\ncase "$2" in\n__captiveportal_zone_0) printf "   192.0.2.10\\n   2001:DB8:10:0::77\\n" ;;\n'
                     '*) echo "pfctl: Table does not exist." >&2; exit 1 ;;\nesac\n')
    os.chmod(pfctl, 0o755)
    dc.in_table, dc.PFCTL = REAL_IN_TABLE, pfctl
    check('the zone\'s table read with pfctl, each address in its short form', dc.in_table('0'),
          {'192.0.2.10', '2001:db8:10::77'})
    check('a table pf does not have: empty', dc.in_table('3'), set())
    dc.PFCTL = os.path.join(tmp, 'none')
    check('no pfctl: empty', dc.in_table('0'), set())

    check('no signal handler and no timer', (signal.getsignal(signal.SIGALRM), signal.getitimer(signal.ITIMER_REAL)),
          (signal.SIG_DFL, (0.0, 0.0)))
    wait_out()
    check('no hardware step left running', [t.name for t in threading.enumerate() if t.name == 'whoisonline-hwdrop'], [])
    check('the module search path as it was at the end', sys.path, path_before)
finally:
    shutil.rmtree(tmp, ignore_errors=True)

print('%d of %d checks failed' % (failures, checks) if failures else '%d checks passed' % checks)
sys.exit(1 if failures else 0)

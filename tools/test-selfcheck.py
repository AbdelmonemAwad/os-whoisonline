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
"""Who Is Online's own self-check (src/opnsense/scripts/whoisonline/selfcheck.py) and what its safe mode
switches off, with stand-ins and no OPNsense; the common part is tools/test-selfcheck-core.py's.

  - portal-read and openvpn-read through sessions.py's own readers, with configctl a stand-in: answers as
    OPNsense 26.7 gives them (tools/fixtures) pass, an answer that is not what they read fails, a service not
    running, or not on this firewall, passes, and so does an OpenVPN instance that does not answer;
  - an action configd gave no answer to - configd away or restarting, the action's program ended with an error, no
    answer in time - is no answer of the check's, and the page's own reader is as before after it;
  - an action the disconnect needs that configd no longer has fails, of a service this firewall uses alone;
  - others-read, a warning, the same for IPsec and WireGuard;
  - in use where a zone is on or an OpenVPN server is there;
  - disconnect.py refuses while the disconnect is off, and goes on when it is back.

    python3 tools/test-selfcheck.py
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'src', 'opnsense', 'scripts', 'whoisonline'))
import disconnect                                                        # noqa: E402
import selfcheck                                                         # noqa: E402
import selfcheck_core as core                                            # noqa: E402
import sessions                                                          # noqa: E402

FAILED = []
WORK = tempfile.mkdtemp(prefix='whoisonline-selfcheck-')


def ok(cond, what):
    print('%s %s' % ('ok  ' if cond else 'FAIL', what))
    if not cond:
        FAILED.append(what)


def fixture(name):
    with open(os.path.join(ROOT, 'tools', 'fixtures', name), encoding='utf-8') as handle:
        return handle.read()


ZONE = '<OPNsense><captiveportal><zones><zone><enabled>%s</enabled><zoneid>0</zoneid></zone></zones></captiveportal>%s</OPNsense>'
SERVER = '<OpenVPN><Instances><Instance uuid="11111111-1111-4111-8111-111111111111"><role>server</role></Instance></Instances></OpenVPN>'
sessions.CONFIG = os.path.join(WORK, 'config.xml')


def configured(zone='1', server=SERVER, text=None):
    with open(sessions.CONFIG, 'w', encoding='utf-8') as handle:
        handle.write('<opnsense>%s</opnsense>' % (ZONE % (zone, server)) if text is None else text)


SOUND = {'captiveportal status': 'captiveportal is running as pid 4711.\n',
         'captiveportal list_clients': fixture('portal-list-clients.json'),
         'openvpn connections client,server': fixture('openvpn-connections.json'),
         'ipsec list status': fixture('ipsec-list-status.json'), 'wireguard show': fixture('wireguard-show.json')}
answers, asked_for = dict(SOUND), []


def run(argv, timeout=60, **kw):
    assert argv[:3] == [core.CONFIGCTL, '-w', str(selfcheck.SOCKET_WAIT)], argv
    words = ' '.join(argv[3:]).strip()
    asked_for.append(words)
    said = answers[words]
    if isinstance(said, Exception):
        raise said
    if isinstance(said, tuple):
        return subprocess.CompletedProcess(argv, *said)
    return subprocess.CompletedProcess(argv, 0, said, '')


def looked(check):
    try:
        return check()
    except core.Unlooked as e:
        return ('no answer', str(e))


core.run = run
ACTIONS = {'captiveportal': {'list_clients': True, 'disconnect': True}, 'openvpn': {'connections': True, 'kill': True}}
core.actions = lambda root=None: ACTIONS
page = sessions.configctl
configured()
ok([looked(c) for c in (selfcheck.portal_read, selfcheck.openvpn_read, selfcheck.others_read)] == ['', '', ''],
   'every source\'s answers, as OPNsense 26.7 gives them, read: all pass')
answers['captiveportal list_clients'] = '{"rows": "not a list"}'
ok(selfcheck.portal_read().startswith('portal: unreadable'), 'the portal\'s answer not read as the table reads it: fails')
answers['captiveportal status'] = 'captiveportal: up since 09:00\n'
ok(selfcheck.portal_read().startswith('portal: status - captiveportal: up'), 'its status in other words than those read: fails')
answers.update(SOUND, **{'captiveportal status': 'captiveportal is not running.\n'})
ok(selfcheck.portal_read() == '', 'the portal stopped: passes')
answers['openvpn connections client,server'] = 'garbage'
ok(selfcheck.openvpn_read().startswith('openvpn: unreadable'), 'OpenVPN\'s not read: fails')
answers['openvpn connections client,server'] = json.dumps({'server': {'11111111-1111-4111-8111-111111111111': {'status': 'failed'}}})
ok(selfcheck.openvpn_read() == '', 'an OpenVPN server that does not answer, stopped or starting: read, passes')
answers['wireguard show'] = '[]'
ok('wireguard: unreadable' in selfcheck.others_read(), 'WireGuard\'s not read: the warning says so')

answers.update(SOUND)
for said, what in (((255, '', 'configd socket missing (@/var/run/configd.socket)\n'), 'configd not running'),
                   ('', 'configd ended before it answered'),
                   ('Execute error\n', 'the action\'s own program ended with an error'),
                   (subprocess.TimeoutExpired('configctl', 40), 'no answer in time')):
    answers['captiveportal list_clients'] = answers['openvpn connections client,server'] = said
    got = [looked(selfcheck.portal_read), looked(selfcheck.openvpn_read)]
    ok([g[0] for g in got] == ['no answer', 'no answer'], '%s: no answer, and no failure (%s)' % (what, got[0][1] if got[0] else ''))
ok(sessions.configctl is page, 'and the page\'s own reader is as before after each')

answers.update(SOUND)
for command, check, other in (('captiveportal disconnect', selfcheck.portal_read, selfcheck.openvpn_read),
                              ('openvpn kill', selfcheck.openvpn_read, selfcheck.portal_read)):
    kind, word = command.split()
    del ACTIONS[kind][word]
    ok(check() == 'no such configd action: %s' % command and other() == '',
       '%s gone from OPNsense fails, and leaves the other service\'s check' % command)
    if kind == 'captiveportal':
        configured(zone='0')
    else:
        configured(server='')
    ok(check() == '', 'and where this firewall does not use the service, it passes')
    configured()
    ACTIONS[kind][word] = True

for zone, server, want in (('1', '', True), ('0', SERVER, True), ('0', '', False)):
    configured(zone, server)
    ok(selfcheck.in_use() == {'disconnect': want}, 'in use: zone %s, OpenVPN server %s' % (zone, bool(server)))
del asked_for[:]
ok(selfcheck.portal_read() == selfcheck.openvpn_read() == '' and not asked_for, 'with neither, nothing is asked')
configured(text='<opnsense><OPNsense>')
told = [looked(c) for c in (selfcheck.portal_read, selfcheck.openvpn_read, selfcheck.in_use)]
ok(all(isinstance(t, tuple) and 'cannot be read' in t[1] for t in told), 'a configuration cut short: no answer, and not taken for nothing in use')

part_of = {cid: part for cid, part, _f, _e in core.CHECKS}
ok(part_of == {'portal-read': 'disconnect', 'openvpn-read': 'disconnect', 'others-read': None},
   'the portal\'s and OpenVPN\'s are the disconnect\'s, the others a warning')

record = os.path.join(WORK, 'selfcheck.json')
json.dump({'off': {'disconnect': {'since': 1}}}, open(record, 'w'))
os.environ['SELFCHECK_RECORD'] = record
asked = []
disconnect.portal = lambda zone, session: asked.append((zone, session)) or {'status': 'gone'}
printed = []
disconnect.print = lambda *a, **k: printed.append(a[0])
disconnect.main(['portal', '0', 'abc'])
ok(asked == [] and json.loads(printed[-1]) == {'status': 'refused', 'why': 'selfcheck'},
   'disconnect.py refuses while the disconnect is off')
os.environ['SELFCHECK_RECORD'] = ''
disconnect.main(['portal', '0', 'abc'])
ok(asked == [('0', 'abc')] and json.loads(printed[-1]) == {'status': 'gone'}, 'back on, it disconnects')
del disconnect.print

shutil.rmtree(WORK, ignore_errors=True)
print('%d failed' % len(FAILED) if FAILED else 'all passed')
sys.exit(1 if FAILED else 0)

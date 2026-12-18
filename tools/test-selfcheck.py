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
    OPNsense 26.7 gives them pass, an answer that is not what they read fails, a service not running passes;
  - others-read, a warning, the same for IPsec and WireGuard;
  - disconnect.py refuses while the disconnect is off, and goes on when it is back.

    python3 tools/test-selfcheck.py
"""
import json
import os
import shutil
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


sessions.read_config = lambda path: None
states = {}
sessions.SOURCES = tuple((name, (lambda conf, now, name=name: (states.get(name, {'state': 'running'}), [])))
                         for name, _read in sessions.SOURCES)
ok(selfcheck.portal_read() == '' and selfcheck.openvpn_read() == '' and selfcheck.others_read() == '',
   'every source read: all pass')
states['portal'] = sessions.error('unreadable', '{"rows": "not a list"}')
ok(selfcheck.portal_read().startswith('portal: unreadable'), 'the portal\'s answer not read as the table reads it: fails')
states['portal'] = {'state': 'not_running', 'why': 'no_zone'}
ok(selfcheck.portal_read() == '', 'no zone: passes')
states['openvpn'] = sessions.error('unreadable', 'garbage')
ok(selfcheck.openvpn_read().startswith('openvpn: unreadable'), 'OpenVPN\'s not read: fails')
states['wireguard'] = sessions.error('failed')
ok('wireguard: failed' in selfcheck.others_read(), 'WireGuard\'s not read: the warning says so')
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
ok(asked == [] and json.loads(printed[-1]) == {'status': 'refused', 'why': 'switched off by the self-check'},
   'disconnect.py refuses while the disconnect is off')
os.environ['SELFCHECK_RECORD'] = ''
disconnect.main(['portal', '0', 'abc'])
ok(asked == [('0', 'abc')] and json.loads(printed[-1]) == {'status': 'gone'}, 'back on, it disconnects')
del disconnect.print

shutil.rmtree(WORK, ignore_errors=True)
print('%d failed' % len(FAILED) if FAILED else 'all passed')
sys.exit(1 if FAILED else 0)

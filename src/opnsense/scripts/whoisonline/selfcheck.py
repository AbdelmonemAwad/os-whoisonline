#!/usr/local/bin/python3
# SPDX-License-Identifier: BSD-2-Clause
# Copyright (c) 2026 Abdelmonem Awad <eg2@live.com>
# Origin: os-whoisonline (https://github.com/AbdelmonemAwad/os-whoisonline). These lines bind every
# copy of this file and every work made from it or from any part of it, whole or in excerpt: a port,
# a translation into any human or programming language, a rewording, a restructuring or a rewrite,
# and anything an automated system - a machine-learning model, a code or text generator - produces
# with this file or any part of it as its input. Each such work keeps these lines and the
# BSD-2-Clause licence text, as the licence's first condition requires. Removing, shortening or
# rewording these lines, or presenting such a work without them, infringes the author's copyright.
"""Who Is Online's self-check: what is its own. The common part - when it runs, the contract read on this
firewall, the safe mode, the record - is selfcheck_core.py, written here by os-xgs-npu's
tools/selfcheck/generate.py from selfcheck.json (os-xgs-npu's docs/selfcheck.md).

    selfcheck.py [--after boot|update|install|recheck] [--wait] [--status]

THE PART. "disconnect": the page's disconnect (disconnect.py) - a captive portal session through the portal's
own action, an OpenVPN client through OpenVPN's. It ends what the service lists now, read as the table reads
it; an answer read wrongly is another person's session ended. Off, disconnect.py refuses, and says why; the
table is still read and shown, its own errors there for the owner to see.

ITS CHECKS, beside the common one (opnsense, a warning):
  portal-read    where a zone of the captive portal is on: the configd actions its sessions are listed and
                 ended by still there, and its answers read as sessions.portal() reads them - no answer it
                 could not read
  openvpn-read   where this firewall has an OpenVPN server: the same of OpenVPN's, by sessions.openvpn()
  others-read    IPsec's and WireGuard's, which have no disconnect: a warning

An action that gave no answer - configd restarting, its program ended with an error, a library of that
program's away - says nothing of how an answer is read, and a disconnect that meets it ends nobody's session: no
answer of the check's either, and nothing is switched. A service's own word that it did not answer, an OpenVPN
instance stopped, was read.

Never fails its caller: prints one JSON object and exits 0 (selfcheck_core.main()).
"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import selfcheck_core as core                                            # noqa: E402

sessions = core.own('sessions')

SOCKET_WAIT = 10                # seconds configctl waits for configd's socket: a restart's gap
NO_ANSWER = ('', 'Execute error')               # what configctl prints where configd, or the action's program, gave none


def asked(*args):
    """In place of sessions.configctl() while a check reads: what an action printed, and no answer of the check's
    where there was none."""
    ran = core.look([core.CONFIGCTL, '-w', str(SOCKET_WAIT)] + list(args), timeout=SOCKET_WAIT + sessions.TIMEOUT)
    printed = ran.stdout or ''
    if printed.strip() in NO_ANSWER:
        why = printed.strip() or ' '.join((ran.stderr or '').split())[:200] or 'configd gave none'
        raise core.Unlooked('no answer to %s: %s' % (' '.join(args).strip(), why))
    return printed, None


def read(source, conf):
    """'' where the source's answers were read, or what sessions.py said of one it could not read. "failed" is the
    service's own word, read as such: no instance of it answered."""
    page, sessions.configctl = sessions.configctl, asked
    try:
        state, _rows = dict(sessions.SOURCES)[source](conf, int(time.time()))
    finally:
        sessions.configctl = page
    if state.get('state') == 'error' and state.get('why') != 'failed':
        return '%s: %s%s' % (source, state.get('why'), (' - ' + state['text']) if state.get('text') else '')
    return ''


def gone(*commands):
    """'' where configd still has each of these actions, else those it has not."""
    tree = core.actions()
    missing = [command for command in commands if not core.action(tree, command)]
    return 'no such configd action: %s' % ', '.join(missing) if missing else ''


@core.check('portal-read', 'disconnect')
def portal_read():
    conf = core.config(sessions.CONFIG)
    if not sessions.zones_on(conf):
        return ''
    return gone('captiveportal list_clients', 'captiveportal disconnect') or read('portal', conf)


@core.check('openvpn-read', 'disconnect')
def openvpn_read():
    conf = core.config(sessions.CONFIG)
    if not sessions.server_ids(conf):
        return ''
    return gone('openvpn connections', 'openvpn kill') or read('openvpn', conf)


@core.check('others-read', None)
def others_read():
    conf = core.config(sessions.CONFIG)
    return '; '.join(r for r in (read('ipsec', conf), read('wireguard', conf)) if r)


def in_use():
    """The disconnect is in use where a service that has one is: a zone of the captive portal on, or an OpenVPN
    server."""
    conf = core.config(sessions.CONFIG)
    return {'disconnect': bool(sessions.zones_on(conf) or sessions.server_ids(conf))}


if __name__ == '__main__':
    sys.exit(core.main(sys.argv[1:], sys.modules[__name__]))

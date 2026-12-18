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

ITS CHECKS, beside the common one (opnsense-disconnect):
  portal-read    the captive portal's answers read as sessions.portal() reads them: no error of an answer it
                 could not read
  openvpn-read   OpenVPN's, as sessions.openvpn() reads them
  others-read    IPsec's and WireGuard's, which have no disconnect: a warning

Never fails its caller: prints one JSON object and exits 0 (selfcheck_core.main()).
"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import selfcheck_core as core                                            # noqa: E402
import sessions                                                          # noqa: E402


def read(source):
    """'' where the source's answers were read, or what sessions.py said of one it could not read."""
    conf = sessions.read_config(sessions.CONFIG)
    state, _rows = dict(sessions.SOURCES)[source](conf, int(time.time()))
    if state.get('state') == 'error':
        return '%s: %s%s' % (source, state.get('why'), (' - ' + state['text']) if state.get('text') else '')
    return ''


@core.check('portal-read', 'disconnect')
def portal_read():
    return read('portal')


@core.check('openvpn-read', 'disconnect')
def openvpn_read():
    return read('openvpn')


@core.check('others-read', None)
def others_read():
    return '; '.join(r for r in (read('ipsec'), read('wireguard')) if r)


if __name__ == '__main__':
    sys.exit(core.main(sys.argv[1:], sys.modules[__name__]))

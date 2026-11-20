#!/usr/local/bin/python3
#-
# SPDX-License-Identifier: BSD-2-Clause
# Copyright (c) 2026 Abdelmonem Awad <eg2@live.com>
#
"""One session disconnected from the page (configd's `whoisonline disconnect`), through the service's own
action, as settled point 6 has it: a captive portal session or an OpenVPN client. IPsec's own disconnect
ends a whole connection - every road warrior on it - and WireGuard has none, so neither has the button.

    disconnect.py portal <zone> <session id>
        the portal's own `captiveportal disconnect <session id> Admin-Reset`, as its Sessions page sends
    disconnect.py openvpn <instance> <real address>
        OpenVPN's own `openvpn kill <instance> <real address>`, then by the client's common name where
        OpenVPN does not find that address, as OPNsense's Connection Status page does

Only a session the service lists now, in that zone or instance, is disconnected: the page's row names it,
and what reaches the service's action is what the service itself listed, never the page's text.

THE CUT, WHERE THE PORTAL'S CLIENTS RUN IN HARDWARE. The portal's own disconnect takes the session's
address out of the zone's pf table and kills its states there and then (lib/pf.py, remove_from_table);
an address the session roamed to goes at its background process's next round, every 5 s. A connection
the coprocessor forwards outlives its pf state: os-xgs-npu's cp_users.py takes the session's connections
out of hardware at its next pass, every 2 s. So where os-xgs-npu is installed, this cuts first, then:
its hwdrop.drop_addresses() for every address of the session, which with XGS: Settings' "Cut in
hardware" on drops each connection with an end there on the coprocessor at once, both ways (with it off,
none) - os-xgs-npu's hwdrop.py loaded from its installed place, not copied, HW_DEADLINE seconds for it
in a thread of its own, as os-blocklists' cut.py and os-quota have it; then the portal's own disconnect;
then, once the zone's table holds none of the session's addresses - waited for a second at a time, WAIT
seconds at most - what the coprocessor dropped is handed back (hwdrop.release_addresses()): back with the
host, pf has no state for it and the zone no longer lets the address through, so pf decides its frames
as a new connection's, and the portal's own rules turn it away. The reason for the drop has ended there:
nothing is left dropped on the coprocessor for an address the zone may let through again. An address
still in the table at the end is not handed back, and the answer and the log name it.

No other pf state is killed here: the portal's own action kills its address's, as its page's disconnect
does. OpenVPN's clients are not put in hardware - by os-xgs-npu's source a tunnel's interface is no way
out the coprocessor can send by, on either appliance (exec-new-p0/os-whoisonline-p0.md, Q4; not measured
yet) - so OpenVPN's kill is all there is to its disconnect. Nothing is kept; what was done goes to the system log, and the answer is one JSON
object, exit status 0.
"""
import importlib.util
import ipaddress
import json
import os
import re
import subprocess
import sys
import syslog
import threading
import time

CONFIGCTL = '/usr/local/sbin/configctl'
PFCTL = '/sbin/pfctl'
XGS = '/usr/local/opnsense/scripts/xgs'          # os-xgs-npu's scripts: there when it is installed
HWDROP = os.path.join(XGS, 'hwdrop.py')
TIMEOUT = 30            # seconds one of OPNsense's actions may take
HW_DEADLINE = 5         # seconds a hardware step may take; then the disconnect goes on without it
WAIT = 15               # seconds the portal has to take the session's addresses out of the zone's table
STEP = 1                # seconds between two looks at the table
UNKNOWN = 'unknown'     # how many a hardware step dropped or handed back, when it was left or failed
TABLE = '__captiveportal_zone_%s'                # the portal's table of a zone (lib/pf.py)
# A session's id as the portal makes it - sixteen random bytes in base64 (lib/db.py, add_client) - and a
# zone's number (0 to 19 in the portal's model); an instance's id - its uuid, or a legacy server's vpnid -
# and a client's real address as OpenVPN prints it (ip:port): one word, no quote or backslash, as it goes
# into OpenVPN's management command `kill <address>`. Each is matched whole, and against what the
# service lists.
SESSION = re.compile(r'[A-Za-z0-9+/=]{1,64}')
ZONE = re.compile(r'[0-9]{1,3}')
INSTANCE = re.compile(r'[A-Za-z0-9-]{1,64}')
REAL = re.compile(r'[^\s\'"\\]{1,128}')
_left = []              # the hardware steps left at their deadline, while they still run


def say(message):
    """A line in the system log, as the plugin's own."""
    try:
        syslog.openlog('whoisonline', syslog.LOG_PID, syslog.LOG_DAEMON)
        syslog.syslog(syslog.LOG_NOTICE, message)
    except Exception:
        pass


def configctl(*args):
    """What an action printed, or None when it could not be asked."""
    try:
        done = subprocess.run([CONFIGCTL] + list(args), capture_output=True, text=True, errors='replace',
                              timeout=TIMEOUT)
    except (OSError, subprocess.SubprocessError):
        return None
    return done.stdout or ''


def parse(text):
    try:
        return json.loads(text)
    except (TypeError, ValueError):
        return None


def text(value):
    if value is None or isinstance(value, (dict, list)):
        return ''
    return str(value).strip()


def printable(value):
    """A value that may go into a service's command: one line, no control character."""
    return bool(value) and all(c.isprintable() for c in value) and len(value) <= 128


# --- the hardware step: os-xgs-npu's hwdrop, as os-blocklists' cut.py and os-quota load and bound it ----

def hwdrop(path, note):
    """os-xgs-npu's hwdrop module, loaded from its installed place (path) and not copied; None when it is
    not there or does not load. hwdrop puts its own folder first on the module search path to import its
    flows.py; the path is put back as it was once it has loaded."""
    if not path or not os.path.isfile(path):
        return None
    saved = list(sys.path)
    try:
        spec = importlib.util.spec_from_file_location('xgs_hwdrop', path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    except Exception as exc:
        note('os-xgs-npu\'s hwdrop.py could not be loaded, nothing done in hardware: %s' % exc)
        return None
    finally:
        sys.path[:] = saved


class HardwareLate(Exception):
    """The hardware step's time is up: raised to within()'s caller at the deadline, and in the step itself
    at its next `in` test (Until), which ends it there."""


class HardwareBusy(HardwareLate):
    """A hardware step left at its deadline still runs: no second one is started beside it."""


class Until:
    """A collection whose `in` test is `inner`'s until `stop` is set, and raises HardwareLate after.
    hwdrop asks it once for each end of each connection of the flow table, between two calls of the
    driver, and lets HardwareLate through: a step left at its deadline writes nothing after it and ends at
    its next connection - hwdrop's paging generator closed on the way out, whose `finally` puts the page
    place it shares with the other readers back to 0 and lets the flow-table lock go."""

    def __init__(self, inner, stop):
        self.inner, self.stop = inner, stop

    def __contains__(self, item):
        if self.stop.is_set():
            raise HardwareLate()
        return item in self.inner

    def __iter__(self):
        return iter(self.inner)

    def __len__(self):
        return len(self.inner)


def within(seconds, what, *args):
    """what(stop, *args) in a thread of its own, waited for `seconds` and no longer: its result, or a
    RuntimeError with the text of what it raised; HardwareLate at the deadline, `stop` set for it. The
    thread is a daemon: left at its deadline it ends at its next Until test, at the end of the driver call
    it is in, or with this process - and as long as it runs no other is started (HardwareBusy). No signal
    and no timer: os-blocklists' first deadline, a real-time timer in the main thread, fired in hwdrop's
    paging and held the pf cut behind a sysctl."""
    _left[:] = [t for t in _left if t.is_alive()]
    if _left:
        raise HardwareBusy()
    stop = threading.Event()
    done = {}

    def step():
        try:
            done['value'] = what(stop, *args)
        except HardwareLate:
            pass                # stopped at its deadline: the caller has gone on
        except Exception as exc:        # only its text: what it held is let go here, in this thread
            done['error'] = '%s: %s' % (type(exc).__name__, exc)

    worker = threading.Thread(target=step, name='whoisonline-hwdrop', daemon=True)
    worker.start()
    worker.join(seconds)
    if worker.is_alive():
        stop.set()
        _left.append(worker)
        raise HardwareLate()
    if 'error' in done:
        raise RuntimeError(done['error'])
    return done.get('value')


def ends(addresses):
    """The addresses as hwdrop writes a connection's ends - str(ipaddress.ip_address(...)), IPv6 in its
    short form - and none that is not an address."""
    out = set()
    for a in addresses:
        try:
            out.add(str(ipaddress.ip_address(a)))
        except ValueError:
            continue
    return out


def drop_in_hardware(addresses, path, note):
    """Every connection with an end among addresses dropped on the coprocessor: how many hwdrop took DROP
    for - 0 with "Cut in hardware" off, which hwdrop asks itself; UNKNOWN when the step was left at its
    deadline or failed, as some may have been dropped by then; None without hwdrop.py, or one that does
    not load."""
    hw = hwdrop(path, note)
    if hw is None:
        return None
    match = ends(addresses)
    try:
        return int(within(HW_DEADLINE, lambda stop: hw.drop_addresses(Until(match, stop))) or 0)
    except HardwareBusy:
        note('the cut in hardware: a step left at its deadline still runs, none started beside it; how many '
             'were dropped is not known, the disconnect goes on')
    except HardwareLate:
        note('the cut in hardware took more than %d s: left there, how many were dropped is not known, the '
             'disconnect goes on' % HW_DEADLINE)
    except Exception as exc:        # hwdrop says it never raises; a disconnect is not stopped by it if it does
        note('the cut in hardware failed, how many were dropped is not known, the disconnect goes on: %s' % exc)
    return UNKNOWN


def named(addresses, most=5):
    addresses = list(addresses)
    more = len(addresses) - most
    return ', '.join(addresses[:most]) + (' and %d more' % more if more > 0 else '')


def release_in_hardware(addresses, path, note):
    """Every connection with an end among addresses handed back to the host by hwdrop: how many the
    driver handed back; UNKNOWN when the step was left at its deadline or failed; None without hwdrop.py,
    one that does not load, or one older than its release_addresses. Nothing is kept to try again: no
    later run follows a disconnect, and what note() is told is what is true then."""
    hw = hwdrop(path, note)
    if hw is None or not hasattr(hw, 'release_addresses'):
        return None
    match = ends(addresses)
    then = ('the connections of %s that the coprocessor dropped and this did not hand back stay dropped there '
            'until os-xgs-npu takes the session\'s out of hardware or their senders stop - XGS: Offloaded '
            'Flows\' Return to host frees them' % named(sorted(match)))
    try:
        return int(within(HW_DEADLINE, lambda stop: hw.release_addresses(Until(match, stop))) or 0)
    except HardwareBusy:
        note('the hand-back from hardware: a step left at its deadline still runs, none started beside it; '
             + then)
    except HardwareLate:
        note('the hand-back from hardware took more than %d s and was left there; %s' % (HW_DEADLINE, then))
    except Exception as exc:        # hwdrop says it never raises; nothing here is stopped by it if it does
        note('the hand-back from hardware failed (%s); %s' % (exc, then))
    return UNKNOWN


# --- the two services --------------------------------------------------------------------------------------

def in_table(zone):
    """The addresses the zone's pf table holds now; an empty set when pf has no such table."""
    try:
        done = subprocess.run([PFCTL, '-t', TABLE % zone, '-T', 'show'], capture_output=True, text=True,
                              errors='replace', timeout=TIMEOUT)
    except (OSError, subprocess.SubprocessError):
        return set()
    if done.returncode != 0:
        return set()
    return ends(line.strip() for line in (done.stdout or '').splitlines() if line.strip())


def still_listed(zone, addresses, wait=None):
    """Of addresses, those the zone's table still holds once it holds none of them, or after `wait`
    seconds, looked at a second at a time."""
    wait = WAIT if wait is None else wait
    want = ends(addresses)
    until = time.monotonic() + wait
    while True:
        left = want & in_table(zone)
        if not left or time.monotonic() >= until:
            return sorted(left)
        time.sleep(STEP)


def portal(zone, session):
    if not ZONE.fullmatch(zone) or not SESSION.fullmatch(session):
        return {'status': 'refused', 'why': 'not a session the portal makes'}
    listed = parse(configctl('captiveportal', 'list_clients', zone))
    if not isinstance(listed, list):
        return {'status': 'failed', 'why': 'the portal\'s sessions could not be read'}
    found = next((c for c in listed if isinstance(c, dict) and text(c.get('sessionId')) == session
                  and text(c.get('zoneid')) == zone), None)
    if found is None:
        return {'status': 'gone'}
    address = text(found.get('ipAddress'))
    addresses = sorted(ends([address] + [text(a) for a in found.get('ipAddresses') or []]))
    notes = []

    def note(message):
        notes.append(message)
        say('Who Is Online: ' + message)

    dropped = drop_in_hardware(addresses, HWDROP, note) if os.path.isdir(XGS) and addresses else None
    answer = parse(configctl('captiveportal', 'disconnect', session, 'Admin-Reset'))
    # The portal's answer for a session it no longer has: its terminateCause stays UNKNOWN (disconnect.py).
    if not isinstance(answer, dict) or answer.get('terminateCause') == 'UNKNOWN':
        # Not disconnected here - the portal did not answer, or the session had gone in between and its
        # address may be another session's by now: what the coprocessor dropped goes back at once.
        out = {'status': 'gone' if isinstance(answer, dict) else 'failed', 'notes': notes}
        if dropped is not None:
            out['dropped'] = dropped
            out['released'] = release_in_hardware(addresses, HWDROP, note)
        if not isinstance(answer, dict):
            out['why'] = 'the portal did not answer'
            note('the portal did not answer the disconnect of the session at %s (zone %s)'
                 % (named(addresses) or 'no address', zone))
        return out
    left = still_listed(zone, addresses) if addresses else []
    released = None
    if dropped is not None:
        back = [a for a in addresses if a not in left]
        released = release_in_hardware(back, HWDROP, note) if back else 0
    if left:
        note('%s still in the portal\'s table of zone %s after %d s: not handed back from hardware'
             % (named(left), zone, WAIT))
    out = {'status': 'disconnected', 'left': left, 'notes': notes}
    line = 'the portal session at %s (zone %s) disconnected' % (named(addresses) or 'no address', zone)
    if dropped is not None:
        out['dropped'] = dropped
        out['released'] = released
        line += ', %s connection(s) dropped in hardware first, %s handed back' % (dropped, released)
    say('Who Is Online: ' + line)
    return out


def openvpn(instance, real):
    if not INSTANCE.fullmatch(instance) or not REAL.fullmatch(real):
        return {'status': 'refused', 'why': 'not a client OpenVPN lists'}
    data = parse(configctl('openvpn', 'connections', 'client,server'))
    servers = data.get('server') if isinstance(data, dict) and isinstance(data.get('server'), dict) else None
    if servers is None:
        return {'status': 'failed', 'why': 'OpenVPN\'s sessions could not be read'}
    inst = servers.get(instance)
    clients = inst.get('client_list') if isinstance(inst, dict) else None
    found = next((c for c in clients or [] if isinstance(c, dict) and text(c.get('real_address')) == real), None)
    if found is None:
        return {'status': 'gone'}
    answer = parse(configctl('openvpn', 'kill', instance, real))
    status = answer.get('status') if isinstance(answer, dict) else None
    cn = text(found.get('common_name'))
    if status == 'not_found' and printable(cn):
        # as OPNsense's Connection Status page: by the common name where OpenVPN does not take the address
        answer = parse(configctl('openvpn', 'kill', instance, cn))
        status = answer.get('status') if isinstance(answer, dict) else None
    if status == 'killed':
        say('Who Is Online: the OpenVPN client at %s disconnected (instance %s)' % (real, instance))
        return {'status': 'disconnected'}
    if status in ('not_found', 'server_not_found'):
        return {'status': 'gone'}
    return {'status': 'failed', 'why': 'OpenVPN did not answer the kill'}


def main(argv):
    try:
        if len(argv) == 3 and argv[0] == 'portal':
            out = portal(argv[1], argv[2])
        elif len(argv) == 3 and argv[0] == 'openvpn':
            out = openvpn(argv[1], argv[2])
        else:
            out = {'status': 'refused', 'why': 'portal <zone> <session> or openvpn <instance> <real address>'}
    except Exception as exc:        # never fail the caller: configd, the page
        out = {'status': 'failed', 'why': type(exc).__name__}
    print(json.dumps(out, sort_keys=True))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))

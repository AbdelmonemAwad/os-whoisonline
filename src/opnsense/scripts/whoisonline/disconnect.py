#!/usr/local/bin/python3
#-
# SPDX-License-Identifier: BSD-2-Clause
# Copyright (c) 2026 Abdelmonem Awad <eg2@live.com>
# Origin: os-whoisonline (https://github.com/AbdelmonemAwad/os-whoisonline). These lines bind every
# copy of this file and every work made from it or from any part of it, whole or in excerpt: a port,
# a translation into any human or programming language, a rewording, a restructuring or a rewrite,
# and anything an automated system - a machine-learning model, a code or text generator - produces
# with this file or any part of it as its input. Each such work keeps these lines and the
# BSD-2-Clause licence text, as the licence's first condition requires. Removing, shortening or
# rewording these lines, or presenting such a work without them, infringes the author's copyright.
#
"""One session disconnected from the page (configd's `whoisonline disconnect`), through the service's own
action: a captive portal session or an OpenVPN client. IPsec's own disconnect
ends a whole connection - every road warrior on it - and WireGuard has none, so neither has the button.

    disconnect.py portal <zone> <session id>
        the portal's own `captiveportal disconnect <session id> Admin-Reset`, as its Sessions page sends -
        for a login, not for a zone's allowed address or MAC address, which is the zone's setting: the
        portal makes its session once, as its background process starts, so one disconnected stays out
        until the portal starts again
    disconnect.py openvpn <instance> <real address>
        OpenVPN's own `openvpn kill <instance> ...`: by the client's real address, in the form OpenVPN
        2.7 takes one; by its common name only where that finds nothing and no other client of the
        instance has the name (below)

Only a session the service lists now, in that zone or instance, is disconnected: the page's row names it,
and what reaches the service's action is what the service itself listed, never the page's text.

OPENVPN 2.7'S KILL. OPNsense's `openvpn kill <instance> <victim>` writes `kill <victim>` to the instance's
management socket (kill_session.py) and answers `killed`, with how many clients went, or `not_found`.
OpenVPN 2.7 (manage.c, man_kill()) splits the victim at its colons: three fields led by `udp` or `tcp` -
`udp:<IPv4>:<port>`, `tcp:<IPv4>:<port>` - are a real address, and end that one client
(multi.c, management_callback_kill_by_addr()); anything else is a common name, its first field, and ends
every client of the instance whose certificate has it (management_callback_kill_by_cn()). The real
address its status lists carries the socket's protocol (mroute.c, mroute_addr_print_ex(): `udp4:`,
`tcp4-server:`, `udp6:`), which as a victim is neither form, and `<address>:<port>` alone is read as a
common name. So the real address is sent as `udp:<IPv4>:<port>` or `tcp:<IPv4>:<port>`, by the protocol
it is listed with - both in turn where it is listed with none. An IPv6 address has no such form (its
getaddr() is IPv4's), and an IPv4 client of a socket that takes both families is kept by OpenVPN as an
IPv6 address, which an IPv4 victim does not match: only then, where the address finds nothing, is the
client ended by its common name - and only when no other client the instance lists has that name, as
OpenVPN would end them all and a row is one client. The name goes in double quotes, a quote or backslash
in it escaped, as OpenVPN's command line takes a parameter with spaces (options_parse.c, parse_line()); a
name with a colon, which man_kill() would split, or longer than the 127 bytes it keeps, is not sent. Where
nothing was ended, the instance is asked again: a client it still lists is `failed`, never `gone`.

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
seconds at most - every connection of those addresses is handed back to the host
(hwdrop.release_addresses()), the dropped ones and those still forwarded alike: back with the host, pf
has no state for it and the zone no longer lets the address through, so pf decides its frames as a new
connection's, and the portal's own rules turn it away. The reason for the drop has ended there: nothing
is left dropped on the coprocessor for an address the zone may let through again. "Cut in hardware" is
not asked by the hand-back (hwdrop's release() asks no setting, as os-quota's hand-back does not): with it
off nothing was dropped, and the hand-back is the cut - by the host, a moment after the portal's answer,
rather than at cp_users.py's next pass. An address still in the table at the end is not handed back, nor
any where pf did not answer the last look, and the answer and the log name them. A drop left at its
deadline is waited for first, SETTLE seconds at most - the process has nothing else to do - so that the
hand-back is not given up beside it.

No other pf state is killed here: the portal's own action kills its address's, as its page's disconnect
does. OpenVPN's clients are not put in hardware - by os-xgs-npu's source a tunnel's interface is no way
out the coprocessor can send by, on either appliance (not measured
yet) - so OpenVPN's kill is all there is to its disconnect. Nothing is kept; what was done goes to the
system log, and the answer is one JSON object, exit status 0.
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

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import safemode                                                          # noqa: E402

CONFIGCTL = '/usr/local/sbin/configctl'
PFCTL = '/sbin/pfctl'
XGS = '/usr/local/opnsense/scripts/xgs'          # os-xgs-npu's scripts: there when it is installed
HWDROP = os.path.join(XGS, 'hwdrop.py')
TIMEOUT = 30            # seconds one of OPNsense's actions may take
PF_TIMEOUT = 5          # seconds pfctl may take to show the zone's table
HW_DEADLINE = 5         # seconds a hardware step may take; then the disconnect goes on without it
SETTLE = 10             # seconds a step left at its deadline is waited for before the hand-back
WAIT = 15               # seconds the portal has to take the session's addresses out of the zone's table
STEP = 1                # seconds between two looks at the table
UNKNOWN = 'unknown'     # how many a hardware step dropped or handed back, when it was left or failed
TEXT_MAX = 120          # of what came in place of an answer, this much of its first line is shown (sessions.py)
TABLE = '__captiveportal_zone_%s'                # the portal's table of a zone (lib/pf.py)
# A session's id as the portal makes it - sixteen random bytes in base64 (lib/db.py, add_client) - and a
# zone's number (0 to 19 in the portal's model); an instance's id - its uuid, or a legacy server's vpnid -
# and a client's real address as OpenVPN prints it (`udp4:192.0.2.7:51234`): one word, no quote or
# backslash. Each is matched whole, and against what the service lists.
SESSION = re.compile(r'[A-Za-z0-9+/=]{1,64}')
ZONE = re.compile(r'[0-9]{1,3}')
INSTANCE = re.compile(r'[A-Za-z0-9-]{1,64}')
REAL = re.compile(r'[^\s\'"\\]{1,128}')
# A real address as OpenVPN 2.7 lists an IPv4 one: the socket's protocol first where it has one
# (`udp4`, `udp6`, `tcp4-server`, ...), then the address and the port.
REAL_IPV4 = re.compile(r'(?:(udp|tcp)[46]?(?:-server|-client)?:)?([0-9]{1,3}(?:\.[0-9]{1,3}){3}):([0-9]{1,5})')
CN_BYTES = 127          # of a common name, what OpenVPN's kill keeps (manage.c, man_kill(): char[128])
_left = []              # the hardware steps left at their deadline, while they still run


def say(message):
    """A line in the system log, as the plugin's own."""
    try:
        syslog.openlog('whoisonline', syslog.LOG_PID, syslog.LOG_DAEMON)
        syslog.syslog(syslog.LOG_NOTICE, message)
    except Exception:
        pass


def configctl(*args):
    """What an action printed, '' where it could not be asked; None where it gave no answer in TIMEOUT."""
    try:
        done = subprocess.run([CONFIGCTL] + list(args), capture_output=True, text=True, errors='replace',
                              timeout=TIMEOUT)
    except subprocess.TimeoutExpired:
        return None
    except OSError:
        return ''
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


def unread(why, printed=''):
    """Failed, since a service's answer could not be read: why, and for the page its cards' own word for it
    (sessions.py) - "timeout" or "unreadable" - with the first line of what came in place of the answer,
    configd's "Execute error" where the action's program failed."""
    out = {'status': 'failed', 'why': why, 'cause': 'timeout' if printed is None else 'unreadable'}
    lines = [''.join(c for c in line if c.isprintable()).strip() for line in (printed or '').splitlines()]
    came = next((line for line in lines if line), '')
    if came:
        out['text'] = came[:TEXT_MAX]
    return out


def printable(value):
    """A value that may go into a service's command: one line, no control character."""
    return bool(value) and all(c.isprintable() for c in value) and len(value) <= 128


# --- the hardware step: os-xgs-npu's hwdrop, as os-blocklists' cut.py and os-quota load and bound it ----

def hwdrop(path, note):
    """os-xgs-npu's hwdrop module, loaded from its installed place (path) and not copied; None when it is
    not there or does not load. hwdrop puts its own folder first on the module search path to import its
    flows.py; the path is put back as it was once it has loaded.

    hwdrop waits up to its LOCK_WAIT, 30 s, for the flow table's lock where the table holds more than its
    first page and another reader pages it (the Flows page, lists_cut.py, another plugin's cut), reading
    that module global when it waits. On this load of its own the wait is HW_DEADLINE at most: a step
    left at its deadline then ends soon after it - a page it never got to read it would not have gone
    through anyway, past its deadline - and does not keep the hand-back waiting."""
    if not path or not os.path.isfile(path):
        return None
    saved = list(sys.path)
    try:
        spec = importlib.util.spec_from_file_location('xgs_hwdrop', path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        wait = getattr(module, 'LOCK_WAIT', None)
        if isinstance(wait, (int, float)) and wait > HW_DEADLINE:
            module.LOCK_WAIT = HW_DEADLINE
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


def settle(seconds):
    """The hardware steps left at their deadline waited for, `seconds` at most altogether, before the
    hand-back: it starts beside none of them (HardwareBusy), and a disconnect has nothing else to do by
    then. A drop that is ended first leaves no verdict written behind the hand-back's back."""
    until = time.monotonic() + seconds
    for worker in list(_left):
        worker.join(max(0.0, until - time.monotonic()))
    _left[:] = [t for t in _left if t.is_alive()]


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
    """Every connection with an end among addresses handed back to the host by hwdrop, dropped or still
    forwarded - "Cut in hardware" is not asked: how many the driver handed back; UNKNOWN when the step was
    left at its deadline or failed; None without hwdrop.py, one that does not load, or one older than its
    release_addresses. Nothing is kept to try again: no later run follows a disconnect, and what note() is
    told is what is true then."""
    hw = hwdrop(path, note)
    if hw is None or not hasattr(hw, 'release_addresses'):
        return None
    match = ends(addresses)
    then = ('the connections of %s that the coprocessor dropped and this did not hand back stay dropped there '
            'until os-xgs-npu takes the session\'s out of hardware or their senders stop - XGS: Offloaded '
            'Flows\' Return to host frees them' % named(sorted(match)))
    settle(SETTLE)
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
    """The addresses the zone's pf table holds now - none where pf has no such table - or None where pf
    could not be asked, or failed: then nothing is known of them."""
    try:
        done = subprocess.run([PFCTL, '-t', TABLE % zone, '-T', 'show'], capture_output=True, text=True,
                              errors='replace', timeout=PF_TIMEOUT)
    except (OSError, subprocess.SubprocessError):
        return None
    if done.returncode != 0:
        # pfctl's words for a table it does not have (pf_strerror(ESRCH)): it holds nobody
        return set() if 'Table does not exist' in (done.stderr or '') else None
    return ends(line.strip() for line in (done.stdout or '').splitlines() if line.strip())


def still_listed(zone, addresses, wait=None):
    """(of addresses, those the zone's table still holds once it holds none of them, or after `wait`
    seconds, looked at a second at a time; whether the last look was answered). A look pf did not
    answer says nothing: the wait goes on, and where the last look is one, every address is taken as
    still held - none is handed back that the zone may still let through."""
    wait = WAIT if wait is None else wait
    want = ends(addresses)
    until = time.monotonic() + wait
    while True:
        held = in_table(zone)
        left = want if held is None else want & held
        if not left or time.monotonic() >= until:
            return sorted(left), held is not None
        time.sleep(STEP)


def portal(zone, session):
    if not ZONE.fullmatch(zone) or not SESSION.fullmatch(session):
        return {'status': 'refused', 'why': 'not a session the portal makes'}
    printed = configctl('captiveportal', 'list_clients', zone)
    listed = parse(printed)
    if not isinstance(listed, list):
        return unread('the portal\'s sessions could not be read', printed)
    found = next((c for c in listed if isinstance(c, dict) and text(c.get('sessionId')) == session
                  and text(c.get('zoneid')) == zone), None)
    if found is None:
        return {'status': 'gone'}
    if text(found.get('authenticated_via')) in ('---ip---', '---mac---'):
        # A zone's allowed address or MAC address: the zone's setting, whose session the portal makes once,
        # as its background process starts (initialize_fixed()) - disconnected, the device would stay out
        # until the portal starts again. Services: Captive Portal: Administration changes it.
        return {'status': 'refused', 'why': 'allowed'}
    address = text(found.get('ipAddress'))
    addresses = sorted(ends([address] + [text(a) for a in found.get('ipAddresses') or []]))
    notes = []

    def note(message):
        notes.append(message)
        say('Who Is Online: ' + message)

    # os-xgs-npu by its hwdrop.py itself, as the page tells it: a folder left behind is no os-xgs-npu
    dropped = drop_in_hardware(addresses, HWDROP, note) if os.path.isfile(HWDROP) and addresses else None
    printed = configctl('captiveportal', 'disconnect', session, 'Admin-Reset')
    answer = parse(printed)
    # The portal's answer for a session it no longer has: its terminateCause stays UNKNOWN (disconnect.py).
    if not isinstance(answer, dict) or answer.get('terminateCause') == 'UNKNOWN':
        # Not disconnected here - the portal did not answer, or the session had gone in between and its
        # address may be another session's by now: what the coprocessor dropped goes back at once.
        out = {'status': 'gone'} if isinstance(answer, dict) else unread('the portal did not answer', printed)
        out['notes'] = notes
        if dropped is not None:
            out['dropped'] = dropped
            out['released'] = release_in_hardware(addresses, HWDROP, note)
        if not isinstance(answer, dict):
            note('the portal did not answer the disconnect of the session at %s (zone %s)'
                 % (named(addresses) or 'no address', zone))
        return out
    left, read = still_listed(zone, addresses) if addresses else ([], True)
    released = None
    if dropped is not None:
        back = [a for a in addresses if a not in left]
        released = release_in_hardware(back, HWDROP, note) if back else 0
    if left and read:
        note('%s still in the portal\'s table of zone %s after %d s: not handed back from hardware'
             % (named(left), zone, WAIT))
    elif left:
        note('the portal\'s table of zone %s could not be read: %s not handed back from hardware'
             % (zone, named(left)))
    out = {'status': 'disconnected', 'left': left, 'notes': notes}
    line = 'the portal session at %s (zone %s) disconnected' % (named(addresses) or 'no address', zone)
    if dropped is not None:
        out['dropped'] = dropped
        out['released'] = released
        line += ', %s connection(s) dropped in hardware first, %s handed back' % (dropped, released)
    say('Who Is Online: ' + line)
    return out


def by_address(real):
    """The victims OpenVPN 2.7's kill takes as this real address - `udp:<IPv4>:<port>` and
    `tcp:<IPv4>:<port>` - by the protocol it is listed with, both where it is listed with none; none for
    an IPv6 address, which that kill has no form for."""
    found = REAL_IPV4.fullmatch(real)
    if not found:
        return []
    proto, host, port = found.groups()
    try:
        host = str(ipaddress.IPv4Address(host))
    except ValueError:
        return []
    if not 0 < int(port) < 65536:
        return []
    return ['%s:%s:%d' % (p, host, int(port)) for p in ([proto] if proto else ['udp', 'tcp'])]


def by_name(cn):
    """A common name as OpenVPN's management command line takes one parameter (options_parse.c,
    parse_line()): in double quotes, a backslash or a double quote in it escaped. None for a name its kill
    would read as another - one with a colon, at which man_kill() splits it, or longer than the CN_BYTES
    it keeps - and for one that may not go into a command at all."""
    if not printable(cn) or ':' in cn or len(cn.encode('utf-8')) > CN_BYTES:
        return None
    return '"%s"' % cn.replace('\\', '\\\\').replace('"', '\\"')


def clients_of(instance):
    """(the clients the server instance lists now, None) - [] where the instance is not running - or
    (None, the answer that says why) when that cannot be read."""
    printed = configctl('openvpn', 'connections', 'client,server')
    data = parse(printed)
    if not isinstance(data, dict):
        return None, unread('OpenVPN\'s sessions could not be read', printed)
    servers = data.get('server') if isinstance(data.get('server'), dict) else {}
    inst = servers.get(instance)
    if not isinstance(inst, dict):
        return [], None
    if inst.get('status') == 'failed':
        return None, unread('the instance did not answer')
    return [c for c in inst.get('client_list') or [] if isinstance(c, dict)], None


def kill(instance, victim):
    """OPNsense's own `openvpn kill`: (its status, how many clients OpenVPN said it ended, what it printed)."""
    printed = configctl('openvpn', 'kill', instance, victim)
    answer = parse(printed)
    if not isinstance(answer, dict):
        return None, 0, printed
    clients = answer.get('clients')
    return answer.get('status'), clients if isinstance(clients, int) and clients >= 0 else 0, printed


def openvpn(instance, real):
    if not INSTANCE.fullmatch(instance) or not REAL.fullmatch(real):
        return {'status': 'refused', 'why': 'not a client OpenVPN lists'}
    clients, failed = clients_of(instance)
    if clients is None:
        return failed
    found = next((c for c in clients if text(c.get('real_address')) == real), None)
    if found is None:
        return {'status': 'gone'}
    where = 'the OpenVPN client at %s (instance %s)' % (real, instance)
    status, printed = 'not_found', ''
    for victim in by_address(real):
        status, ended, printed = kill(instance, victim)
        if status == 'killed':
            say('Who Is Online: %s disconnected, by its real address' % where)
            return {'status': 'disconnected', 'by': 'address', 'clients': ended}
        if status != 'not_found':
            break
    if status == 'not_found':
        cn = text(found.get('common_name'))
        sharing = sum(1 for c in clients if text(c.get('common_name')) == cn)
        if sharing > 1:
            say('Who Is Online: %s not disconnected: OpenVPN finds it only by its common name, which %d clients '
                'of the instance share' % (where, sharing))
            return {'status': 'refused', 'why': 'shared', 'clients': sharing}
        victim = by_name(cn)
        if victim is None:
            say('Who Is Online: %s not disconnected: OpenVPN finds it only by its common name, which its kill '
                'cannot take' % where)
            return {'status': 'refused', 'why': 'name'}
        status, ended, printed = kill(instance, victim)
        if status == 'killed':
            say('Who Is Online: %s disconnected, by its common name: %d client(s) ended' % (where, ended))
            return {'status': 'disconnected', 'by': 'name', 'clients': ended}
    # Nothing ended: gone only where the instance no longer lists the client.
    after, _ = clients_of(instance)
    if after is not None and not any(text(c.get('real_address')) == real for c in after):
        return {'status': 'gone'}
    say('Who Is Online: %s not disconnected: OpenVPN %s' % (
        where, 'did not answer the kill' if status not in ('not_found', 'server_not_found') else 'ended nothing'))
    if status in ('not_found', 'server_not_found'):
        return {'status': 'failed', 'why': 'OpenVPN did not end it'}
    return unread('OpenVPN did not answer the kill', printed)


def main(argv):
    try:
        if safemode.off('disconnect'):
            # the self-check (selfcheck.py) switched the disconnect off: a service's answer it relies on was not
            # read as it should be, and a session read wrongly is another's ended
            out = {'status': 'refused', 'why': 'selfcheck'}
        elif len(argv) == 3 and argv[0] == 'portal':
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

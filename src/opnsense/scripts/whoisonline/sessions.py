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
"""Who is connected now through the captive portal, OpenVPN, IPsec and WireGuard: one answer, in JSON,
for the page (configd's `whoisonline list`).

Every source is the action OPNsense's own page of that service calls, run through configctl as that
page runs it, so a session here is the one that page shows, read a moment apart:

  portal     captiveportal status, then captiveportal list_clients  (Services: Captive Portal: Sessions)
  openvpn    openvpn connections client,server                      (VPN: OpenVPN: Connection Status)
  ipsec      ipsec list status                                      (VPN: IPsec: Status Overview)
  wireguard  wireguard show                                         (VPN: WireGuard: Status)

What makes a row, by settled points of phase 0 (exec-new-p0/os-whoisonline-p0.md, the starred choice of
each):

  - a portal session of a zone that is on. Phase 0's lab found that list_clients fails while no zone has
    run since the update (the portal's database is migrated by its background process only), so a
    configuration without a zone that is on is "not running" before the action is asked. A zone that is
    off has no portal rules at all (captiveportal.inc, captiveportal_auto_rules()): its interfaces' own
    rules decide, and its old sessions say nothing of who passes. The service stopped ends the portal's
    web servers and its background process (rc.d/captiveportal, captiveportal_stop()) and leaves its
    rules and its zones' pf tables as they were: the clients already let in still pass - no timeout ends
    them, and nobody new can log in. So a stopped service's sessions whose address its zone's table still
    holds are rows, under a state of their own, "stopped"; with none, the portal is "not running";
  - an OpenVPN client of a server instance - what os-netreport's "connected now" lists. An instance of
    this firewall's own connecting out to a server, and a peer-to-peer one, which OPNsense's script lists
    among the clients, are no row: they are this firewall's own tunnels, on the OpenVPN page;
  - an IPsec IKE session that is ESTABLISHED, one row each (point 3): a road warrior's ten users are ten
    rows, where OPNsense's page has one row for their connection; the user its EAP or XAuth identity,
    else the remote identity, the address the virtual one it was given, else its own;
  - a WireGuard peer whose last handshake is at most 300 s old, OPNsense's own rule for "online"
    (point 4): a peer that has gone stays a row for up to five minutes. WireGuard keeps no start time.

Traffic is each service's own count (point 5): the portal's counts are the client's IP bytes, as ipfw
counts them - with what the coprocessor carried added where os-xgs-npu's portal overlay runs -
OpenVPN's those of the encrypted link, IPsec's those of the session's security associations,
WireGuard's the peer's transfer. "in" is what came from the user or peer, "out" what went to it.

A source that does not run is said, never an error: the portal with no zone on, or its service stopped
with nobody left passing; OpenVPN with no server instance running; IPsec with strongSwan not running
("ipsec not active", the line OPNsense's script prints, which is not JSON); WireGuard with no instance.
An empty answer - [] or {} - is a valid one, and says what it says (no session, no instance). Anything
else a source answers that is not what it should be is that source's error, with the first line of what
came back; the other sources are read all the same.

Names are not added here: the page's controller adds them from OPNsense's models, by the keys each
service's own controller uses, and gives each user only the sources whose pages the user may open
(point 2). Nothing is kept (point 9), and nothing is written anywhere. Never fails its caller: the answer
is always one JSON object, and the exit status 0.

    sessions.py         the answer
"""
import fcntl
import ipaddress
import json
import os
import subprocess
import sys
import time
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import safemode                                                          # noqa: E402

CONFIGCTL = '/usr/local/sbin/configctl'
PFCTL = '/sbin/pfctl'
CONFIG = '/conf/config.xml'
XGS = '/usr/local/opnsense/scripts/xgs'      # os-xgs-npu's scripts: there when it is installed
# what the Disconnect's hardware step loads (disconnect.py): the page says it is there by this file itself,
# not by its folder, which a removal can leave behind with Python's caches in it
HWDROP = os.path.join(XGS, 'hwdrop.py')
TABLE = '__captiveportal_zone_%s'            # the portal's pf table of a zone (lib/pf.py)
TIMEOUT = 30            # seconds one of OPNsense's actions may take; each took 0.09-0.15 s in phase 0's lab
PF_TIMEOUT = 5          # seconds pfctl may take to show a zone's table
WG_ONLINE = 300         # a peer is online for 300 s after its last handshake (Wireguard/Api/ServiceController.php)
TEXT_MAX = 120          # of an answer that is not what it should be, this much of its first line is shown
ORDER = ('portal', 'openvpn', 'ipsec', 'wireguard')


def configctl(*args):
    """(what an action printed, None) or (None, why it could not be asked: 'timeout', 'no_configctl')."""
    try:
        done = subprocess.run([CONFIGCTL] + list(args), capture_output=True, text=True, errors='replace',
                              timeout=TIMEOUT)
    except subprocess.TimeoutExpired:
        return None, 'timeout'
    except OSError:
        return None, 'no_configctl'
    return done.stdout or '', None


def first_line(text):
    """The first line of an answer, printable and short, for the page to show as it came."""
    for line in (text or '').splitlines():
        line = ''.join(c for c in line.strip() if c.isprintable())
        if line:
            return line[:TEXT_MAX]
    return ''


def parse(text):
    """The JSON an answer holds, or None when it holds none. [] and {} are answers."""
    try:
        return json.loads(text)
    except (TypeError, ValueError):
        return None


def num(value):
    """A count from a service's answer - some give numbers as strings - as an int; 0 for anything else."""
    try:
        return max(0, int(float(value)))
    except (TypeError, ValueError, OverflowError):
        return 0


def text(value):
    """A value of an answer as a string: '' for none; numbers as they print."""
    if value is None or isinstance(value, (dict, list)):
        return ''
    return str(value).strip()


def error(why, said=''):
    out = {'state': 'error', 'why': why}
    if said:
        out['text'] = first_line(said)
    return out


def read_config(path):
    """config.xml's root, read as OPNsense's own reader reads it (Config::loadFromStream): under a shared
    lock, and when what was read does not parse - a writer was at it - once more after waiting for the
    writer. Opened read-only; None when it cannot be read."""
    try:
        with open(path, 'rb') as handle:
            for wait in (False, True):
                locked = False
                try:
                    fcntl.flock(handle.fileno(), fcntl.LOCK_SH | (0 if wait else fcntl.LOCK_NB))
                    locked = True
                except OSError:
                    pass
                try:
                    handle.seek(0)
                    data = handle.read()
                finally:
                    if locked:
                        fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
                try:
                    return ET.fromstring(data)
                except ET.ParseError:
                    continue
    except OSError:
        pass
    return None


def zones_on(conf):
    """The ids of the portal's zones that are on, as os-xgs-npu's cp_users.py reads them; None when the
    configuration could not be read."""
    if conf is None:
        return None
    out = []
    for zone in conf.findall('./OPNsense/captiveportal/zones/zone'):
        if (zone.findtext('enabled') or '0').strip() == '1':
            zoneid = (zone.findtext('zoneid') or '').strip()
            if zoneid.isdigit():
                out.append(zoneid)
    return out


def network(value):
    """An address or a network as one form - an address as its /32 or /128 - or None for neither."""
    try:
        return str(ipaddress.ip_network(str(value).strip(), strict=False))
    except ValueError:
        return None


def in_table(zone):
    """What the zone's pf table holds now, each entry as network() writes it; an empty set where pf has no
    such table; None where pf could not be asked, or failed."""
    try:
        done = subprocess.run([PFCTL, '-t', TABLE % zone, '-T', 'show'], capture_output=True, text=True,
                              errors='replace', timeout=PF_TIMEOUT)
    except (OSError, subprocess.SubprocessError):
        return None
    if done.returncode != 0:
        # pfctl's words for a table it does not have (pf_strerror(ESRCH)): it holds nobody
        return set() if 'Table does not exist' in (done.stderr or '') else None
    return {n for n in (network(line) for line in (done.stdout or '').splitlines() if line.strip()) if n}


def passing(rows):
    """Of a stopped portal's sessions, those an address of which their zone's pf table still holds - who
    still passes, since the stop leaves the portal's rules and tables as they were. Where pf cannot be
    asked, a session is kept: it may pass."""
    tables, out = {}, []
    for row in rows:
        zone = row['where']
        if zone not in tables:
            tables[zone] = in_table(zone) if zone.isdigit() else set()
        held = tables[zone]
        if held is None or any(network(a) in held for a in row['addresses']):
            out.append(row)
    return out


# --- the sources ---------------------------------------------------------------------------------------------

def portal(conf, now):
    zones = zones_on(conf)
    if zones is not None and not zones:
        return {'state': 'not_running', 'why': 'no_zone'}, []
    said, why = configctl('captiveportal', 'status')
    if said is None:
        return error(why), []
    # pluginctl's words: "captiveportal is running as pid N." or "captiveportal is not running."
    stopped = 'is not running' in said
    if not stopped and 'is running' not in said:
        return error('status', said), []
    halted = {'state': 'not_running', 'why': 'stopped'}
    said, why = configctl('captiveportal', 'list_clients', '')
    if said is None:
        return (halted if stopped else error(why)), []
    data = parse(said)
    if not isinstance(data, list):
        # stopped and its sessions not to be read - the database phase 0 found unmigrated, say, which
        # means the portal has not run since the update, so nobody was let in by it since
        return (halted if stopped else error('unreadable', said)), []
    rows = []
    for client in data:
        if not isinstance(client, dict):
            continue
        zoneid = text(client.get('zoneid'))
        if zones is not None and zoneid not in zones:
            continue        # a zone that is off has no portal rules: its old sessions say nothing
        address = text(client.get('ipAddress'))
        addresses = [text(a) for a in client.get('ipAddresses') or [] if text(a)]
        if address and address not in addresses:
            addresses.insert(0, address)
        via = text(client.get('authenticated_via'))
        started = num(client.get('startTime'))
        rows.append({
            'service': 'portal',
            'where': zoneid,
            'id': text(client.get('sessionId')),
            'user': text(client.get('userName')),
            # an allowed address or MAC address of the zone, which the portal keeps as a session of its own
            'kind': {'---ip---': 'address', '---mac---': 'mac'}.get(via, ''),
            'address': address or (addresses[0] if addresses else ''),
            'addresses': addresses,
            'since': started or None,
            'bytes_in': num(client.get('bytes_in')),
            'bytes_out': num(client.get('bytes_out')),
        })
    if stopped:
        rows = passing(rows)
        if not rows:
            return halted, []
        return {'state': 'stopped', 'zones': len(zones) if zones is not None else None}, rows
    return {'state': 'running', 'zones': len(zones) if zones is not None else None}, rows


def server_ids(conf):
    """The ids config.xml gives this firewall's OpenVPN server instances - an instance's uuid whose role
    is server, the model's default, and a legacy server's vpnid - or None when it could not be read."""
    if conf is None:
        return None
    out = set()
    for inst in conf.findall('./OPNsense/OpenVPN/Instances/Instance'):
        if (inst.findtext('role') or '').strip() in ('', 'server') and inst.get('uuid'):
            out.add(inst.get('uuid'))
    for server in conf.findall('./openvpn/openvpn-server'):
        vpnid = (server.findtext('vpnid') or '').strip()
        if vpnid:
            out.add(vpnid)
    return out


def openvpn(conf, now):
    said, why = configctl('openvpn', 'connections', 'client,server')
    if said is None:
        return error(why), []
    data = parse(said)
    if not isinstance(data, dict):
        return error('unreadable', said), []
    servers = data.get('server')
    servers = servers if isinstance(servers, dict) else {}
    if not servers:
        # {}: no instance's socket at all; only a client's: none of this firewall's servers runs
        return {'state': 'not_running', 'why': 'no_instance' if not data else 'no_server'}, []
    known = server_ids(conf)
    rows, answered, failed = [], 0, 0
    for iid in sorted(servers):
        inst = servers[iid]
        if not isinstance(inst, dict) or inst.get('status') == 'failed':
            # Its socket did not answer. ovpn_status.py tells an instance's role by its answer, so it files
            # every instance whose socket fails under "server": one that config.xml does not give as a
            # server is a client instance of this firewall's own, not a server failing.
            if known is None or text(iid) in known:
                failed += 1
            continue
        answered += 1
        for client in inst.get('client_list') or []:
            if not isinstance(client, dict):
                continue
            # "UNDEF" is OpenVPN's word for a client that gave no user name (ssl_verify.c)
            user = text(client.get('username'))
            if user in ('', 'UNDEF'):
                user = text(client.get('common_name'))
            real = text(client.get('real_address'))
            started = num(client.get('connected_since__time_t_'))
            rows.append({
                'service': 'openvpn',
                'where': text(iid),
                'id': real,
                'user': user,
                'common_name': text(client.get('common_name')),
                'address': text(client.get('virtual_address')) or text(client.get('virtual_ipv6_address')) or real,
                'since': started or None,
                'bytes_in': num(client.get('bytes_received')),
                'bytes_out': num(client.get('bytes_sent')),
            })
    if not answered:
        return (error('failed') if failed else {'state': 'not_running', 'why': 'no_server'}), []
    return {'state': 'running', 'servers': answered, 'failed': failed}, rows


def ipsec(conf, now):
    said, why = configctl('ipsec', 'list', 'status')
    if said is None:
        return error(why), []
    # list_status.py's own line when it cannot reach strongSwan over vici; it is not JSON
    if said.strip() == 'ipsec not active':
        return {'state': 'not_running', 'why': 'not_active'}, []
    data = parse(said)
    if not isinstance(data, dict):
        return error('unreadable', said), []
    rows = []
    for cid in sorted(data):
        conn = data[cid]
        if not isinstance(conn, dict):
            continue
        for sa in conn.get('sas') or []:
            if not isinstance(sa, dict) or text(sa.get('state')).upper() != 'ESTABLISHED':
                continue
            children = sa.get('child-sas')
            children = list(children.values()) if isinstance(children, dict) else \
                children if isinstance(children, list) else []
            children = [c for c in children if isinstance(c, dict)]
            vips = [text(v) for v in sa.get('remote-vips') or [] if text(v)] \
                if isinstance(sa.get('remote-vips'), list) else []
            age = sa.get('established')
            rows.append({
                'service': 'ipsec',
                'where': text(cid),
                'id': text(sa.get('uniqueid')),
                'user': text(sa.get('remote-eap-id')) or text(sa.get('remote-xauth-id')) or text(sa.get('remote-id')),
                'address': vips[0] if vips else text(sa.get('remote-host')),
                'since': now - num(age) if text(age).isdigit() else None,
                'bytes_in': sum(num(c.get('bytes-in')) for c in children),
                'bytes_out': sum(num(c.get('bytes-out')) for c in children),
            })
    return {'state': 'running', 'connections': len(data)}, rows


def wireguard(conf, now):
    said, why = configctl('wireguard', 'show')
    if said is None:
        return error(why), []
    data = parse(said)
    if not isinstance(data, dict):
        return error('unreadable', said), []
    if data.get('status') != 'ok':
        return error('failed'), []      # wg_show.py's word when `wg show all dump` fails
    records = data.get('records')
    records = [r for r in records if isinstance(r, dict)] if isinstance(records, list) else []
    instances = [r for r in records if r.get('type') == 'interface']
    peers = [r for r in records if r.get('type') == 'peer']
    if not instances:
        return {'state': 'not_running', 'why': 'no_instance'}, []
    rows = []
    for peer in peers:
        handshake = num(peer.get('latest-handshake'))
        if not handshake or now - handshake > WG_ONLINE:
            continue
        endpoint = text(peer.get('endpoint'))
        rows.append({
            'service': 'wireguard',
            'where': text(peer.get('if')),
            'id': text(peer.get('public-key')),
            'user': '',     # the peer's name, from OPNsense's configuration by its key (the controller)
            'address': '' if endpoint == '(none)' else endpoint,
            'since': None,
            'handshake': handshake,
            'bytes_in': num(peer.get('transfer-rx')),
            'bytes_out': num(peer.get('transfer-tx')),
        })
    return {'state': 'running', 'instances': len(instances), 'peers': len(peers)}, rows


SOURCES = (('portal', portal), ('openvpn', openvpn), ('ipsec', ipsec), ('wireguard', wireguard))


def switched(part):
    """What the page says of a part of the plugin (safemode.py): 'off' while the self-check has it switched off, 'late'
    while switching it, off or on again, is not done yet; None while it is on."""
    return 'late' if safemode.late(part) else 'off' if safemode.off(part) else None


def collect(now=None):
    now = int(time.time()) if now is None else now
    conf = read_config(CONFIG)
    answer = {'time': now, 'xgs': os.path.isfile(HWDROP), 'selfcheck': switched('disconnect'), 'sources': {}, 'sessions': []}
    for name, read in SOURCES:
        started = time.monotonic()
        try:
            source, rows = read(conf, now)
        except Exception as exc:     # one source's fault is that source's, the others are read all the same
            source, rows = error('failed', type(exc).__name__), []
        source['count'] = len(rows)
        source['seconds'] = round(time.monotonic() - started, 3)
        answer['sources'][name] = source
        answer['sessions'].extend(rows)
    return answer


def main(argv):
    try:
        answer = collect()
    except Exception as exc:         # never fail the caller: configd, the page
        answer = {'time': int(time.time()), 'error': type(exc).__name__, 'sources': {}, 'sessions': []}
    print(json.dumps(answer, sort_keys=True))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))

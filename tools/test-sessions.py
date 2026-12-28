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
"""The collector (scripts/whoisonline/sessions.py) on recorded answers of OPNsense 26.7.9's own actions.

tools/fixtures/ holds what each action answers, in its shape - captiveportal list_clients (lib/db.py's
list_clients with the addresses), openvpn connections (ovpn_status.py), ipsec list status (list_status.py
over vici), wireguard show (wg_show.py) - with documentation addresses and made-up keys, and a
configuration holding the portal's zones, one on and one off. The script is loaded as a module and its
configctl() answered from them; configctl() itself is run against stand-ins of the command, one slow and
one missing.

What is checked: a row for each session the services' own pages would show, with its user, address, start
and traffic as the service counts them - a zone's allowed subnet as written; nothing for an empty answer,
which is an answer ([] and {}); each way a service does not run said as such, the portal's before its
sessions are asked for; the portal stopped, the sessions its zones' pf tables still hold rows under a
state of their own, as the stop leaves its rules and tables, and pfctl's table read; an answer
that is not what it should be that service's error, with its first line, and the other services read all
the same; a source that raises, one that hangs and a configctl that is not there; one JSON object printed,
exit status 0, whatever happens, and nothing written.

    python3 tools/test-sessions.py"""
import contextlib
import importlib.util
import io
import json
import os
import shutil
import sys
import tempfile
import time
import types

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
FIX = os.path.join(HERE, 'fixtures')
NOW = 1795012300
os.environ['SELFCHECK_RECORD'] = ''     # nothing switched off by the self-check, wherever this runs

spec = importlib.util.spec_from_file_location('sessions', os.path.join(ROOT, 'src/opnsense/scripts/whoisonline/sessions.py'))
sessions = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sessions)
REAL_CONFIGCTL = sessions.configctl     # before any test puts a stand-in in its place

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


ANSWERS = {
    ('captiveportal', 'status'): 'captiveportal is running as pid 53640.\n',
    ('captiveportal', 'list_clients', ''): fixture('portal-list-clients.json'),
    ('openvpn', 'connections', 'client,server'): fixture('openvpn-connections.json'),
    ('ipsec', 'list', 'status'): fixture('ipsec-list-status.json'),
    ('wireguard', 'show'): fixture('wireguard-show.json'),
}


class Box:
    """configctl answered from a table, each call written down."""

    def __init__(self, answers=None, config=os.path.join(FIX, 'config.xml')):
        self.answers = dict(ANSWERS if answers is None else answers)
        self.asked = []
        self.config = config

    def configctl(self, *args):
        self.asked.append(args)
        found = self.answers.get(args)
        if isinstance(found, tuple):
            return found
        if found is None:
            return 'Action not found\n', None
        return found, None

    def collect(self):
        sessions.configctl = self.configctl
        sessions.CONFIG = self.config
        return sessions.collect(now=NOW)


def but(key, value):
    """The recorded answers, one of them changed."""
    out = dict(ANSWERS)
    out[key] = value
    return out


def rows_of(answer, service):
    return [r for r in answer['sessions'] if r['service'] == service]


def without(answer, *keys):
    return {k: v for k, v in answer.items() if k not in keys}


# --- all four running, with their sessions ------------------------------------------------------------------

box = Box()
answer = box.collect()
src = answer['sources']
check('the answer: the time, os-xgs-npu not here, the four sources in their order',
      (answer['time'], answer['xgs'], list(src)), (NOW, False, ['portal', 'openvpn', 'ipsec', 'wireguard']))
record = os.path.join(tempfile.mkdtemp(prefix='whoisonline-record-'), 'selfcheck.json')
was, os.environ['SELFCHECK_RECORD'] = os.environ.get('SELFCHECK_RECORD', ''), record
said = [answer['selfcheck']]
for given in ({'off': {'disconnect': {'since': 1}}}, {'off': {}, 'due': {'disconnect': 1}}, {'off': {}}):
    with open(record, 'w', encoding='utf-8') as handle:
        json.dump(given, handle)
    said.append(Box().collect()['selfcheck'])
os.environ['SELFCHECK_RECORD'] = was
shutil.rmtree(os.path.dirname(record), ignore_errors=True)
check('Disconnect as the self-check has it, in the answer: on, off, its switch not done yet, on', said, [None, 'off', 'late', None])
check('the portal: running, one zone on, three sessions (the zone that is off left out)',
      without(src['portal'], 'seconds'), {'state': 'running', 'zones': 1, 'count': 3})
check('OpenVPN: running, one server answering, one not, two clients',
      without(src['openvpn'], 'seconds'), {'state': 'running', 'servers': 1, 'failed': 1, 'count': 2})
check('IPsec: running, three connections, three established sessions (one still connecting left out)',
      without(src['ipsec'], 'seconds'), {'state': 'running', 'connections': 3, 'count': 3})
check('WireGuard: running, two instances, five peers, three online by the 300 s rule',
      without(src['wireguard'], 'seconds'), {'state': 'running', 'instances': 2, 'peers': 5, 'count': 3})
check('each source timed', all(isinstance(s['seconds'], float) for s in src.values()), True)
check('the actions asked, each once, as the services\' own pages ask them', box.asked,
      [('captiveportal', 'status'), ('captiveportal', 'list_clients', ''), ('openvpn', 'connections', 'client,server'),
       ('ipsec', 'list', 'status'), ('wireguard', 'show')])

portal = rows_of(answer, 'portal')
check('a portal login: its zone, id, user, address, start and IP bytes as the portal counts them', portal[0],
      {'service': 'portal', 'where': '0', 'id': 'fXoDd0Y3NqMmkrPkDAqguQ==', 'user': 'alice', 'kind': '',
       'address': '192.0.2.10', 'addresses': ['192.0.2.10'], 'since': 1795011879,
       'bytes_in': 14495162811, 'bytes_out': 10861661})
check('an allowed address of the zone: no user, its kind said', (portal[1]['user'], portal[1]['kind'], portal[1]['address']),
      ('', 'address', '192.0.2.20'))
check('a roaming session: its first address the row\'s, every one kept for the disconnect',
      (portal[2]['address'], portal[2]['addresses']), ('2001:db8:10::5', ['2001:db8:10::5', '2001:db8:10::77']))
check('no MAC address in the answer', any('mac' in k.lower() for r in answer['sessions'] for k in r), False)
allowed = json.loads(fixture('portal-list-clients.json')) + [
    {'zoneid': 0, 'sessionId': 'c3VibmV0LWVudHJ5LTAwMQ==', 'authenticated_via': '---ip---', 'userName': '',
     'startTime': 1795010000.5, 'ipAddress': '192.0.2.128/25', 'macAddress': '', 'bytes_in': 0, 'bytes_out': 0,
     'ipAddresses': ['192.0.2.128/25']},
    {'zoneid': 0, 'sessionId': 'bWFjLWVudHJ5LTAwMDAwMQ==', 'authenticated_via': '---mac---', 'userName': '',
     'startTime': 1795010000.5, 'ipAddress': '', 'macAddress': '02:00:00:00:00:0d', 'bytes_in': 0, 'bytes_out': 0,
     'ipAddresses': []}]
extra = rows_of(Box(but(('captiveportal', 'list_clients', ''), json.dumps(allowed))).collect(), 'portal')[3:]
check('a zone\'s allowed subnet: a row, the network as written its address; an allowed MAC address whose device '
      'has no address yet: a row with none', [(r['kind'], r['address'], r['addresses']) for r in extra],
      [('address', '192.0.2.128/25', ['192.0.2.128/25']), ('mac', '', [])])

ovpn = rows_of(answer, 'openvpn')
check('an OpenVPN client: the instance, its real address as OpenVPN 2.7 lists it as its id, the user name, the '
      'virtual address, the start, the link\'s bytes', ovpn[0],
      {'service': 'openvpn', 'where': 'f4c2b6a0-3d1e-4c5b-9a8f-0e1d2c3b4a59', 'id': 'udp4:203.0.113.7:51234',
       'user': 'dave', 'common_name': 'dave-laptop', 'address': '10.0.0.6', 'since': 1795010400,
       'bytes_in': 4096000, 'bytes_out': 8192000})
check('a client with no user name (UNDEF): its common name; an IPv6 tunnel: its IPv6 address',
      (ovpn[1]['user'], ovpn[1]['address']), ('erin-phone', '2001:db8:8::1000'))
check('this firewall\'s own client instance is no row', [r['where'] for r in ovpn].count('7b9e2d14-6a3c-4f8e-b1d0-5c4b3a2f1e0d'), 0)

ike = rows_of(answer, 'ipsec')
check('a road warrior: its EAP identity, the virtual address it was given, since 80 s, its SA\'s bytes', ike[0],
      {'service': 'ipsec', 'where': '3c8f1a2b-9d4e-4f6a-8b7c-1d2e3f4a5b6c', 'id': '5', 'user': 'frank',
       'address': '10.0.0.100', 'since': NOW - 80, 'bytes_in': 1218080, 'bytes_out': 197787764})
check('a second user of the same connection is a row of its own; child SAs as a list summed',
      (ike[1]['user'], ike[1]['address'], ike[1]['bytes_in'], ike[1]['bytes_out']), ('CN=grace', '10.0.0.101', 15, 27))
check('a site-to-site tunnel: the remote identity and the remote host', (ike[2]['where'], ike[2]['user'], ike[2]['address'],
      ike[2]['since']), ('con1', '203.0.113.80', '203.0.113.80', NOW - 7200))

wg = rows_of(answer, 'wireguard')
check('WireGuard: the peers whose last handshake is at most 300 s old, by interface and key',
      [(r['where'], r['id'][:8]) for r in wg], [('wg0', 'TbJDSpah'), ('wg0', 'gQfuMK1J'), ('wg1', 'iYbgyCb+')])
check('a WireGuard peer: its endpoint, no start time, its last handshake, its transfer', wg[0],
      {'service': 'wireguard', 'where': 'wg0', 'id': 'TbJDSpahVHZKmLOTwjMO9PXbZAEPsF4F9zt425UPO38=', 'user': '',
       'address': '198.51.100.20:51820', 'since': None, 'handshake': NOW - 30, 'bytes_in': 123456,
       'bytes_out': 654321})
check('a peer with no endpoint: none; an IPv6 endpoint as wg prints it', (wg[1]['address'], wg[2]['address']),
      ('', '[2001:db8:44::1]:51821'))

# The page's API is tested on this answer (tools/test-mvc.php reads it from tools/fixtures/): it is the
# collector's, on these recorded answers, and must stay so.
whole = Box().collect()
for source in whole['sources'].values():
    source['seconds'] = 0.1
with open(os.path.join(FIX, 'sessions-answer.json'), encoding='utf-8') as handle:
    kept = json.load(handle)
check('tools/fixtures/sessions-answer.json is the collector\'s answer on the recorded answers (timings aside)',
      whole, kept)

# --- the portal: each way it does not run, and what it answers --------------------------------------------

tmp = tempfile.mkdtemp()
try:
    off = os.path.join(tmp, 'off.xml')
    with open(off, 'w', encoding='utf-8') as handle:
        handle.write(fixture('config.xml').replace('<enabled>1</enabled>', '<enabled>0</enabled>'))
    box = Box(config=off)
    answer = box.collect()
    check('no zone on: not running, before anything of the portal is asked',
          (without(answer['sources']['portal'], 'seconds'), [a for a in box.asked if a[0] == 'captiveportal']),
          ({'state': 'not_running', 'why': 'no_zone', 'count': 0}, []))
    broken = os.path.join(tmp, 'broken.xml')
    with open(broken, 'w', encoding='utf-8') as handle:
        handle.write('<opnsense><OPNsense>')
    box = Box(config=broken)
    answer = box.collect()
    check('a configuration that cannot be read: the portal asked all the same, every zone\'s sessions shown',
          (answer['sources']['portal']['state'], answer['sources']['portal']['zones'], len(rows_of(answer, 'portal'))),
          ('running', None, 4))
    box = Box(config=os.path.join(tmp, 'missing.xml'))
    check('no configuration at all: the same', box.collect()['sources']['portal']['count'], 4)
finally:
    shutil.rmtree(tmp)

# The service stopped: its rules and its zones' tables stay, so who is in a table still passes.
REAL_IN_TABLE = sessions.in_table
tables_asked = []


def tables(held):
    """in_table() answering from {zone: what its table holds}, each look written down."""
    def look(zone):
        tables_asked.append(zone)
        found = held.get(zone, set())
        return None if found is None else {sessions.network(a) for a in found}
    return look


STOPPED = but(('captiveportal', 'status'), 'captiveportal is not running.\n')
try:
    sessions.in_table = tables({'0': {'192.0.2.10', '2001:db8:10::77'}})
    del tables_asked[:]
    box = Box(STOPPED)
    answer = box.collect()
    check('the service stopped, its zone\'s table still holding two sessions\' addresses (one by a roaming address): '
          'those two rows, under "stopped" - they still pass', (without(answer['sources']['portal'], 'seconds'),
                                                                 [r['user'] for r in rows_of(answer, 'portal')]),
          ({'state': 'stopped', 'zones': 1, 'count': 2}, ['alice', 'bob']))
    check('its sessions read from list_clients, which goes on listing after the stop; the zone\'s table looked at once',
          (('captiveportal', 'list_clients', '') in box.asked, tables_asked), (True, ['0']))
    sessions.in_table = tables({'0': set()})
    check('stopped, the table holding nobody: not running, no row',
          without(Box(STOPPED).collect()['sources']['portal'], 'seconds'), {'state': 'not_running', 'why': 'stopped', 'count': 0})
    sessions.in_table = tables({'0': None})
    answer = Box(STOPPED).collect()
    check('stopped, the table not to be read: every session kept - it may pass',
          (answer['sources']['portal']['state'], len(rows_of(answer, 'portal'))), ('stopped', 3))
    box = Box(but(('captiveportal', 'list_clients', ''), 'Execute error\n'))
    box.answers[('captiveportal', 'status')] = 'captiveportal is not running.\n'
    check('stopped, and its sessions not to be read (its database unmigrated, so it has not run since the update): not '
          'running, not an error', without(box.collect()['sources']['portal'], 'seconds'),
          {'state': 'not_running', 'why': 'stopped', 'count': 0})
    del tables_asked[:]
    Box().collect()
    check('running: no table looked at - the portal keeps its table itself', tables_asked, [])
finally:
    sessions.in_table = REAL_IN_TABLE
box = Box(but(('captiveportal', 'status'), 'Action not found.\n'))
check('a status that says neither: the portal\'s error, with its words',
      without(box.collect()['sources']['portal'], 'seconds'),
      {'state': 'error', 'why': 'status', 'text': 'Action not found.', 'count': 0})
box = Box(but(('captiveportal', 'list_clients', ''), 'Execute error\n'))
answer = box.collect()
check('list_clients failing - its database not yet migrated, as the lab found: the portal\'s error, the others read',
      (without(answer['sources']['portal'], 'seconds'), [answer['sources'][s]['state'] for s in ('openvpn', 'ipsec', 'wireguard')]),
      ({'state': 'error', 'why': 'unreadable', 'text': 'Execute error', 'count': 0}, ['running'] * 3))
box = Box(but(('captiveportal', 'list_clients', ''), '[]\n'))
check('[] from list_clients: running, nobody logged in',
      without(box.collect()['sources']['portal'], 'seconds'), {'state': 'running', 'zones': 1, 'count': 0})
box = Box(but(('captiveportal', 'list_clients', ''), '{"zoneid": 0}\n'))
check('an object where a list should be: unreadable', box.collect()['sources']['portal']['why'], 'unreadable')
odd = json.loads(fixture('portal-list-clients.json'))
odd[0]['startTime'] = None
odd[0]['bytes_in'] = 'many'
odd.append('not a session')
box = Box(but(('captiveportal', 'list_clients', ''), json.dumps(odd)))
first = rows_of(box.collect(), 'portal')[0]
check('a session with no start and bytes that are no number: none and 0; a row that is no object skipped',
      (first['since'], first['bytes_in'], len(rows_of(box.collect(), 'portal'))), (None, 0, 3))
box = Box(but(('captiveportal', 'status'), (None, 'timeout')))
check('the portal\'s status not answered in time: its error', without(box.collect()['sources']['portal'], 'seconds'),
      {'state': 'error', 'why': 'timeout', 'count': 0})

# --- OpenVPN ---------------------------------------------------------------------------------------------

box = Box(but(('openvpn', 'connections', 'client,server'), '{}\n'))
check('{} - no instance\'s socket: not running', without(box.collect()['sources']['openvpn'], 'seconds'),
      {'state': 'not_running', 'why': 'no_instance', 'count': 0})
only_client = json.loads(fixture('openvpn-connections.json'))
del only_client['server']
box = Box(but(('openvpn', 'connections', 'client,server'), json.dumps(only_client)))
check('only this firewall\'s own client instance runs: no server, not running',
      without(box.collect()['sources']['openvpn'], 'seconds'), {'state': 'not_running', 'why': 'no_server', 'count': 0})
failed = {'server': {'1': {'status': 'failed', 'socket': '/var/etc/openvpn/server1.sock'}}}
box = Box(but(('openvpn', 'connections', 'client,server'), json.dumps(failed)))
check('every server\'s socket refusing: OpenVPN\'s error', without(box.collect()['sources']['openvpn'], 'seconds'),
      {'state': 'error', 'why': 'failed', 'count': 0})
empty = {'server': {'1': {'status': 'ok', 'socket': '/var/etc/openvpn/server1.sock', 'client_list': [], 'routing_table': []}}}
box = Box(but(('openvpn', 'connections', 'client,server'), json.dumps(empty)))
check('a server with no client: running, none', without(box.collect()['sources']['openvpn'], 'seconds'),
      {'state': 'running', 'servers': 1, 'failed': 0, 'count': 0})
box = Box(but(('openvpn', 'connections', 'client,server'), 'Traceback (most recent call last):\n  ...'))
check('a traceback: OpenVPN\'s error, its first line', without(box.collect()['sources']['openvpn'], 'seconds'),
      {'state': 'error', 'why': 'unreadable', 'text': 'Traceback (most recent call last):', 'count': 0})
box = Box(but(('openvpn', 'connections', 'client,server'), '[]'))
check('a list where an object should be: unreadable', box.collect()['sources']['openvpn']['why'], 'unreadable')
CLIENT = '7b9e2d14-6a3c-4f8e-b1d0-5c4b3a2f1e0d'
silent = {'status': 'failed', 'socket': '/var/etc/openvpn/instance-%s.sock' % CLIENT}
box = Box(but(('openvpn', 'connections', 'client,server'), json.dumps({'server': {CLIENT: silent}})))
check('a client instance\'s socket failing, which ovpn_status.py files under server (it tells a role by the answer): '
      'no server failing - by config.xml it is a client - so no server runs',
      without(box.collect()['sources']['openvpn'], 'seconds'), {'state': 'not_running', 'why': 'no_server', 'count': 0})
both = json.loads(fixture('openvpn-connections.json'))
both['server'][CLIENT] = silent
box = Box(but(('openvpn', 'connections', 'client,server'), json.dumps(both)))
check('beside the recorded servers: the legacy server not answering counted, the client instance not',
      [box.collect()['sources']['openvpn'][k] for k in ('state', 'servers', 'failed')], ['running', 1, 1])
box = Box(but(('openvpn', 'connections', 'client,server'), json.dumps({'server': {CLIENT: silent}})),
          config=os.path.join(FIX, 'no-such-config.xml'))
check('the same with config.xml not to be read: every socket that fails counted, as nothing tells a client',
      without(box.collect()['sources']['openvpn'], 'seconds'), {'state': 'error', 'why': 'failed', 'count': 0})

# os-xgs-npu: told by the hwdrop.py the Disconnect loads, not by its folder, which a removal can leave behind
xgs_tmp = tempfile.mkdtemp()
saved_hwdrop = sessions.HWDROP
try:
    os.makedirs(os.path.join(xgs_tmp, 'xgs', '__pycache__'))
    sessions.HWDROP = os.path.join(xgs_tmp, 'xgs', 'hwdrop.py')
    check('os-xgs-npu\'s folder left with Python\'s caches in it, no hwdrop.py: not said to be installed', Box().collect()['xgs'],
          False)
    open(sessions.HWDROP, 'w').close()
    check('its hwdrop.py there: said', Box().collect()['xgs'], True)
finally:
    sessions.HWDROP = saved_hwdrop
    shutil.rmtree(xgs_tmp)

# --- IPsec -----------------------------------------------------------------------------------------------

box = Box(but(('ipsec', 'list', 'status'), 'ipsec not active\n'))
answer = box.collect()
check('"ipsec not active" - strongSwan not running, the line list_status.py prints: not running, the rest read',
      (without(answer['sources']['ipsec'], 'seconds'), answer['sources']['wireguard']['count']),
      ({'state': 'not_running', 'why': 'not_active', 'count': 0}, 3))
box = Box(but(('ipsec', 'list', 'status'), '{}\n'))
check('{} - strongSwan running with no connection: running, none',
      without(box.collect()['sources']['ipsec'], 'seconds'), {'state': 'running', 'connections': 0, 'count': 0})
quirky = json.loads(fixture('ipsec-list-status.json'))
sa = quirky['con1']['sas'][0]
del sa['established']
sa['state'] = 'established'
quirky['con2']['sas'] = 'not a list'
box = Box(but(('ipsec', 'list', 'status'), json.dumps(quirky)))
row = [r for r in rows_of(box.collect(), 'ipsec') if r['where'] == 'con1'][0]
check('a session with no age given: no start; the state read in any case; sas that are no list skipped',
      (row['since'], len(rows_of(box.collect(), 'ipsec'))), (None, 3))

# --- WireGuard ------------------------------------------------------------------------------------------

box = Box(but(('wireguard', 'show'), '{"records": [], "status": "ok"}\n'))
check('no instance (wg shows nothing): not running', without(box.collect()['sources']['wireguard'], 'seconds'),
      {'state': 'not_running', 'why': 'no_instance', 'count': 0})
box = Box(but(('wireguard', 'show'), '{"records": [], "status": "failed"}\n'))
check('wg failing: WireGuard\'s error', without(box.collect()['sources']['wireguard'], 'seconds'),
      {'state': 'error', 'why': 'failed', 'count': 0})
box = Box(but(('wireguard', 'show'), ''))
check('nothing at all: unreadable', box.collect()['sources']['wireguard']['why'], 'unreadable')

# --- faults that are the collector's own ---------------------------------------------------------------

saved = sessions.SOURCES
try:
    def boom(conf, now):
        raise KeyError('records')
    sessions.SOURCES = tuple((name, boom if name == 'ipsec' else read) for name, read in saved)
    answer = Box().collect()
    check('a source that raises: its error, by the fault\'s name; the other three read',
          (without(answer['sources']['ipsec'], 'seconds'), [answer['sources'][s]['count'] for s in ('portal', 'openvpn', 'wireguard')]),
          ({'state': 'error', 'why': 'failed', 'text': 'KeyError', 'count': 0}, [3, 2, 3]))
finally:
    sessions.SOURCES = saved

tmp = tempfile.mkdtemp()
real = REAL_CONFIGCTL
try:
    slow = os.path.join(tmp, 'configctl-slow')
    with open(slow, 'w') as handle:
        handle.write('#!/bin/sh\nsleep 5\necho late\n')
    os.chmod(slow, 0o755)
    quick = os.path.join(tmp, 'configctl')
    with open(quick, 'w') as handle:
        handle.write('#!/bin/sh\necho "$@"\n')
    os.chmod(quick, 0o755)
    sessions.configctl = real
    sessions.CONFIGCTL, sessions.TIMEOUT = quick, 5
    check('configctl: the action\'s words as its arguments, and no fault', sessions.configctl('ipsec', 'list', 'status'),
          ('ipsec list status\n', None))
    sessions.CONFIGCTL, sessions.TIMEOUT = slow, 1
    started = time.monotonic()
    said = sessions.configctl('wireguard', 'show')
    check('an action that hangs: left at the timeout', (said, time.monotonic() - started < 3), ((None, 'timeout'), True))
    sessions.CONFIGCTL = os.path.join(tmp, 'none')
    check('no configctl: said', sessions.configctl('wireguard', 'show'), (None, 'no_configctl'))

    # a zone's pf table, as pfctl shows it
    pfctl = os.path.join(tmp, 'pfctl')
    with open(pfctl, 'w') as handle:
        handle.write('#!/bin/sh\ncase "$2" in\n'
                     '__captiveportal_zone_0) printf "   192.0.2.10\\n   192.0.2.128/25\\n   2001:DB8:10:0::77\\n" ;;\n'
                     '__captiveportal_zone_1) echo "pfctl: Table does not exist." >&2; exit 1 ;;\n'
                     '__captiveportal_zone_2) sleep 5 ;;\n'
                     '*) echo "pfctl: DIOCRGETADDRS: Operation not permitted" >&2; exit 1 ;;\nesac\n')
    os.chmod(pfctl, 0o755)
    saved_pf = sessions.PFCTL, sessions.PF_TIMEOUT
    sessions.PFCTL, sessions.PF_TIMEOUT = pfctl, 1
    check('a zone\'s table read with pfctl: each address and network in one form', sessions.in_table('0'),
          {'192.0.2.10/32', '192.0.2.128/25', '2001:db8:10::77/128'})
    check('a table pf does not have: nobody in it', sessions.in_table('1'), set())
    started = time.monotonic()
    check('pfctl refusing, hanging past its time, or not there: not known', [sessions.in_table('3'), sessions.in_table('2')],
          [None, None])
    check('the hanging one left at its time', time.monotonic() - started < 3, True)
    sessions.PFCTL = os.path.join(tmp, 'none')
    check('no pfctl: not known', sessions.in_table('0'), None)
    sessions.PFCTL, sessions.PF_TIMEOUT = saved_pf
    sessions.CONFIG = os.path.join(FIX, 'config.xml')
    answer = sessions.collect(now=NOW)
    check('collect() with no configctl: every source the same error, nothing raised',
          [(s['state'], s['why']) for s in answer['sources'].values()], [('error', 'no_configctl')] * 4)

    # main(): one JSON object and exit 0, whatever happens - and nothing written, here or anywhere it runs
    sessions.configctl = Box().configctl
    sessions.CONFIG = os.path.join(FIX, 'config.xml')
    here = os.getcwd()
    work = os.path.join(tmp, 'work')
    os.makedirs(work)
    os.chdir(work)
    try:
        out = io.StringIO()
        # main() reads the clock itself: the recorded answers' time, for WireGuard's handshakes
        sessions.time = types.SimpleNamespace(time=lambda: NOW, monotonic=time.monotonic)
        try:
            with contextlib.redirect_stdout(out):
                status = sessions.main([])
        finally:
            sessions.time = time
        printed = out.getvalue()
        check('main(): exit 0, one line of JSON with the four sources and the eleven sessions',
              (status, printed.count('\n'), len(json.loads(printed)['sessions']), sorted(json.loads(printed)['sources'])),
              (0, 1, 11, ['ipsec', 'openvpn', 'portal', 'wireguard']))
        check('nothing written where it ran', os.listdir(work), [])
        kept = sessions.collect
        sessions.collect = lambda now=None: (_ for _ in ()).throw(MemoryError())
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            status = sessions.main([])
        check('main() when even the collecting fails: exit 0, an answer that says so',
              (status, json.loads(out.getvalue())['error'], json.loads(out.getvalue())['sessions']), (0, 'MemoryError', []))
        sessions.collect = kept
    finally:
        os.chdir(here)
finally:
    sessions.configctl = real
    shutil.rmtree(tmp)

# --- the helpers ----------------------------------------------------------------------------------------

check('first_line: the first line with text, control characters out, 120 characters at most',
      (sessions.first_line('\n\n  Execute error  \nmore'), sessions.first_line('a\x1bb'), len(sessions.first_line('x' * 500))),
      ('Execute error', 'ab', 120))
check('num: strings, floats, nothing and words', [sessions.num(v) for v in ('12', 3.9, None, 'x', -4, '1e3')],
      [12, 3, 0, 0, 0, 1000])
check('parse: [] and {} are answers, not failures', (sessions.parse('[]'), sessions.parse('{}'), sessions.parse('x')),
      ([], {}, None))

print('%d of %d checks failed' % (failures, checks) if failures else '%d checks passed' % checks)
sys.exit(1 if failures else 0)

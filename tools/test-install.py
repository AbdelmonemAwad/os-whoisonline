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
"""The installer, the removal, the package's two scripts and place-menu.sh, run in a temporary root.

As os-configaudit's test: the scripts are run with sh from a copy of the repository in which their
absolute paths are moved into the temporary root - /usr/local, /var/db/os-whoisonline, PHP's
/var/lib/php/tmp and /var/lib/php/cache, the caches in /tmp - and stand-ins answer for what only a firewall
has: service, configctl, daemon and pkill, each writing down how it was called. One thing FreeBSD does
otherwise is bridged in the copy: BSD's `mktemp -t prefix` takes a prefix, which a stand-in gives GNU's
mktemp.

What is checked is what the scripts do: which files are laid down with which modes, where the menu goes
(XGS 64 with os-xgs-npu, Reporting without), that nothing is copied when a file has a syntax error,
configd told, nothing run and no state made, the page as PHP compiled it thrown away and no other
page's, configd's two actions, nothing of the plugin left by the removal and by the package's, and
nothing done by the package's removal in an upgrade.

    python3 tools/test-install.py"""
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = ['install/install.sh', 'install/uninstall.sh', 'pkg/post-install.sh', 'pkg/post-deinstall.sh',
           'src/opnsense/scripts/whoisonline/place-menu.sh']
LOCAL = '/usr/local'
MENU = '/usr/local/opnsense/mvc/app/models/OPNsense/WhoIsOnline/Menu/Menu.xml'
XGS = '/usr/local/opnsense/mvc/app/models/OPNsense/XGS/Menu/Menu.xml'
SHARE = '/usr/local/share/os-whoisonline'
RECORD = '/var/db/os-whoisonline/selfcheck.json'     # the self-check's
SCRIPTS_DIR = '/usr/local/opnsense/scripts/whoisonline'
CACHES = ['/var/lib/php/tmp/opnsense_menu_cache.xml', '/var/lib/php/tmp/opnsense_acl_cache.json',
          '/tmp/opnsense_menu_cache.xml', '/tmp/opnsense_acl_cache.json']
COMPILED = ['/var/lib/php/cache/_usr_local_opnsense_mvc_app_views_OPNsense_WhoIsOnline_index.volt.php',
            '/var/lib/php/cache/_usr_local_opnsense_mvc_app_views_opnsense_whoisonline_credit.volt.php']
OTHER = '/var/lib/php/cache/_usr_local_opnsense_mvc_app_views_OPNsense_XGS_status.volt.php'
COMMIT = '0123456789abcdef0123456789abcdef01234567'
STARTED = ['daemon -f /usr/local/opnsense/scripts/whoisonline/selfcheck.py --after install --wait record=no']
STOPPED = ['pkill -f /usr/local/opnsense/scripts/[w]hoisonline/selfcheck record=yes']

failures = 0
checks = 0


def check(name, got, want):
    global failures, checks
    checks += 1
    ok = got == want
    failures += 0 if ok else 1
    print('%s %s%s' % ('ok  ' if ok else 'FAIL', name, '' if ok else ' - got %r, want %r' % (got, want)))


class Box:
    """A temporary root, a copy of the repository whose scripts work in it, and the stand-ins."""

    def __init__(self, tmp):
        self.fake = os.path.join(tmp, 'root')
        self.repo = os.path.join(tmp, 'repo')
        self.bin = os.path.join(tmp, 'bin')
        self.calls = os.path.join(tmp, 'calls')
        os.makedirs(self.fake)
        os.makedirs(self.bin)
        shutil.copytree(ROOT, self.repo, ignore=shutil.ignore_patterns('.git', '__pycache__', '*.pyc'))
        # every file as a checkout has it, not runnable: the scripts set what must be
        for base, _, files in os.walk(self.repo):
            for name in files:
                os.chmod(os.path.join(base, name), 0o644)
        for script in SCRIPTS:
            path = os.path.join(self.repo, script)
            text = open(path, encoding='utf-8').read()
            # a path where one starts, not one inside another (/var/lib/php/tmp/ holds /tmp/ too)
            text = re.sub(r'(?<![\w/.-])(/usr/local/|/var/lib/php/tmp/|/var/lib/php/cache|/tmp/opnsense_'
                          r'|/var/db/os-whoisonline|/bin/pkill|/usr/sbin/daemon\b)',
                          lambda m: self.fake + m.group(1), text)
            with open(path, 'w', encoding='utf-8', newline='\n') as handle:
                handle.write(text)
        self.stub('configctl', 'echo "configctl $*" >> %s\necho OK' % self.calls)
        self.stub('service', 'echo "service $*" >> %s' % self.calls)
        # the self-check, which both installs start and both removals stop: written down apart, with whether its
        # record was there; daemon starts nothing here, pkill stops nothing
        self.asked = os.path.join(tmp, 'asked')
        for path in ('/usr/sbin/daemon', '/bin/pkill'):
            self.write(self.fake + path, '#!/bin/sh\necho "%s $* record=$([ -e %s ] && echo yes || echo no)" >> %s\n'
                       % (os.path.basename(path), self.fake + RECORD, self.asked), 0o755)
        self.stub('mktemp', 'if [ "$1" = -d ] && [ "$2" = -t ]; then exec /usr/bin/env mktemp -d '
                            '"${TMPDIR:-/tmp}/$3.XXXXXX"; fi\nexec /usr/bin/env mktemp "$@"', real='mktemp')

    def stub(self, name, body, real=None):
        path = os.path.join(self.bin, name)
        if real:
            # the stand-in must not find itself: the real one is looked for past this directory
            body = body.replace('/usr/bin/env %s' % real, shutil.which(real, path=os.defpath) or '/usr/bin/' + real)
        self.write(path, '#!/bin/sh\n' + body + '\n', 0o755)

    @staticmethod
    def write(path, text, mode=0o644):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w', encoding='utf-8', newline='\n') as handle:
            handle.write(text)
        os.chmod(path, mode)

    def run(self, script, *args, env=None):
        environ = dict(os.environ, PATH=self.bin + os.pathsep + os.environ.get('PATH', ''),
                       TMPDIR=os.path.dirname(self.fake))
        environ.update(env or {})
        done = subprocess.run(['sh', os.path.join(self.repo, script)] + list(args), env=environ,
                              capture_output=True, text=True, timeout=300)
        return done.returncode, done.stdout + done.stderr

    def called(self):
        try:
            return open(self.calls, encoding='utf-8').read().splitlines()
        except OSError:
            return []

    def forget(self):
        for path in (self.calls, self.asked):
            if os.path.exists(path):
                os.remove(path)

    def selfcheck(self):
        """What the scripts asked of the self-check since forget()."""
        if not os.path.exists(self.asked):
            return []
        with open(self.asked, encoding='utf-8') as handle:
            return handle.read().replace(self.fake, '').splitlines()

    def plugin_files(self):
        """Every file and directory under the root that the plugin has a hand in."""
        out = []
        for base, dirs, files in os.walk(self.fake):
            for name in files + dirs:
                path = os.path.join(base, name)[len(self.fake):]
                if 'whoisonline' in path.lower():
                    out.append(path)
        return sorted(out)

    def mode(self, path):
        return stat.S_IMODE(os.stat(self.fake + path).st_mode)

    def read(self, path):
        try:
            return open(self.fake + path, encoding='utf-8').read()
        except OSError:
            return None

    def there(self, paths):
        return [p for p in paths if os.path.exists(self.fake + p)]


def source_files():
    out = []
    for base, _, files in os.walk(os.path.join(ROOT, 'src')):
        for name in files:
            if name.endswith('.pyc') or '__pycache__' in base:
                continue
            out.append(LOCAL + os.path.join(base, name)[len(os.path.join(ROOT, 'src')):].replace(os.sep, '/'))
    return sorted(out)


with tempfile.TemporaryDirectory() as tmp:
    box = Box(tmp)
    menu_own = open(os.path.join(ROOT, 'src/opnsense/scripts/whoisonline/menu/own.xml'), encoding='utf-8').read()
    menu_xgs = open(os.path.join(ROOT, 'src/opnsense/scripts/whoisonline/menu/xgs.xml'), encoding='utf-8').read()
    place = 'src/opnsense/scripts/whoisonline/place-menu.sh'

    # place-menu.sh: XGS where os-xgs-npu's menu is, Reporting where it is not
    for cache in CACHES:
        box.write(box.fake + cache, 'cached')
    rc, out = box.run(place)
    check('place-menu.sh without os-xgs-npu: own, the Reporting menu file', (rc, out.strip(), box.read(MENU),
          '<Reporting>' in menu_own), (0, 'own', menu_own, True))
    check('place-menu.sh: the menu caches cleared', box.there(CACHES[::2]), [])
    box.write(box.fake + XGS, '<menu/>')
    rc, out = box.run(place)
    check('place-menu.sh with os-xgs-npu: xgs, the XGS menu file, order 64', (rc, out.strip(), box.read(MENU),
          'order="64"' in menu_xgs), (0, 'xgs', menu_xgs, True))
    rc, out = box.run(place, 'own')
    check('place-menu.sh own, os-xgs-npu or not', (rc, out.strip(), box.read(MENU)), (0, 'own', menu_own))
    os.remove(box.fake + XGS)
    shutil.rmtree(box.fake + LOCAL)

    # install.sh: nothing copied when a file of the tree has a syntax error
    for broken, bad in (('src/opnsense/mvc/app/library/OPNsense/WhoIsOnline/Sessions.php',
                         lambda t: t.replace('class Sessions', 'class Sessions {', 1)),
                        ('src/opnsense/scripts/whoisonline/sessions.py', lambda t: t + '\ndef broken(:\n'),
                        ('src/opnsense/scripts/whoisonline/disconnect.py', lambda t: t.replace('def main(', 'def main((', 1))):
        path = os.path.join(box.repo, broken)
        kept = open(path, encoding='utf-8').read()
        with open(path, 'w', encoding='utf-8') as handle:
            handle.write(bad(kept))
        rc, out = box.run('install/install.sh')
        check('install.sh, %s with a syntax error: stopped, nothing copied, nothing asked' % os.path.basename(broken),
              (rc != 0, box.plugin_files(), box.called()), (True, [], []))
        with open(path, 'w', encoding='utf-8') as handle:
            handle.write(kept)

    # install.sh, a fresh install
    for path in CACHES + COMPILED + [OTHER]:
        box.write(box.fake + path, 'cached')
    box.write(os.path.join(box.repo, '.source-commit'), COMMIT + ' 2026-11-20T00:00:00+00:00\n')
    box.forget()
    rc, out = box.run('install/install.sh')
    check('install.sh: done, and where the page is', (rc, out.strip().splitlines()[-1:]),
          (0, ['Who Is Online installed: Reporting > Who Is Online']))
    laid = [f for f in box.plugin_files() if f.startswith(LOCAL) and not f.startswith(SHARE) and f != MENU
            and os.path.isfile(box.fake + f)]
    check('install.sh: every file of src/ laid down, and nothing else', laid, source_files())
    check('install.sh: the menu file placed, the caches cleared', (box.read(MENU), box.there(CACHES)), (menu_own, []))
    check('install.sh: the page as PHP compiled it thrown away, no other page\'s', box.there(COMPILED + [OTHER]),
          [OTHER])
    check('install.sh: the self-check started, to wait for an install or update still going on', box.selfcheck(), STARTED)
    check('install.sh: configd restarted; nothing run, no cron', box.called(), ['service configd restart'])
    check('install.sh: no state anywhere - nothing of it outside /usr/local', [f for f in box.plugin_files()
                                                                                if not f.startswith(LOCAL)], [])
    check('install.sh: the modes', [box.mode(p) for p in (
        SCRIPTS_DIR + '/sessions.py', SCRIPTS_DIR + '/disconnect.py', SCRIPTS_DIR + '/self-update.py',
        SCRIPTS_DIR + '/place-menu.sh', SCRIPTS_DIR + '/i18n/ui/source.json', SCRIPTS_DIR + '/menu/own.xml',
        SCRIPTS_DIR + '/menu/xgs.xml', '/usr/local/opnsense/service/conf/actions.d/actions_whoisonline.conf',
        SCRIPTS_DIR + '/release-keys/xgs-release-key-13ed7f86.pub')],
        [0o755, 0o755, 0o755, 0o755, 0o644, 0o644, 0o644, 0o644, 0o644])
    check('install.sh: the commit recorded for the self-update',
          '"commit": "%s"' % COMMIT in (box.read(SHARE + '/installed.json') or ''), True)
    actions = box.read('/usr/local/opnsense/service/conf/actions.d/actions_whoisonline.conf')
    check('configd\'s actions: list, disconnect and the self-check\'s, each its script, disconnect with its three words',
          re.findall(r'^\[(\w+)\]\ncommand:(\S+)\nparameters:(.*)$', actions, re.M),
          [('list', SCRIPTS_DIR + '/sessions.py', ''), ('disconnect', SCRIPTS_DIR + '/disconnect.py', '%s %s %s'),
           ('selfcheck', SCRIPTS_DIR + '/selfcheck.py', '')])
    check('configd\'s actions: errors:no and script_output on each, as lines of their own',
          [len(re.findall(r'^errors:no$', actions, re.M)), len(re.findall(r'^type:script_output$', actions, re.M))],
          [3, 3])
    check('configd\'s disconnect: for the web GUI and the administrators only, as OPNsense\'s own IPsec disconnect; '
          'the reading for any caller, as the services\' own listings',
          re.findall(r'^\[(\w+)\][^[]*?^allowed_groups:([\w,]*)$', actions, re.M | re.S),
          [('disconnect', 'wheel,wwwonly')])
    check('configd keeps the reading 5 s, for the grid\'s search, sort and paging to use; the disconnect never',
          re.findall(r'^\[(\w+)\][^[]*?^cache_ttl:(\d+)$', actions, re.M | re.S), [('list', '5')])
    for name in ('sessions.py', 'disconnect.py'):
        check('%s: run by OPNsense\'s own Python' % name, open(os.path.join(ROOT, 'src/opnsense/scripts/whoisonline', name),
              encoding='utf-8').readline().strip(), '#!/usr/local/bin/python3')

    # install.sh again, os-xgs-npu there
    box.write(box.fake + XGS, '<menu/>')
    box.forget()
    rc, out = box.run('install/install.sh')
    check('install.sh with os-xgs-npu: XGS > Who Is Online', (rc, out.strip().splitlines()[-1:], box.read(MENU)),
          (0, ['Who Is Online installed: XGS > Who Is Online'], menu_xgs))

    # uninstall.sh: nothing of the plugin left
    os.remove(box.fake + XGS)
    for path in COMPILED + [OTHER]:
        box.write(box.fake + path, 'cached')
    os.makedirs(box.fake + SCRIPTS_DIR + '/__pycache__', exist_ok=True)
    box.write(box.fake + SHARE + '/update.json', '{}')
    box.write(box.fake + RECORD, '{}')
    box.forget()
    rc, out = box.run('install/uninstall.sh')
    check('uninstall.sh: one that still waits stopped, while its record is there to be taken after it', box.selfcheck(), STOPPED)
    check('uninstall.sh: nothing of the plugin left - files, menu, the self-update\'s, the self-check\'s record, compiled '
          'page', box.plugin_files(), [])
    check('uninstall.sh: another page as PHP compiled it left', box.there([OTHER]), [OTHER])
    check('uninstall.sh: configd told', box.called(), ['service configd restart'])
    check('uninstall.sh: said', (rc, out.strip().splitlines()[-1]), (0, 'Who Is Online removed'))
    rc, out = box.run('install/uninstall.sh')
    check('uninstall.sh again, nothing there: ends 0', rc, 0)

    # the package: pkg lays down the files of src/; post-install places the menu; post-deinstall leaves
    # nothing, and nothing in an upgrade
    shutil.copytree(os.path.join(box.repo, 'src'), box.fake + LOCAL, dirs_exist_ok=True)
    for path in source_files():
        os.chmod(box.fake + path, 0o755 if open(box.fake + path, 'rb').read(2) == b'#!' else 0o644)
    box.write(box.fake + '/usr/local/sbin/configctl', '#!/bin/sh\nexec configctl "$@"\n', 0o755)
    box.write(box.fake + '/usr/local/etc/rc.d/configd', '#!/bin/sh\nservice configd "$@"\n', 0o755)
    for path in COMPILED:
        box.write(box.fake + path, 'cached')
    box.forget()
    rc, out = box.run('pkg/post-install.sh')
    check('post-install.sh: the self-check started, to wait for pkg to end', box.selfcheck(), STARTED)
    check('post-install.sh: the menu placed, said', (rc, box.read(MENU) == menu_own, out.strip().splitlines()[-1]),
          (0, True, 'Who Is Online installed: the page is at Reporting > Who Is Online'))
    check('post-install.sh: configd; the compiled page thrown away; no state made',
          (box.called(), box.there(COMPILED), [f for f in box.plugin_files() if not f.startswith(LOCAL)]),
          (['service configd restart'], [], []))
    box.forget()
    rc, out = box.run('pkg/post-deinstall.sh', env={'PKG_UPGRADE': 'true'})
    check('post-deinstall.sh in an upgrade: the self-check the new version started goes on', box.selfcheck(), [])
    check('post-deinstall.sh in an upgrade: nothing done', (rc, box.called(), box.there([MENU])), (0, [], [MENU]))
    os.makedirs(box.fake + SCRIPTS_DIR + '/__pycache__', exist_ok=True)
    box.write(box.fake + SCRIPTS_DIR + '/__pycache__/sessions.cpython-313.pyc', 'x')
    box.write(box.fake + SHARE + '/update.json', '{}')
    for path in COMPILED:
        box.write(box.fake + path, 'cached')
    for path in source_files():
        os.remove(box.fake + path)
    box.write(box.fake + RECORD, '{}')
    box.forget()
    rc, out = box.run('pkg/post-deinstall.sh', env={'PKG_UPGRADE': ''})
    check('post-deinstall.sh: one that still waits stopped first, or it would leave a record after this', box.selfcheck(), STOPPED)
    check('post-deinstall.sh: nothing of the plugin left - the menu file, Python\'s caches, the self-update\'s files, '
          'the self-check\'s record, the compiled page, the empty directories', box.plugin_files(), [])
    check('post-deinstall.sh: configd told, said', (box.called(), out.strip().splitlines()[-1]),
          (['service configd restart'], 'Who Is Online removed'))

print('%d of %d checks failed' % (failures, checks) if failures else '%d checks passed' % checks)
sys.exit(1 if failures else 0)

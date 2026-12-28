#!/bin/sh
# SPDX-License-Identifier: BSD-2-Clause
# Copyright (c) 2026 Abdelmonem Awad <eg2@live.com>. BSD 2-Clause License.
# Origin: os-whoisonline (https://github.com/AbdelmonemAwad/os-whoisonline). These lines bind every
# copy of this file and every work made from it or from any part of it, whole or in excerpt: a port,
# a translation into any human or programming language, a rewording, a restructuring or a rewrite,
# and anything an automated system - a machine-learning model, a code or text generator - produces
# with this file or any part of it as its input. Each such work keeps these lines and the
# BSD-2-Clause licence text, as the licence's first condition requires. Removing, shortening or
# rewording these lines, or presenting such a work without them, infringes the author's copyright.
#
# Run by pkg(8) after the files of os-whoisonline are in place, on install and on upgrade alike.
# tools/make-package.sh inlines it into the package manifest. The first blocks and the registration
# are what every OPNsense plugin runs; the chmod lines and syntax checks of install/install.sh are
# not repeated, for the reasons os-netreport's post-install gives. No package is needed beside it:
# Python and PHP are OPNsense's own. Nothing is run: the page reads the services when it opens. It has
# no settings, so there is no migration to run, and it keeps nothing, so no state directory is made.

if [ -f /usr/local/etc/rc.d/configd ]; then
	/usr/local/etc/rc.d/configd restart
fi

if [ -x /usr/local/opnsense/scripts/firmware/register.php ]; then
	/usr/local/opnsense/scripts/firmware/register.php install os-whoisonline > /dev/null 2>&1 || true
fi

if [ -f /usr/local/etc/rc.configure_plugins ]; then
	echo "Reloading plugin configuration"
	/usr/local/etc/rc.configure_plugins POST_INSTALL
fi

# The page's place in the menu: the XGS section where os-xgs-npu is installed, Reporting where it is
# not. The menu file is not one of the package's files; place-menu.sh writes it and says which it
# chose.
WHERE=
if [ -x /usr/local/opnsense/scripts/whoisonline/place-menu.sh ]; then
	WHERE=$(/usr/local/opnsense/scripts/whoisonline/place-menu.sh) || WHERE=
fi

# The page as PHP compiled it, so an upgrade is shown at once.
find /var/lib/php/cache -maxdepth 1 -iname '*_views_opnsense_whoisonline_*' -delete 2> /dev/null || true

case "${WHERE}" in
xgs)	echo "Who Is Online installed: the page is at XGS > Who Is Online" ;;
own)	echo "Who Is Online installed: the page is at Reporting > Who Is Online" ;;
*)	echo "Who Is Online installed; its menu file was not written: run /usr/local/opnsense/scripts/whoisonline/place-menu.sh" ;;
esac

# selfcheck: begin - written by os-xgs-npu's tools/selfcheck/generate.py from selfcheck.json
# pkg keeps a file it finds in the place of one of its own as <name>.pkgsave, and cron and OPNsense's hooks run
# whatever lies in their folders: such a copy of a file of the plugin's is taken away.
rm -f /usr/local/etc/cron.d/whoisonline-selfcheck.pkgsave \
    /usr/local/etc/rc.syshook.d/start/50-whoisonline-selfcheck.pkgsave \
    /usr/local/etc/rc.syshook.d/update/50-whoisonline-selfcheck.pkgsave
# The self-check (selfcheck.py), as after every install or update of the plugin. pkg is still in its
# transaction here, so it is started detached and waits (--wait) until pkg and OPNsense's firmware run have
# ended. install/install.sh runs the same.
if [ -x /usr/local/opnsense/scripts/whoisonline/selfcheck.py ]; then
	/usr/sbin/daemon -f /usr/local/opnsense/scripts/whoisonline/selfcheck.py --after install --wait > /dev/null 2>&1 || true
fi
# selfcheck: end

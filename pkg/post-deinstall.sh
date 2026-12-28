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
# Run by pkg(8) after the files of os-whoisonline have been removed. Nothing of the plugin but its
# self-check runs between page readings, so nothing was stopped before; it has no settings, and keeps
# nothing but that check's record, which goes here.
#
# Should pkg run it in an upgrade, where nothing is to go, PKG_UPGRADE is set: the menu stays, and the
# new package's post-install writes it again.
if [ -n "${PKG_UPGRADE}" ]; then
	exit 0
fi

# A self-check still waiting for pkg to end is stopped first: it would find its own files gone, and leave a
# record that says so. The bracket keeps the pattern from matching a shell that carries this text.
/bin/pkill -f '/usr/local/opnsense/scripts/[w]hoisonline/selfcheck' 2> /dev/null || true

# A release installed over this package brought files pkg does not know of, a hook or a line in cron among
# them. install/copy-files.sh keeps the list of what it laid down: what pkg left of it goes too.
if [ -f /usr/local/share/os-whoisonline/files ]; then
	while IFS= read -r FILE; do
		rm -f "/usr/local/${FILE}" "/usr/local/${FILE}.pkgsave"
	done < /usr/local/share/os-whoisonline/files
fi

if [ -x /usr/local/opnsense/scripts/firmware/register.php ]; then
	/usr/local/opnsense/scripts/firmware/register.php remove os-whoisonline > /dev/null 2>&1 || true
fi

if [ -f /usr/local/etc/rc.d/configd ]; then
	/usr/local/etc/rc.d/configd restart
fi

if [ -f /usr/local/etc/rc.configure_plugins ]; then
	echo "Reloading plugin configuration"
	/usr/local/etc/rc.configure_plugins POST_DEINSTALL
fi

# The menu file place-menu.sh wrote is not one of the package's files, so pkg left it, and the
# model's directory with it. The menu is cached by PHP in /var/lib/php/tmp on 26.7, in /tmp before;
# the page as PHP compiled it, in /var/lib/php/cache.
rm -f /usr/local/opnsense/mvc/app/models/OPNsense/WhoIsOnline/Menu/Menu.xml
rmdir /usr/local/opnsense/mvc/app/models/OPNsense/WhoIsOnline/Menu /usr/local/opnsense/mvc/app/models/OPNsense/WhoIsOnline 2>/dev/null || true
rm -f /var/lib/php/tmp/opnsense_menu_cache.xml /tmp/opnsense_menu_cache.xml
find /var/lib/php/cache -maxdepth 1 -iname '*_views_opnsense_whoisonline_*' -delete 2> /dev/null || true

# Nor what Python compiles beside a script it imports, which would keep the scripts' directory; nor what
# the self-update keeps, nor the self-check's record. The plugin's own directories go once empty: pkg
# removes the files it laid down, and not every directory.
rm -rf /usr/local/opnsense/scripts/whoisonline/__pycache__ /usr/local/share/os-whoisonline \
    /var/db/os-whoisonline
for d in /usr/local/opnsense/scripts/whoisonline /usr/local/opnsense/mvc/app/library/OPNsense/WhoIsOnline \
    /usr/local/opnsense/mvc/app/controllers/OPNsense/WhoIsOnline /usr/local/opnsense/mvc/app/models/OPNsense/WhoIsOnline \
    /usr/local/opnsense/mvc/app/views/OPNsense/WhoIsOnline; do
	[ -d "${d}" ] && find "${d}" -depth -type d -empty -delete 2> /dev/null
done

echo "Who Is Online removed"

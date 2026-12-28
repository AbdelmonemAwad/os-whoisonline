#!/bin/sh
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
# Remove the Who Is Online plugin: its files, its configd actions, its place in the menu, the page as PHP
# compiled it, what the self-update keeps, and its self-check's record in /var/db/os-whoisonline. Nothing
# of it but that check runs between page readings, so there is nothing else to stop first; it has no
# settings, so in config.xml is left only what any OPNsense plugin leaves there: its privilege, Reporting: Who Is Online
# (page-reporting-whoisonline), in the users and groups it was given to, which names a page that is gone
# and is harmless. A Disconnect hands back what it dropped in hardware in the same run, so there is
# nothing to hand back here.

# selfcheck: begin - written by os-xgs-npu's tools/selfcheck/generate.py from selfcheck.json
# The self-check (selfcheck.py): a run still going stopped, and its hooks, its hourly look and its line in
# OPNsense's status removed by their own names. The bracket keeps the pattern from matching a shell that
# carries this text.
/bin/pkill -f '/usr/local/opnsense/scripts/[w]hoisonline/selfcheck' 2> /dev/null || true
rm -f /usr/local/etc/rc.syshook.d/start/50-whoisonline-selfcheck \
    /usr/local/etc/rc.syshook.d/update/50-whoisonline-selfcheck \
    /usr/local/etc/cron.d/whoisonline-selfcheck \
    /usr/local/opnsense/mvc/app/library/OPNsense/System/Status/WhoIsOnlineSelfCheckStatus.php
# pkg keeps a file it finds in the place of one of its own as <name>.pkgsave, and cron and OPNsense's hooks run
# whatever lies in their folders: such a copy of a file of the plugin's is taken away.
rm -f /usr/local/etc/cron.d/whoisonline-selfcheck.pkgsave \
    /usr/local/etc/rc.syshook.d/start/50-whoisonline-selfcheck.pkgsave \
    /usr/local/etc/rc.syshook.d/update/50-whoisonline-selfcheck.pkgsave
# selfcheck: end

# the actions, then everything else src/ lays down
rm -f /usr/local/opnsense/service/conf/actions.d/actions_whoisonline.conf
rm -rf /usr/local/opnsense/scripts/whoisonline
# the menu file place-menu.sh wrote, which is not one of src/'s files
rm -f /usr/local/opnsense/mvc/app/models/OPNsense/WhoIsOnline/Menu/Menu.xml
rmdir /usr/local/opnsense/mvc/app/models/OPNsense/WhoIsOnline/Menu 2>/dev/null || true
rm -rf /usr/local/opnsense/mvc/app/models/OPNsense/WhoIsOnline
rm -rf /usr/local/opnsense/mvc/app/controllers/OPNsense/WhoIsOnline
rm -rf /usr/local/opnsense/mvc/app/views/OPNsense/WhoIsOnline
rm -rf /usr/local/opnsense/mvc/app/library/OPNsense/WhoIsOnline
rm -rf /usr/local/share/os-whoisonline
# the self-check's record
rm -rf /var/db/os-whoisonline
service configd restart > /dev/null
# PHP keeps them in its own temporary directory on 26.7 (/var/lib/php/tmp); /tmp is where they were.
# And the page as PHP compiled it.
rm -f /var/lib/php/tmp/opnsense_menu_cache.xml /var/lib/php/tmp/opnsense_acl_cache.json \
    /tmp/opnsense_menu_cache.xml /tmp/opnsense_acl_cache.json
find /var/lib/php/cache -maxdepth 1 -iname '*_views_opnsense_whoisonline_*' -delete 2> /dev/null || true

echo "Who Is Online removed"

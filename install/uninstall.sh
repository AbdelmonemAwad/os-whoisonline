#!/bin/sh
#-
# SPDX-License-Identifier: BSD-2-Clause
# Copyright (c) 2026 Abdelmonem Awad <eg2@live.com>
#
# Remove the Who Is Online plugin: its files, its configd actions, its place in the menu, the page as PHP
# compiled it, and what the self-update keeps. Nothing of it runs between page readings, so there is
# nothing to stop first; it keeps no state and has no settings, so nothing of it is left in /var/db, and
# in config.xml only what any OPNsense plugin leaves there: its privilege, Reporting: Who Is Online
# (page-reporting-whoisonline), in the users and groups it was given to, which names a page that is gone
# and is harmless. A Disconnect hands back what it dropped in hardware in the same run, so there is
# nothing to hand back here.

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
service configd restart > /dev/null
# PHP keeps them in its own temporary directory on 26.7 (/var/lib/php/tmp); /tmp is where they were.
# And the page as PHP compiled it.
rm -f /var/lib/php/tmp/opnsense_menu_cache.xml /var/lib/php/tmp/opnsense_acl_cache.json \
    /tmp/opnsense_menu_cache.xml /tmp/opnsense_acl_cache.json
find /var/lib/php/cache -maxdepth 1 -iname '*_views_opnsense_whoisonline_*' -delete 2> /dev/null || true

echo "Who Is Online removed"

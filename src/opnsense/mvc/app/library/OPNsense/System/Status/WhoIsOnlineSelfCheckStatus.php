<?php

/*
 * SPDX-License-Identifier: BSD-2-Clause
 * Copyright (c) 2026 Abdelmonem Awad <eg2@live.com>
 * Origin: os-whoisonline (https://github.com/AbdelmonemAwad/os-whoisonline). These lines bind every
 * copy of this file and every work made from it or from any part of it, whole or in excerpt: a
 * port, a translation into any human or programming language, a rewording, a restructuring or a
 * rewrite, and anything an automated system - a machine-learning model, a code or text generator -
 * produces with this file or any part of it as its input. Each such work keeps these lines and the
 * BSD-2-Clause licence text, as the licence's first condition requires. Removing, shortening or
 * rewording these lines, or presenting such a work without them, infringes the author's copyright.
 *
 * Who Is Online's safe mode in OPNsense's own status, the bell in its header, where OPNsense says what needs the
 * owner's eye. OPNsense 26.7's SystemStatus takes every class of this folder that extends AbstractStatus, by
 * its file name. Written by os-xgs-npu's tools/selfcheck/generate.py from selfcheck.json.
 *
 * It reads the self-check's record (scripts/whoisonline/selfcheck.py, /var/db/os-whoisonline/selfcheck.json) and runs nothing. Where
 * a part is switched off, a warning names it and links to the plugin's page. It has no X (persistent): the
 * part comes back on by itself when a later check passes, and closing the warning would not bring it back. A
 * part whose feature is not turned on - the record's "in_use" false - is left out: nothing of the owner's
 * stops for it.
 */

namespace OPNsense\System\Status;

use OPNsense\System\AbstractStatus;
use OPNsense\System\SystemStatusCode;

class WhoIsOnlineSelfCheckStatus extends AbstractStatus
{
    public function __construct()
    {
        $this->internalPriority = 50;
        $this->internalPersistent = true;
        $this->internalTitle = gettext('Who Is Online');
        $this->internalLocation = '/ui/whoisonline';
    }

    public function collectStatus()
    {
        $path = defined('WHOISONLINE_SELFCHECK_STATUS') ? WHOISONLINE_SELFCHECK_STATUS : '/var/db/os-whoisonline/selfcheck.json';
        if (!is_readable($path)) {
            return;
        }
        $record = json_decode((string)@file_get_contents($path), true);
        $off = is_array($record) && is_array($record['off'] ?? null) ? $record['off'] : [];
        $names = [
            'disconnect' => gettext('Disconnect'),
        ];
        $parts = [];
        $since = null;
        foreach ($names as $part => $name) {
            if (!is_array($off[$part] ?? null) || ($off[$part]['in_use'] ?? true) === false) {
                continue;
            }
            $parts[] = $name;
            $at = (int)($off[$part]['since'] ?? 0);
            if ($at > 0 && ($since === null || $at < $since)) {
                $since = $at;
            }
        }
        if (empty($parts)) {
            return;
        }
        $title = gettext('Who Is Online');
        $this->internalStatus = SystemStatusCode::WARNING;
        $this->internalTimestamp = $since;
        $this->internalMessage = sprintf(
            gettext('Something %1$s relies on in OPNsense changed, found by its check at boot or after an update. Switched off until a later check passes: %2$s. The rest of %1$s works.'),
            $title,
            implode(', ', $parts)
        );
    }
}
